"""Status-LEDs Gelb = WLAN verbunden, Blau = blinkt, solange der USB-Stick-Simulator läuft.

Eigener Dienst (``usb-stick-leds.service``, ``python3 -m usbstick.leds``), bewusst getrennt
vom Simulator: So zeigt Gelb das WLAN auch an, wenn der Simulator steht, der Simulator braucht
keinen GPIO-Code, und Blau geht aus, wenn er nicht mehr antwortet – auch wenn er hängt statt
abzustürzen.

Die anderen LEDs brauchen keine Software:

- Rot (Strom) hängt mit Vorwiderstand direkt an 3,3 V.
- Grün (Zugriff auf die SD-Karte) schaltet der Kernel über ``dtoverlay=gpio-led`` mit dem
  Trigger ``mmc0`` in config.txt (``deploy/enable-leds.sh``). Diesen GPIO darf der Dienst nicht
  anfassen.

GPIOs werden mit ``pinctrl`` geschaltet (Raspberry Pi OS ab Bookworm, BCM-Nummern).
``python3 -m usbstick.leds --off`` schaltet beide LEDs aus (``ExecStopPost`` der Unit).
"""

from __future__ import annotations

import logging
import shutil
import signal
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from . import config as config_mod

log = logging.getLogger("usbstick.leds")

SYS_NET = Path("/sys/class/net")
KERNEL_LED_GPIOS = (27,)   # Grün, gehört dem Kernel (deploy/enable-leds.sh)


class LedConfigError(ValueError):
    pass


@dataclass(frozen=True)
class LedConfig:
    backend: str              # "pinctrl" oder "none"
    wlan_gpio: int | None     # Gelb; None = LED nicht vorhanden
    service_gpio: int | None  # Blau; None = LED nicht vorhanden
    interface: str
    health_url: str
    interval: float           # Abfragetakt = Blinktakt: so lange an, dann so lange aus


def _gpio(env: dict[str, str], key: str, default: int) -> int | None:
    raw = env.get(key, "").strip().lower()
    if not raw:
        return default
    if raw in ("off", "aus", "none", "-"):
        return None
    try:
        value = int(raw)
    except ValueError as exc:
        raise LedConfigError(f"{key} muss eine GPIO-Nummer (BCM) oder off sein, ist aber {raw!r}") from exc
    if not 0 <= value <= 27:
        raise LedConfigError(f"{key}: GPIO {value} gibt es auf dem Pi-Header nicht (0–27)")
    if value in KERNEL_LED_GPIOS:
        raise LedConfigError(f"{key}: GPIO {value} gehört der grünen LED (Kernel, config.txt)")
    return value


def load_config(env: dict[str, str] | None = None) -> LedConfig:
    import os

    env = dict(os.environ if env is None else env)
    cfg = config_mod.load(env)  # Port und Host des Simulators

    backend = env.get("USBSTICK_LED_BACKEND", "").strip().lower() or "pinctrl"
    if backend not in ("pinctrl", "none"):
        raise LedConfigError("USBSTICK_LED_BACKEND muss pinctrl oder none sein")
    wlan = _gpio(env, "USBSTICK_LED_WLAN_GPIO", 17)
    gpio = _gpio(env, "USBSTICK_LED_SERVICE_GPIO", 22)
    if wlan is not None and wlan == gpio:
        raise LedConfigError("USBSTICK_LED_WLAN_GPIO und USBSTICK_LED_SERVICE_GPIO dürfen nicht gleich sein")
    try:
        interval = float(env.get("USBSTICK_LED_INTERVAL", "").strip() or 1.0)
    except ValueError as exc:
        raise LedConfigError("USBSTICK_LED_INTERVAL muss eine Zahl sein") from exc
    if interval <= 0:
        raise LedConfigError("USBSTICK_LED_INTERVAL muss größer als 0 sein")

    host = cfg.host if cfg.host not in ("", "0.0.0.0", "::") else "127.0.0.1"
    return LedConfig(
        backend=backend,
        wlan_gpio=wlan,
        service_gpio=gpio,
        interface=env.get("USBSTICK_LED_INTERFACE", "").strip() or "wlan0",
        health_url=f"http://{host}:{cfg.port}/health",
        interval=interval,
    )


# --- Schalten ---------------------------------------------------------------------


