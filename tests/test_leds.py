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
        self.assertEqual((cfg.backend, cfg.wlan_gpio, cfg.run_gpio, cfg.interface), ("pinctrl", 17, 27, "wlan0"))
        self.assertEqual(cfg.health_url, "http://127.0.0.1:80/health")
        self.assertIsNone(cfg.auth_header)

    def test_port_auth_and_disabled_led(self):
        cfg = leds.load_config({"USBSTICK_PORT": "8080", "USBSTICK_WEB_USER": "a", "USBSTICK_WEB_PASSWORD": "b",
                                "USBSTICK_LED_WLAN_GPIO": "off"})
        self.assertEqual(cfg.status_url, "http://127.0.0.1:8080/api/status")
        self.assertTrue(cfg.auth_header.startswith("Basic "))
        self.assertIsNone(cfg.wlan_gpio)

    def test_invalid(self):
        for env in ({"USBSTICK_LED_RUN_GPIO": "40"}, {"USBSTICK_LED_RUN_GPIO": "gelb"},
                    {"USBSTICK_LED_WLAN_GPIO": "5", "USBSTICK_LED_RUN_GPIO": "5"},
                    {"USBSTICK_LED_BACKEND": "sysfs"}, {"USBSTICK_LED_INTERVAL": "0"}):
            with self.subTest(env=env), self.assertRaises(leds.LedConfigError):
                leds.load_config(env)


class LogicTest(unittest.TestCase):
    def test_desired(self):
        self.assertEqual(leds.desired(0, True, "ok"), (True, True))
        self.assertEqual(leds.desired(1, False, "down"), (False, False))
        # Fehler: grün blinkt
        self.assertEqual([leds.desired(t, True, "error")[1] for t in range(4)], [True, False, True, False])

    def test_controller_switches_only_on_change(self):
        backend = leds.NullBackend()
        ctl = leds.LedController(backend)
        cfg = leds.load_config({"USBSTICK_LED_BACKEND": "none"})
        for tick in range(3):
            leds.step(ctl, cfg, tick, probe_wlan=lambda: True, probe_sim=lambda: "ok")
        self.assertEqual(backend.calls, [(17, True), (27, True)])
        leds.step(ctl, cfg, 3, probe_wlan=lambda: False, probe_sim=lambda: "ok")
        self.assertEqual(backend.calls[-1], (17, False))
        leds.all_off(ctl, cfg)
        self.assertEqual(backend.calls[-2:], [(17, False), (27, False)])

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
        self.phase = "idle"
        self.status_code = 200
        test = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                if self.path == "/health":
                    body, code = b"ok", 200
                elif test.status_code != 200:
                    body, code = b"{}", test.status_code
                else:
                    body, code = json.dumps({"phase": test.phase}).encode(), 200
                self.send_response(code)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.running = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.cfg = leds.load_config({"USBSTICK_PORT": str(self.server.server_address[1]),
                                     "USBSTICK_LED_BACKEND": "none"})

    def tearDown(self):
        if self.running:
            self.server.shutdown()  # blockiert ohne laufendes serve_forever für immer
            self.server.server_close()

    def test_states(self):
        self.assertEqual(leds.simulator_state(self.cfg), "ok")
        self.phase = "error"
        self.assertEqual(leds.simulator_state(self.cfg), "error")
        self.status_code = 401  # falsche Anmeldung: läuft trotzdem
        self.assertEqual(leds.simulator_state(self.cfg), "ok")

    def test_down(self):
        self.server.shutdown()
        self.server.server_close()
        self.running = False
        self.assertEqual(leds.simulator_state(self.cfg, timeout=0.5), "down")


if __name__ == "__main__":
    unittest.main()
