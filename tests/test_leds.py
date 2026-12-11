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
        self.assertEqual(cfg.health_url, "http://127.0.0.1:80/health")

    def test_port_and_disabled_leds(self):
        cfg = leds.load_config({"USBSTICK_PORT": "8080", "USBSTICK_LED_SERVICE_GPIO": "off",
                                "USBSTICK_LED_WLAN_GPIO": "off"})
        self.assertEqual(cfg.health_url, "http://127.0.0.1:8080/health")
        self.assertIsNone(cfg.service_gpio)
        self.assertIsNone(cfg.wlan_gpio)

    def test_invalid(self):
        for env in ({"USBSTICK_LED_SERVICE_GPIO": "40"}, {"USBSTICK_LED_SERVICE_GPIO": "blau"},
                    {"USBSTICK_LED_SERVICE_GPIO": "27"}, {"USBSTICK_LED_WLAN_GPIO": "27"},
                    {"USBSTICK_LED_WLAN_GPIO": "5", "USBSTICK_LED_SERVICE_GPIO": "5"},
                    {"USBSTICK_LED_BACKEND": "sysfs"}, {"USBSTICK_LED_INTERVAL": "0"}):
            with self.subTest(env=env), self.assertRaises(leds.LedConfigError):
                leds.load_config(env)


class LogicTest(unittest.TestCase):
    def test_desired(self):
        self.assertEqual([leds.desired(t, True, True) for t in range(4)],
                         [(True, True), (True, False), (True, True), (True, False)])
        self.assertEqual([leds.desired(t, False, False) for t in range(2)], [(False, False)] * 2)

    def test_controller_switches_only_on_change(self):
        backend = leds.NullBackend()
        ctl = leds.LedController(backend)
        cfg = leds.load_config({"USBSTICK_LED_BACKEND": "none"})
        for tick in range(4):
            leds.step(ctl, cfg, tick, probe_wlan=lambda: True, probe_sim=lambda: True)
        self.assertEqual(backend.calls, [(17, True), (22, True), (22, False), (22, True), (22, False)])
        for tick in range(4, 8):
            leds.step(ctl, cfg, tick, probe_wlan=lambda: False, probe_sim=lambda: False)
        self.assertEqual(backend.calls[5:], [(17, False)])  # Blau war schon aus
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


class SimulatorRunningTest(unittest.TestCase):
    """Gegen einen kleinen Stub-Server statt des echten Simulators."""

    def setUp(self):
        self.code = 200
        test = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                body = b"ok"
                self.send_response(test.code if self.path == "/health" else 404)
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

    def test_running_and_error_status(self):
        self.assertTrue(leds.simulator_running(self.cfg))
        self.code = 503
        self.assertFalse(leds.simulator_running(self.cfg))

    def test_down(self):
        self.server.shutdown()
        self.server.server_close()
        self.running = False
        self.assertFalse(leds.simulator_running(self.cfg, timeout=0.5))


if __name__ == "__main__":
    unittest.main()
