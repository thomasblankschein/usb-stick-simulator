import base64
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from usbstick import leds


class ConfigTest(unittest.TestCase):
    def test_defaults(self):
        cfg = leds.load_config({})
        self.assertEqual((cfg.backend, cfg.wlan_gpio, cfg.service_gpio, cfg.interface, cfg.interval),
                         ("pinctrl", 17, 22, "wlan0", 1.0))
        self.assertEqual(cfg.status_url, "http://127.0.0.1:80/api/status")
        self.assertIsNone(cfg.auth_header)

    def test_port_and_disabled_leds(self):
        cfg = leds.load_config({"USBSTICK_PORT": "8080", "USBSTICK_LED_SERVICE_GPIO": "off",
                                "USBSTICK_LED_WLAN_GPIO": "off"})
        self.assertEqual(cfg.status_url, "http://127.0.0.1:8080/api/status")
        self.assertIsNone(cfg.service_gpio)
        self.assertIsNone(cfg.wlan_gpio)

    def test_auth_header_not_in_repr(self):
        cfg = leds.load_config({"USBSTICK_WEB_USER": "drucker", "USBSTICK_WEB_PASSWORD": "geheim"})
        self.assertEqual(cfg.auth_header, "Basic " + base64.b64encode(b"drucker:geheim").decode())
        self.assertNotIn("Basic", repr(cfg))

    def test_invalid(self):
        for env in ({"USBSTICK_LED_SERVICE_GPIO": "40"}, {"USBSTICK_LED_SERVICE_GPIO": "blau"},
                    {"USBSTICK_LED_SERVICE_GPIO": "27"}, {"USBSTICK_LED_WLAN_GPIO": "27"},
                    {"USBSTICK_LED_WLAN_GPIO": "5", "USBSTICK_LED_SERVICE_GPIO": "5"},
                    {"USBSTICK_LED_BACKEND": "sysfs"}, {"USBSTICK_LED_INTERVAL": "0"}):
            with self.subTest(env=env), self.assertRaises(leds.LedConfigError):
                leds.load_config(env)


class LogicTest(unittest.TestCase):
    def test_desired(self):
        # Stick leer: Blau dauerhaft an, unabhängig von der Blinkphase
        self.assertEqual([leds.desired(True, True, False, b) for b in (True, False)], [(True, True)] * 2)
        # Dateien auf dem Stick: Blau folgt der Blinkphase
        self.assertEqual([leds.desired(True, True, True, b) for b in (True, False)], [(True, True), (True, False)])
        # Simulator steht: Blau aus
        for has_files in (False, True):
            for b in (True, False):
                self.assertEqual(leds.desired(False, False, has_files, b), (False, False))

    def test_blink_phase_1hz(self):
        phases = [leds.blink_phase(1000 + t / 4) for t in range(8)]  # alle 0,25 s
        self.assertEqual(phases, [True, True, False, False, True, True, False, False])

    def test_controller_switches_only_on_change(self):
        backend = leds.NullBackend()
        ctl = leds.LedController(backend)
        cfg = leds.load_config({"USBSTICK_LED_BACKEND": "none"})
        for tick in range(4):  # Stick leer: Blau nur einmal einschalten
            leds.step(ctl, cfg, True, True, False, tick % 2 == 0)
        self.assertEqual(backend.calls, [(17, True), (22, True)])
        for tick in range(4):  # Dateien auf dem Stick: Blau blinkt
            leds.step(ctl, cfg, True, True, True, tick % 2 == 0)
        self.assertEqual(backend.calls[2:], [(22, False), (22, True), (22, False)])
        for tick in range(4):  # Simulator steht: Blau war schon aus
            leds.step(ctl, cfg, True, False, True, tick % 2 == 0)
        self.assertEqual(backend.calls[5:], [])
        leds.all_off(ctl, cfg)
        self.assertEqual(backend.calls[-2:], [(17, False), (22, False)])

    def test_wlan_up(self):
        with tempfile.TemporaryDirectory() as tmp:
            net = Path(tmp)
            (net / "wlan0").mkdir()
            (net / "wlan0" / "operstate").write_text("up\n")
            self.assertTrue(leds.wlan_up("wlan0", net))
            (net / "wlan0" / "operstate").write_text("dormant\n")
            self.assertFalse(leds.wlan_up("wlan0", net))
            self.assertFalse(leds.wlan_up("wlan1", net))


class SimulatorStateTest(unittest.TestCase):
    """Gegen einen kleinen Stub-Server statt des echten Simulators."""

    def setUp(self):
        self.code = 200
        self.stick_files = []
        self.body = None  # None = gültiges JSON mit stick_files
        self.expected_auth = None
        test = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                code = test.code if self.path == "/api/status" else 404
                if test.expected_auth and self.headers.get("Authorization") != test.expected_auth:
                    code = 401
                body = test.body if test.body is not None else json.dumps(
                    {"phase": "idle", "stickFiles": test.stick_files}).encode()
                self.send_response(code)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.running = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.env = {"USBSTICK_PORT": str(self.server.server_address[1]), "USBSTICK_LED_BACKEND": "none"}
        self.cfg = leds.load_config(self.env)

    def tearDown(self):
        if self.running:
            self.server.shutdown()  # blockiert ohne laufendes serve_forever für immer
            self.server.server_close()

    def test_empty_and_with_files(self):
        self.assertEqual(leds.simulator_state(self.cfg), (True, False))
        self.stick_files = [{"name": "Wuerfel.pm3", "size": 123, "mtime": 0}]
        self.assertEqual(leds.simulator_state(self.cfg), (True, True))

    def test_error_status_and_bad_json(self):
        self.code = 503
        self.assertEqual(leds.simulator_state(self.cfg), (False, False))
        self.code = 200
        self.body = b"kein json"
        self.assertEqual(leds.simulator_state(self.cfg), (False, False))

    def test_auth(self):
        self.expected_auth = "Basic " + base64.b64encode(b"drucker:geheim").decode()
        self.stick_files = [{"name": "a.pm3", "size": 1, "mtime": 0}]
        cfg = leds.load_config({**self.env, "USBSTICK_WEB_USER": "drucker", "USBSTICK_WEB_PASSWORD": "geheim"})
        self.assertEqual(leds.simulator_state(cfg), (True, True))
        # falsche/fehlende Anmeldung: Simulator läuft, Inhalt unbekannt
        self.assertEqual(leds.simulator_state(self.cfg), (True, False))

    def test_down(self):
        self.server.shutdown()
        self.server.server_close()
        self.running = False
        self.assertEqual(leds.simulator_state(self.cfg, timeout=0.5), (False, False))


if __name__ == "__main__":
    unittest.main()
