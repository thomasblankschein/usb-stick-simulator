"""deploy/enable-dwc2.sh und deploy/enable-leds.sh gegen typische config.txt-Varianten."""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "deploy" / "enable-dwc2.sh"
LED_SCRIPT = SCRIPT.parent / "enable-leds.sh"
LINE = "dtoverlay=dwc2,dr_mode=peripheral"

# Ende einer aktuellen Raspberry-Pi-OS-config.txt (Bookworm/Trixie)
CURRENT_IMAGE = """\
# For more options and information see
# http://rptl.io/configtxt
dtparam=audio=on
camera_auto_detect=1
display_auto_detect=1
auto_initramfs=1
dtoverlay=vc4-kms-v3d
max_framebuffers=2
disable_fw_kms_setup=1
arm_64bit=1
disable_overscan=1
arm_boost=1

[cm4]
otg_mode=1

[cm5]
dtoverlay=dwc2,dr_mode=host

[all]
"""


@unittest.skipIf(shutil.which("sh") is None or shutil.which("awk") is None, "sh/awk fehlen")
class EnableDwc2Test(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.config = Path(self.tmp.name) / "config.txt"

    def tearDown(self):
        self.tmp.cleanup()

    def run_script(self) -> str:
        proc = subprocess.run(["sh", str(SCRIPT), str(self.config)], capture_output=True, text=True, check=True)
        return proc.stdout

    def active_lines(self) -> list[tuple[str, str]]:
        """(Abschnitt, Zeile) für alle dwc2-Zeilen."""
        section, result = "", []
        for line in self.config.read_text().splitlines():
            if line.startswith("["):
                section = line.strip()
            elif "dwc2" in line and not line.lstrip().startswith("#"):
                result.append((section, line.strip()))
        return result

    def test_cm5_host_line_is_not_mistaken(self):
        self.config.write_text(CURRENT_IMAGE)
        out = self.run_script()
        self.assertIn("ergänzt", out)
        self.assertIn(("[all]", LINE), self.active_lines())
        self.assertTrue((self.config.parent / "config.txt.bak-usbstick").exists())

    def test_idempotent(self):
        self.config.write_text(CURRENT_IMAGE)
        self.run_script()
        before = self.config.read_text()
        self.assertIn("bereits", self.run_script())
        self.assertEqual(self.config.read_text(), before)

    def test_line_under_board_filter_does_not_count(self):
        self.config.write_text(f"[pi4]\n{LINE}\n")
        self.assertIn("ergänzt", self.run_script())

    def test_line_without_any_section_counts(self):
        self.config.write_text(f"{LINE}\ndtparam=audio=on\n")
        self.assertIn("bereits", self.run_script())

    def test_commented_line_does_not_count(self):
        self.config.write_text(f"[all]\n#{LINE}\n")
        self.assertIn("ergänzt", self.run_script())


@unittest.skipIf(shutil.which("sh") is None or shutil.which("awk") is None, "sh/awk fehlen")
class EnableLedsTest(unittest.TestCase):
    RUNNING = "dtoverlay=gpio-led,gpio=17,label=usbstick-running,trigger=default-on"
    SD = "dtoverlay=gpio-led,gpio=27,label=usbstick-sd,trigger=mmc0"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.config = Path(self.tmp.name) / "config.txt"

    def tearDown(self):
        self.tmp.cleanup()

    def run_script(self, *args: str) -> str:
        proc = subprocess.run(["sh", str(LED_SCRIPT), str(self.config), *args],
                              capture_output=True, text=True, check=True)
        return proc.stdout

    def lines(self) -> list[str]:
        return [line.strip() for line in self.config.read_text().splitlines()
                if "gpio-led" in line and not line.lstrip().startswith("#")]

    def test_adds_green_once(self):
        self.config.write_text(CURRENT_IMAGE)
        self.assertIn("ergänzt", self.run_script())
        self.assertEqual(self.lines(), [self.SD])
        before = self.config.read_text()
        self.assertNotIn("ergänzt", self.run_script())
        self.assertEqual(self.config.read_text(), before)

    def test_removes_old_yellow_kernel_led(self):
        # Zwischenstand: Gelb war kurz eine Kernel-LED und würde GPIO17 für den Dienst blockieren
        self.config.write_text(CURRENT_IMAGE + "\n[all]\n# USB-Stick-Simulator: Status-LEDs gelb = Pi läuft, "
                               f"grün = Zugriff auf die SD-Karte\n{self.RUNNING}\n{self.SD}\n")
        out = self.run_script()
        self.assertIn("entfernt", out)
        self.assertEqual(self.lines(), [self.SD])
        self.assertNotIn("gelb = Pi läuft", self.config.read_text())
        self.assertIn("dtparam=audio=on", self.config.read_text())

    def test_keeps_changed_gpio(self):
        self.config.write_text("[all]\ndtoverlay=gpio-led,gpio=5,label=usbstick-sd,trigger=mmc0\n")
        self.assertIn("bereits", self.run_script())
        self.assertEqual(self.lines(), ["dtoverlay=gpio-led,gpio=5,label=usbstick-sd,trigger=mmc0"])

    def test_custom_gpio_and_board_filter(self):
        self.config.write_text(f"[pi4]\n{self.SD}\n")   # gilt nicht für den Zero
        self.run_script("24")
        self.assertEqual(self.lines()[1:], ["dtoverlay=gpio-led,gpio=24,label=usbstick-sd,trigger=mmc0"])

    def test_label_prefix_does_not_count(self):
        self.config.write_text("[all]\ndtoverlay=gpio-led,gpio=5,label=usbstick-sdx\n")
        self.run_script()
        self.assertIn(self.SD, self.lines())


if __name__ == "__main__":
    unittest.main()