class PinctrlBackend:
    def __init__(self) -> None:
        self.tool = shutil.which("pinctrl") or shutil.which("pinctrl", path="/usr/bin:/usr/sbin:/bin:/sbin")
        if not self.tool:
            raise RuntimeError("pinctrl nicht gefunden (Paket raspi-utils, Raspberry Pi OS ab Bookworm)")

    def set(self, gpio: int, on: bool) -> None:
        subprocess.run([self.tool, "set", str(gpio), "op", "dh" if on else "dl"],
                       check=True, stdin=subprocess.DEVNULL, capture_output=True)


class NullBackend:
    """Schaltet nichts; merkt sich die Aufrufe (Tests, Entwicklung)."""

    def __init__(self) -> None:
        self.calls: list[tuple[int, bool]] = []

    def set(self, gpio: int, on: bool) -> None:
        self.calls.append((gpio, on))


def make_backend(name: str):
    return PinctrlBackend() if name == "pinctrl" else NullBackend()


class LedController:
    """Schaltet nur bei Änderungen (ein pinctrl-Aufruf kostet einen Prozessstart)."""

    def __init__(self, backend) -> None:
        self.backend = backend
        self.state: dict[int, bool] = {}

    def apply(self, gpio: int | None, on: bool) -> None:
        if gpio is None or self.state.get(gpio) == on:
            return
        self.backend.set(gpio, on)
        self.state[gpio] = on


# --- Zustand ermitteln ----------------------------------------------------------------


def wlan_up(interface: str, sys_net: Path = SYS_NET) -> bool:
    """WLAN verbunden = Schnittstelle hat Träger (bei WLAN: mit Access Point assoziiert)."""
    try:
        return (sys_net / interface / "operstate").read_text(encoding="ascii").strip() == "up"
    except OSError:
        return False


def simulator_running(cfg: LedConfig, timeout: float = 2.0) -> bool:
    """Läuft = ``/health`` des Simulators antwortet mit 200."""
    try:
        with urllib.request.urlopen(cfg.health_url, timeout=timeout) as res:
            return res.status == 200
    except urllib.error.HTTPError as exc:
        exc.close()
        return False
    except (OSError, urllib.error.URLError):
        return False


def desired(tick: int, wlan: bool, running: bool) -> tuple[bool, bool]:
    """(gelb, blau) für den aktuellen Takt: Gelb = WLAN verbunden, Blau blinkt (an, aus, an, …),
    solange der Simulator läuft."""
    return wlan, running and tick % 2 == 0


def step(controller: LedController, cfg: LedConfig, tick: int, probe_wlan=None, probe_sim=None) -> tuple[bool, bool]:
    wlan = (probe_wlan or (lambda: wlan_up(cfg.interface)))()
    running = (probe_sim or (lambda: simulator_running(cfg)))()
    yellow, blue = desired(tick, wlan, running)
    controller.apply(cfg.wlan_gpio, yellow)
    controller.apply(cfg.service_gpio, blue)
    return yellow, blue


def all_off(controller: LedController, cfg: LedConfig) -> None:
    controller.state.clear()  # unbedingt schalten, egal was zuletzt galt
    controller.apply(cfg.wlan_gpio, False)
    controller.apply(cfg.service_gpio, False)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s",
                        stream=sys.stdout)
    try:
        cfg = load_config()
    except (LedConfigError, config_mod.ConfigError) as exc:
        print(f"Konfigurationsfehler: {exc}", file=sys.stderr)
        return 2
    try:
        controller = LedController(make_backend(cfg.backend))
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    if "--off" in argv:
        all_off(controller, cfg)
        return 0

    log.info("Status-LEDs: gelb (WLAN %s) an GPIO %s, blau (Simulator läuft) an GPIO %s, Takt %.1f s",
             cfg.interface, cfg.wlan_gpio, cfg.service_gpio, cfg.interval)
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    tick = 0
    try:
        while not stop.is_set():
            try:
                step(controller, cfg, tick)
            except subprocess.CalledProcessError as exc:
                log.warning("pinctrl fehlgeschlagen: %s", (exc.stderr or b"").decode(errors="replace").strip())
            tick += 1
            stop.wait(cfg.interval)
    finally:
        all_off(controller, cfg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
