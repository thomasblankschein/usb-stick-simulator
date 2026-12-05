"""Status-LEDs: Gelb = WLAN verbunden, Grün = Simulator läuft (blinkt bei Fehler).

Eigener Dienst (``usb-stick-leds.service``, ``python3 -m usbstick.leds``), bewusst getrennt
vom Simulator: So zeigt Gelb das WLAN auch an, wenn der Simulator steht, und der Simulator
selbst braucht keinen GPIO-Code.

Rot (Stromversorgung) hängt direkt mit Vorwiderstand an 3,3 V und braucht keine Software.

GPIOs werden mit ``pinctrl`` geschaltet (Raspberry Pi OS ab Bookworm, BCM-Nummern).
``python3 -m usbstick.leds --off`` schaltet beide LEDs aus (``ExecStopPost`` der Unit).
"""

from __future__ import annotations

import base64
import json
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


class LedConfigError(ValueError):
    pass


@dataclass(frozen=True)
class LedConfig:
    backend: str             # "pinctrl" oder "none"
    wlan_gpio: int | None    # None = LED nicht vorhanden
    run_gpio: int | None
    interface: str
    health_url: str
    status_url: str
    auth_header: str | None
    interval: float          # Abfrageintervall = halbe Blinkperiode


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
    return value


def load_config(env: dict[str, str] | None = None) -> LedConfig:
    import os

    env = dict(os.environ if env is None else env)
    cfg = config_mod.load(env)  # Port, Host und Anmeldung des Simulators

    backend = env.get("USBSTICK_LED_BACKEND", "").strip().lower() or "pinctrl"
    if backend not in ("pinctrl", "none"):
        raise LedConfigError("USBSTICK_LED_BACKEND muss pinctrl oder none sein")
    wlan = _gpio(env, "USBSTICK_LED_WLAN_GPIO", 17)
    run = _gpio(env, "USBSTICK_LED_RUN_GPIO", 27)
    if wlan is not None and wlan == run:
        raise LedConfigError("USBSTICK_LED_WLAN_GPIO und USBSTICK_LED_RUN_GPIO dürfen nicht gleich sein")
    try:
        interval = float(env.get("USBSTICK_LED_INTERVAL", "").strip() or 1.0)
    except ValueError as exc:
        raise LedConfigError("USBSTICK_LED_INTERVAL muss eine Zahl sein") from exc
    if interval <= 0:
        raise LedConfigError("USBSTICK_LED_INTERVAL muss größer als 0 sein")

    host = cfg.host if cfg.host not in ("", "0.0.0.0", "::") else "127.0.0.1"
    base = f"http://{host}:{cfg.port}"
    auth = None
    if cfg.auth_enabled:
        token = base64.b64encode(f"{cfg.web_user}:{cfg.web_password}".encode()).decode()
        auth = f"Basic {token}"
    return LedConfig(
        backend=backend,
        wlan_gpio=wlan,
        run_gpio=run,
        interface=env.get("USBSTICK_LED_INTERFACE", "").strip() or "wlan0",
        health_url=f"{base}/health",
        status_url=f"{base}/api/status",
        auth_header=auth,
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


def simulator_state(cfg: LedConfig, timeout: float = 2.0) -> str:
    """"down" (antwortet nicht), "error" (letzte Übernahme fehlgeschlagen) oder "ok"."""
    try:
        with urllib.request.urlopen(cfg.health_url, timeout=timeout) as res:
            if res.status != 200:
                return "down"
    except urllib.error.HTTPError as exc:
        exc.close()
        return "down"
    except (OSError, urllib.error.URLError):
        return "down"
    req = urllib.request.Request(cfg.status_url)
    if cfg.auth_header:
        req.add_header("Authorization", cfg.auth_header)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            phase = json.loads(res.read().decode("utf-8")).get("phase")
    except urllib.error.HTTPError as exc:
        exc.close()
        return "ok"  # läuft (Health ok), Detailstatus verweigert – z. B. falsche Anmeldung
    except (OSError, urllib.error.URLError, ValueError):
        return "ok"  # läuft (Health ok), Detailstatus nicht lesbar – z. B. falsche Anmeldung
    return "error" if phase == "error" else "ok"


def desired(tick: int, wlan: bool, sim: str) -> tuple[bool, bool]:
    """(gelb, grün) für den aktuellen Takt."""
    green = sim == "ok" or (sim == "error" and tick % 2 == 0)
    return wlan, green


def step(controller: LedController, cfg: LedConfig, tick: int, probe_wlan=None, probe_sim=None) -> tuple[bool, bool]:
    wlan = (probe_wlan or (lambda: wlan_up(cfg.interface)))()
    sim = (probe_sim or (lambda: simulator_state(cfg)))()
    yellow, green = desired(tick, wlan, sim)
    controller.apply(cfg.wlan_gpio, yellow)
    controller.apply(cfg.run_gpio, green)
    return yellow, green


def all_off(controller: LedController, cfg: LedConfig) -> None:
    controller.state.clear()  # unbedingt schalten, egal was zuletzt galt
    controller.apply(cfg.wlan_gpio, False)
    controller.apply(cfg.run_gpio, False)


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

    log.info("Status-LEDs: WLAN an GPIO %s (%s), Simulator an GPIO %s", cfg.wlan_gpio, cfg.interface, cfg.run_gpio)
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
