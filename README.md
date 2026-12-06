# USB-Stick-Simulator

Ein Raspberry Pi Zero 2 W steckt am Resin-Drucker **Anycubic Photon M3** und gibt sich dort als
USB-Stick aus. Druckdateien (`.pm3` aus dem Slicer) lädst du über eine Web-Oberfläche im WLAN
hoch – kurz darauf liegen sie auf dem „Stick“. Kein Stick-Umstecken mehr.

```
 PC/Handy ──WLAN──▶ Pi Zero 2 W ──USB (Micro-USB-Datenport)──▶ Photon M3
   Web-Oberfläche     Ablage → FAT32-Image            sieht einen USB-Stick
```

## So funktioniert es

1. **Ablage:** Hochgeladene Dateien landen in `files/` auf der SD-Karte des Pi. Diese Ablage ist
   die einzige Wahrheit über den Stick-Inhalt.
2. **Image bauen:** Nach einer Änderung baut der Pi im Hintergrund ein komplett **neues**
   FAT32-Image (`mkfs.vfat` + `mcopy`, ohne mount). Der alte Stick bleibt währenddessen gesteckt.
3. **Tauschen:** Der Stick wird kurz virtuell abgezogen, das Image getauscht und wieder angesteckt
   (ca. 1–2 s). Für den Drucker sieht das aus wie Aus- und wieder Einstecken.
4. **Druckschutz:** Der Drucker liest die Schichten während des Drucks vom Stick – Abziehen
   bräche den Druck ab. Deshalb wartet der Tausch, bis der Drucker
   `USBSTICK_IDLE_SECONDS` (Standard 60 s) lang nichts gelesen hat. Gemessen wird das am
   Lesezähler des Loop-Geräts, über das das Image am USB-Gadget hängt. In der Web-Oberfläche
   lässt sich der Tausch mit „Trotzdem übernehmen“ erzwingen.

Warum nicht einfach Dateien ins gesteckte Image schreiben? Der Drucker cached das Dateisystem.
Ändert der Pi es unter ihm, sieht der Drucker Datenmüll oder zerstört das Dateisystem. Nur
Abziehen + Anstecken ist sicher.

Die Übernahme startet automatisch `USBSTICK_APPLY_DELAY` Sekunden (Standard 10) nach der
letzten Änderung – mehrere Uploads hintereinander ergeben also nur einen Tausch. Mit
`USBSTICK_APPLY_DELAY=0` gibt es nur den Knopf „Jetzt übernehmen“.

Der Stick ist standardmäßig **schreibgeschützt**. Der Drucker braucht nichts zu schreiben, und
alles, was er schreiben würde, ginge beim nächsten Tausch ohnehin verloren.

## Hardware

- Raspberry Pi **Zero 2 W** mit Raspberry Pi OS Lite (64 bit), eingerichtet wie unter
  [Pi einrichten](#pi-einrichten-raspberry-pi-imager) beschrieben. Der ältere Zero W geht auch,
  braucht aber die 32-bit-Version (ARMv6) und baut Images langsamer.
- Micro-USB-Kabel vom **Datenport** des Pi (mittlere Buchse, beschriftet „USB“, nicht „PWR“) zum
  USB-Port des Druckers. Der Pi wird darüber auch mit Strom versorgt.
- SD-Karte: Platz für die Dateien ×2 (beim Tausch existieren altes und neues Image kurz gleichzeitig)

Hinweis: Der Pi braucht nach dem Einschalten des Druckers ca. 30–40 s, bis der Stick erscheint.

### WLAN-Empfang prüfen

Der Zero hat nur eine Platinenantenne und keinen Anschluss für eine externe. Ein USB-WLAN-Stick
scheidet aus, weil der einzige Daten-USB-Port als Stick für den Drucker gebraucht wird. Am
Aufstellort deshalb den Pegel prüfen:

```bash
iw dev wlan0 link
```

Maßgeblich ist die Zeile `signal: -NN dBm` (nur sichtbar, wenn der Pi verbunden ist):

| Pegel | Bewertung |
|---|---|
| besser als −67 dBm | gut, auch für große Uploads |
| −67 bis −75 dBm | brauchbar, Uploads werden langsamer |
| −75 bis −80 dBm | wackelig, Abbrüche möglich |
| schlechter als −80 dBm | unzuverlässig |

Laufend beobachten (z. B. beim Verschieben des Pi): `watch -n 1 iw dev wlan0 link`.
Bei schwachem Empfang den Pi nicht in oder unter das Druckergehäuse legen (Metall schirmt ab),
mit einem längeren USB-Datenkabel außen anbringen oder einen 2,4-GHz-Repeater in die Nähe stellen.
Reicht das nicht: Der Zero 2 W lässt sich auf eine externe Antenne umbauen (U.FL-Buchse auf der
Platine, Pigtail auf eine RP-SMA-Buchse im Gehäuse). Das ist SMD-Lötarbeit und lässt die
Funkzulassung erlöschen.

### Gehäuse

Aufsteckgehäuse, das nur vom USB-A-Stecker in der Buchse des Druckers gehalten wird, flach an der
Seitenwand liegt und oben bündig mit dem schwarzen Sockel abschließt. Außenmaße 64 × 80 × 32 mm
(B × H × T), Pi hochkant, drei Status-LEDs im Deckel. Von außen gesehen liegt der Schalter des
Druckers links neben dem Gehäuse; die Antennenbuchse sitzt rechts unten in der hinteren
Seitenwand. Die Paddelantenne (Knickgelenk) zeigt von dort nach hinten und steht ab dem Gelenk
senkrecht nach oben – sie ragt damit etwa 33 mm hinter die Hinterkante des Druckers (geschätzt)
und bis 70 mm über den Sockel. Steht der Drucker mit der Rückseite an einer Wand, die Antenne
anders knicken (Parameter `ant_angle`).

- [`gehaeuse/gehaeuse.py`](gehaeuse/gehaeuse.py): parametrisches FreeCAD-Makro, alle Maße
  stehen oben im Dictionary `P`. Ausführen erzeugt das Modell neu, speichert
  `gehaeuse_usb_stick.FCStd` und exportiert die STL-Dateien.
- [`gehaeuse/stl/`](gehaeuse/stl): `Unterteil.stl`, `Deckel.stl`, `Klemme.stl`
- Im FreeCAD-Dokument zeigt die Gruppe „Platzhalter“ Druckerwand, Schalter, Pi, Winkeladapter,
  Kabelstecker, Antennenbuchse, Antenne, U.FL-Stecker, Pigtail (15 cm, als Schlaufe hinter dem
  Pi) und LEDs zur Kontrolle (wird nicht exportiert).
- Als Pi-Platzhalter dient `gehaeuse/Raspberry Pi Zero 2 W (vereinfacht).step`, falls vorhanden
  (Parameter `pi_step`), sonst ein Quader mit den Montagelöchern. Die vereinfachte Fassung ist aus
  dem Originalmodell `gehaeuse/Raspberry Pi Zero 2 W.STEP` (13 MB, Quelle:
  [GrabCAD – Raspberry Pi Zero 2 W](https://grabcad.com/library/raspberry-pi-zero-2-w-1)) abgeleitet: Platine mit allen Löchern unverändert, Buchsen und SD-Slot als
  Hüllkörper mit Steckeröffnungen (höchstens 0,05 mm Abweichung der Außenmaße), SMD-Teile als
  Quader – 1,2 MB.
- Die STL-Dateien aus Commit `2900e94` (erste Version) waren **spiegelverkehrt** und dürfen nicht
  gedruckt werden; ab der Version mit den LEDs stimmt die Lage.

**Verbindung zum Drucker:** Ein 90°-Winkeladapter USB-A-Stecker → USB-A-Buchse steckt in der
Druckerbuchse. Sein Körper liegt in Steckrichtung (ragt ca. 17 mm von der Wand weg), die Buchse
zeigt nach unten. Von unten steckt ein kurzes Kabel mit geraden Steckern (USB-A → Micro-USB) im
Adapter; es läuft hinter dem Pi zu dessen Datenbuchse. Der Pi liegt deshalb vor dem Adapter.

**Halt des Adapters:** Sein Stecker ragt durch eine Öffnung in einer 1 mm dünnen Lippe der
Rückwand, die Stirnseite des Körpers liegt dahinter in einer Tasche. Ein Käfig führt den Körper
seitlich und oben. Beim Abziehen nimmt die Lippe den Adapter mit, beim Aufstecken drückt die
Klemme (2× M2,5) auf seine Rückseite. Die Lippe kostet 1 mm Einstecktiefe: Steckt der Adapter
dadurch nicht sicher, `lip` verkleinern (z. B. 0,6 mm) oder auf 0 setzen und den Adapter
zusätzlich einkleben.

**Befestigungen** (gedruckt in PCTG, alle Gewinde als Einschmelzgewinde):

| Was | Schrauben | Einsätze | Ausführung |
|---|---|---|---|
| Pi | 4× M2,5 × 10, Panhead | 4× M2,5 × 5 | Abstandshalter Ø 6,5 mm, 19,5 mm hoch, mit Fußkegel Ø 8 mm; Einsatz oben, darunter Freiraum für das Schraubenende |
| Klemme | 2× M2,5 × 10, Panhead | 2× M2,5 × 5 | Säulen Ø 6,5 mm neben dem Buchsenturm (unter dem Adapterkörper); Platte 2 mm |
| Deckel hinten | 2× M3 Senkkopf, 8 mm (10 und 12 mm passen auch) | 2× M3 × 6 | Dome Ø 7,5 mm in den hinteren Ecken; Senkung im 3 mm dicken Deckel, Kopf bündig |
| Deckel vorne | – | – | 2 Haken: Zunge innen an der vorderen Wand, Nase rastet in ein Fenster der Wand |

Vorne ist kein Platz für Dome: Der Pi liegt dort direkt an der Wand. Den Deckel deshalb vorne
zuerst einhaken (Haken in die Fenster), dann hinten absenken und verschrauben. Die Bohrungen für
die Einsätze (`insert_m25_d` = 3,6 mm, `insert_m3_d` = 4,0 mm) an die Angaben des Herstellers
anpassen. Die Gruppe „Platzhalter“ enthält alle Schrauben zur Kontrolle der Kopffreiheit
(Panheads der Klemme 0,5 mm unter der Platine).

**Teile:**

| Teil | Hinweis |
|---|---|
| USB-Winkeladapter A-Stecker → A-Buchse, 90°, Buchse zeigt im Drucker nach unten | Fotos mit Lineal: `ref/USB-Winkeladapter_*.JPEG` (nur lokal) |
| USB-Kabel A → Micro-USB, gerade Stecker, ca. 15–20 cm | Datenkabel, kein reines Ladekabel |
| RP-SMA-Einbaubuchse mit U.FL-Pigtail, 15 cm | Bohrung 6,5 mm mit Abflachung in der hinteren Seitenwand |
| Paddelantenne 2,4 GHz mit Knickgelenk, RP-SMA, ca. 165 mm | Fotos: `ref/Antenne_*.JPEG` (nur lokal) |
| 6× Schraube M2,5 × 10, Panhead + 6 Einschmelzgewinde M2,5 × 5 | Pi (4), Klemme (2) |
| 2× Schraube M3 × 8, Senkkopf + 2 Einschmelzgewinde M3 × 6 | Deckel hinten |
| 3 LEDs 3 mm (rot, gelb, grün) mit Vorwiderständen, Litze | siehe [Status-LEDs](#status-leds) |

**Vor dem Druck nachmessen** und in `P` anpassen. Diese Werte sind aus dem Foto geschätzt bzw.
Standardwerte:

| Parameter | Wert | Was |
|---|---|---|
| `socket_z` | −17 mm | Buchsenmitte unter der Sockel-Oberkante |
| `x_min` / `x_max` | −18 / +46 mm | Gehäusekanten relativ zur Buchsenmitte (+ = nach hinten); Schalter ca. 36 mm davor, Hinterkante ca. 55 mm dahinter |
| `shell_w`, `shell_h`, `shell_len` | 12 × 4,5 × 12 mm | Stecker des Winkeladapters (Norm) |
| `adapter_l`, `adapter_w`, `adapter_h` | 16,2 × 16,8 × 6,0 mm | Körper des Winkeladapters (Länge in Steckrichtung × Breite × Höhe) |
| `tower_l`, `tower_w`, `tower_h`, `tower_offset` | 10 × 16 × 9 mm, 0,5 mm | Buchsenturm unter dem Körper, Abstand vom hinteren Ende |
| `cable_a_w`, `cable_a_t`, `cable_a_len` | 16 × 8 × 25 mm | Umspritzung des A-Steckers am Kabel |
| `micro_w`, `micro_t`, `micro_len` | 10,5 × 7 × 20 mm | Umspritzung des Micro-USB-Steckers; mit Biegeradius bestimmt sie `x_max` |
| `sma_hole`, `sma_flat`, `sma_y`, `sma_z` | 6,5 / 5,9 mm, Lage 15 / −64 mm | Einbaubuchse: Bohrung und Lage in der hinteren Seitenwand |
| `ant_*` | Ø 13,2 / Gelenk bei 31 mm / Paddel 17,7 × 9 mm, 165 mm lang | Antenne; Paddeldicke nicht fotografiert |

**Montage:** Einschmelzgewinde einsetzen (4 Abstandshalter, 2 Säulen, 2 Deckeldome) →
Winkeladapter von innen in den Käfig legen (Stecker durch die Lippe, Buchse nach unten), Klemme
verschrauben → Kabel unten in den Adapter stecken → Pi aufschrauben →
Micro-USB-Stecker in die Datenbuchse („USB“) → Antennenbuchse hinten unten einsetzen (Bund
innen, Mutter außen), Pigtail als Schlaufe hinter dem Pi auf
die U.FL-Buchse → LEDs von innen in die Hülsen im Deckel stecken (Kragen liegt innen an, mit einem
Tropfen Heißkleber sichern) und anschließen → Kabel einlegen, Deckel vorne einhaken, hinten
verschrauben. Die SD-Karte
ist durch den Schlitz unten mit einer Pinzette erreichbar.

**Druck:** Unterteil mit der Rückwand nach unten, Deckel mit der Außenseite nach unten, Klemme
flach. Material: PCTG (FDM); kein Filament mit Metall- oder Carbonanteil (WLAN). Die Haken
des Deckels stehen beim Druck senkrecht nach oben; ihre 1-mm-Nase druckt ohne Stützmaterial.

Nicht verifiziert: Das Gehäuse ist noch nicht gedruckt und nicht am Drucker anprobiert.

### Status-LEDs

| LED | Bedeutung | Anschluss |
|---|---|---|
| Rot | Stromversorgung aktiv | Pin 1 (3,3 V) → 470 Ω → LED → GND (Pin 6), ohne Software |
| Gelb | WLAN verbunden | GPIO17 (Pin 11) → 470 Ω → LED → GND (Pin 9) |
| Grün | Simulator läuft; **blinkt**, wenn die letzte Übernahme fehlgeschlagen ist | GPIO27 (Pin 13) → 470 Ω → LED → GND (Pin 14) |

Pin-Nummern = Stiftleiste des Pi (Pin 1 ist die eckige Lötöse). Bei der LED ist das lange Bein
die Anode (+), es zeigt zum Widerstand bzw. GPIO. 470 Ω ergeben etwa 2–3 mA – bei normalen
3-mm-LEDs gut sichtbar und weit unter der Belastungsgrenze der GPIOs. Für die grüne LED eine
„klassische“ grüne (ca. 2,1 V, 565–570 nm) nehmen: Reingrüne/blaugrüne LEDs brauchen etwa 3 V und
leuchten an 3,3 V kaum (dann 100 Ω).

Gelb und Grün schaltet der eigene Dienst `usb-stick-leds` (getrennt vom Simulator, damit Gelb das
WLAN auch anzeigt, wenn der Simulator steht). Er fragt jede Sekunde ab:

- **Gelb:** `/sys/class/net/wlan0/operstate` ist `up` (mit dem Access Point verbunden)
- **Grün:** `/health` des Simulators antwortet; steht `/api/status` auf Phase `error`, blinkt Grün

Geschaltet wird mit `pinctrl` (Raspberry Pi OS ab Bookworm). `install.sh` richtet den Dienst ein
und startet ihn neu – anders als der Simulator darf er jederzeit neu starten. GPIOs ändern oder
eine LED weglassen: `USBSTICK_LED_WLAN_GPIO` / `USBSTICK_LED_RUN_GPIO` in
`/etc/usb-stick-simulator.env` (`off` = keine LED), danach `sudo systemctl restart usb-stick-leds`.
Log: `journalctl -u usb-stick-leds -f`.

## Pi einrichten (Raspberry Pi Imager)

Einmalig vor der Installation: SD-Karte (ab 8 GB) mit dem
[Raspberry Pi Imager](https://www.raspberrypi.com/software/) am PC beschreiben.

1. **Gerät:** *Raspberry Pi Zero 2 W*
2. **Betriebssystem:** *Raspberry Pi OS (other) → Raspberry Pi OS Lite (64-bit)* (ohne Desktop)
3. **Speicher:** die SD-Karte
4. **Einstellungen anpassen** (Frage „OS-Anpassungen anwenden?“ mit *Einstellungen bearbeiten*
   beantworten; je nach Imager-Version heißen die Schritte etwas anders):
   - **Hostname:** `usb-stick-photon-m3`
   - **Benutzer:** `pi` mit eigenem Passwort (ein Standardpasswort gibt es nicht mehr)
   - **WLAN:** Name (SSID) und Passwort; **WLAN-Land `DE`** – ohne Land bleibt das WLAN aus.
     Der Zero 2 W kann nur 2,4 GHz.
   - **Gebietsschema:** Zeitzone `Europe/Berlin`, Tastatur `de`
   - **Dienste:** **SSH aktivieren** (Passwort oder öffentlicher Schlüssel)
5. Schreiben, SD-Karte in den Pi stecken, Pi mit Strom versorgen (zum Einrichten reicht ein
   Netzteil am Anschluss „PWR IN“).

Der erste Start dauert einige Minuten (inkl. eines automatischen Neustarts). Danach vom PC
anmelden – klappt `.local` nicht, die IP aus der FRITZ!Box (*Heimnetz → Netzwerk*) nehmen:

```bash
ssh pi@usb-stick-photon-m3.local
```

System auf den neuesten Stand bringen und neu starten:

```bash
sudo apt update && sudo apt upgrade -y
```

```bash
sudo reboot
```

Klappt die Anmeldung nicht, siehe [WLAN-Empfang prüfen](#wlan-empfang-prüfen); WLAN-Daten lassen
sich am Pi mit `sudo raspi-config` (*System Options → Wireless LAN*) nachtragen.

## Installation auf dem Pi

```bash
sudo apt install -y git                        # falls git fehlt
git clone https://github.com/thomasblankschein/usb-stick-simulator.git
cd usb-stick-simulator
sudo sh deploy/install.sh
sudo reboot
```

Das Skript installiert `python3`, `dosfstools`, `mtools`, schaltet den USB-Gadget-Modus ein
(`dtoverlay=dwc2,dr_mode=peripheral` in `config.txt`, Module `dwc2` und `libcomposite`),
kopiert das Programm nach `/opt/usb-stick-simulator`, legt `/etc/usb-stick-simulator.env` an
(falls nicht vorhanden) und aktiviert den systemd-Dienst `usb-stick-simulator`.

Danach: Web-Oberfläche unter `http://<pi-name>.local/`, Log mit
`journalctl -u usb-stick-simulator -f`.

Spätere Updates: siehe [Aktualisieren](#aktualisieren).

### Fehlersuche: „Kein USB-Device-Controller gefunden“

Der USB-Port läuft noch im Host-Modus. Prüfen:

```bash
ls /sys/class/udc
```

Leer → der Gadget-Modus ist nicht aktiv. In `/boot/firmware/config.txt` muss am Ende stehen:

```
[all]
dtoverlay=dwc2,dr_mode=peripheral
```

Achtung: Aktuelle Images enthalten bereits `dtoverlay=dwc2,dr_mode=host` unter `[cm5]`. Die
Zeile gilt nur für das Compute Module 5 und hilft dem Zero nicht. (Die erste Version von
`install.sh` hielt sie fälschlich für ausreichend und ergänzte nichts – mit dem aktuellen Stand
`git pull` und `sudo sh deploy/install.sh` erneut ausführen.) Danach `sudo reboot`; jetzt sollte
`ls /sys/class/udc` einen Eintrag wie `3f980000.usb` zeigen.

## Aktualisieren

**Nie während eines Drucks.** Ein Neustart des Pi zieht den Stick ab und bricht einen laufenden
Druck ab. Ein Neustart nur des Dienstes ist dagegen unkritisch (siehe unten).

### USB-Stick-Simulator

Im Projektordner auf dem Pi:

```bash
cd ~/usb-stick-simulator
git pull
sudo sh deploy/install.sh
sudo systemctl restart usb-stick-simulator
```

- `install.sh` kopiert das Programm neu nach `/opt/usb-stick-simulator` und aktualisiert die
  systemd-Unit. Die Konfiguration `/etc/usb-stick-simulator.env` und die hochgeladenen Dateien
  bleiben unverändert.
- Der Dienst-Neustart zieht den Stick **nicht** ab: Läuft das Gadget schon mit dem aktuellen
  Image, wird es übernommen.
- Meldet `install.sh` „… ergänzt … – Neustart nötig“, hat sich `config.txt` geändert. Dann statt
  des Dienst-Neustarts `sudo reboot` (Stick ist kurz weg).
- Neue Einstellungen: Mit `diff /etc/usb-stick-simulator.env deploy/usb-stick-simulator.env.example`
  sehen, ob neue Variablen dazugekommen sind, und bei Bedarf übernehmen.
- Installierte Version: in der Fußzeile der Web-Oberfläche oder per
  `curl -s http://localhost/api/status` (Feld `version`). Log nach dem Neustart:
  `journalctl -u usb-stick-simulator -n 30`.

### Betriebssystem

```bash
sudo apt update && sudo apt upgrade -y
```

Waren in der Ausgabe von `apt upgrade` Kernel- oder Firmware-Pakete dabei (Namen mit
`linux-image`, `raspi-firmware` oder `raspberrypi-kernel`), danach `sudo reboot` – sonst läuft
bis zum nächsten Neustart der alte Kernel. Im Zweifel einfach neu starten, wenn gerade nicht
gedruckt wird.

## Feste IP-Adresse

Damit die Web-Oberfläche immer unter derselben Adresse erreichbar ist (auch wenn `.local`
nicht auflöst), sollte der Pi eine feste IP bekommen. Die Beispiele gehen von einem
FRITZ!Box-Netz `192.168.178.0/24` aus. Passe Adresse, Gateway und DNS an dein Netz an. Die
gewählte Adresse darf nicht im DHCP-Bereich des Routers liegen, sonst kann sie doppelt vergeben
werden.

**Variante A – im Router (am einfachsten):** In der FRITZ!Box unter *Heimnetz → Netzwerk →* Pi
bearbeiten → „Diesem Netzwerkgerät immer die gleiche IPv4-Adresse zuweisen“. Am Pi ändert sich
nichts, Gateway und DNS kommen weiter per DHCP.

**Variante B – am Pi, Raspberry Pi OS Bookworm und neuer (NetworkManager):**

```bash
# Name der WLAN-Verbindung herausfinden (mit dem Raspberry Pi Imager eingerichtet: meist "preconfigured")
nmcli -t -f NAME,DEVICE connection show --active

sudo nmcli connection modify "preconfigured" \
    ipv4.method manual \
    ipv4.addresses 192.168.178.50/24 \
    ipv4.gateway 192.168.178.1 \
    ipv4.dns "192.168.178.1 1.1.1.1"
sudo nmcli connection up "preconfigured"
```

- `ipv4.addresses`: feste Adresse des Pi mit Netzmaske (`/24` = 255.255.255.0)
- `ipv4.gateway`: Router (Standard-Gateway)
- `ipv4.dns`: DNS-Server, mehrere durch Leerzeichen getrennt (hier Router, dann Cloudflare als Reserve)

Wer per SSH über WLAN verbunden ist, verliert mit `connection up` die Verbindung und meldet sich
danach unter der neuen Adresse an. Prüfen: `ip -4 addr show wlan0`, `ip route` (Zeile
`default via 192.168.178.1`) und `resolvectl status` bzw. `cat /etc/resolv.conf`. Zurück auf
DHCP: `sudo nmcli connection modify "preconfigured" ipv4.method auto ipv4.addresses "" ipv4.gateway "" ipv4.dns ""`.

**Variante C – ältere Versionen (Bullseye, dhcpcd):** am Ende von `/etc/dhcpcd.conf` ergänzen und
neu starten:

```
interface wlan0
static ip_address=192.168.178.50/24
static routers=192.168.178.1
static domain_name_servers=192.168.178.1 1.1.1.1
```

Welche Variante gilt, zeigt `systemctl is-active NetworkManager` (`active` → Variante B).

## Konfiguration

Umgebungsvariablen in `/etc/usb-stick-simulator.env`, alle optional. Vollständige Liste mit
Erklärungen: [`deploy/usb-stick-simulator.env.example`](deploy/usb-stick-simulator.env.example).

| Variable | Standard | Bedeutung |
|---|---|---|
| `USBSTICK_DATA_DIR` | `/var/lib/usb-stick-simulator` | Ablage (`files/`) und Images (`images/`) |
| `USBSTICK_IMAGE_SIZE_MB` | `4096` | nominelle Stick-Größe (Sparse-Datei, belegt nur den Inhalt) |
| `USBSTICK_LABEL` | `PHOTON` | Datenträgername |
| `USBSTICK_GADGET` | `configfs` | `fake` für Entwicklung ohne USB-Hardware |
| `USBSTICK_READONLY` | `true` | Stick schreibgeschützt anbieten |
| `USBSTICK_APPLY_DELAY` | `10` | Sekunden bis zur automatischen Übernahme, `0` = nur per Knopf |
| `USBSTICK_IDLE_SECONDS` | `60` | so lange darf der Drucker nichts gelesen haben, bevor getauscht wird |
| `USBSTICK_REPLUG_PAUSE` | `1.5` | Pause zwischen Abziehen und Anstecken |
| `USBSTICK_HOST` / `USBSTICK_PORT` | `0.0.0.0` / `80` | Web-Oberfläche |
| `USBSTICK_WEB_USER` / `USBSTICK_WEB_PASSWORD` | – | optionaler Passwortschutz (HTTP Basic) |
| `LOG_LEVEL` | `info` | `debug`, `info`, `warning`, `error` |

`USBSTICK_IDLE_SECONDS` muss länger sein als die längste Pause zwischen zwei Lesezugriffen
während eines Drucks (Belichtung + Hub einer Schicht; am echten Druck im Log mit
`LOG_LEVEL=debug` bzw. an „Letzter Lesezugriff“ in der Oberfläche beobachten). Zu kurz → ein laufender Druck kann abbrechen; zu lang → Uploads erscheinen später.

## Web-Oberfläche und API

Die Seite zeigt Stick-Status, letzten Lesezugriff, Dateiliste (mit Markierung „noch nicht auf
dem Stick“), Belegung, Upload per Drag & Drop und die Knöpfe „Jetzt übernehmen“ bzw.
„Trotzdem übernehmen“.

| Methode | Pfad | |
|---|---|---|
| `GET` | `/api/status` | Zustand (Phase, Druckeraktivität, Dateien auf dem Stick, Belegung, letzter Fehler) |
| `GET` | `/api/files` | Dateien in der Ablage |
| `PUT` | `/api/files/<name>` | Datei hochladen, Rohdaten im Body, `Content-Length` Pflicht |
| `DELETE` | `/api/files/<name>` | Datei löschen |
| `POST` | `/api/apply` | sofort übernehmen; `?force=1` auch, wenn der Drucker gerade liest |
| `GET` | `/health` | `ok` (ohne Anmeldung) |

Beispiel:

```bash
curl -T "Halter v2.pm3" "http://usbstick.local/api/files/Halter%20v2.pm3"
```

Dateinamen werden für FAT bereinigt: nur ASCII (Umlaute → ae/oe/ue/ss), keine Pfade, keine
Sonderzeichen außer ` ._-()+`, höchstens 100 Zeichen. Die Antwort enthält den tatsächlich
gespeicherten Namen. Eine gleichnamige Datei (auch in anderer Groß-/Kleinschreibung) wird ersetzt.

Phasen in `/api/status`: `idle`, `pending` (Übernahme folgt), `manual` (Knopf drücken),
`building`, `waiting` (Drucker liest), `swapping`, `error`.

## Entwicklung (Windows + WSL)

Ohne Pi läuft alles mit dem Fake-Gadget in der WSL (braucht `mtools` und `dosfstools`:
`sudo apt install mtools dosfstools`):

```bash
USBSTICK_GADGET=fake USBSTICK_DATA_DIR=/tmp/usbstick-dev USBSTICK_PORT=8080 python3 -m usbstick
```

Dann `http://localhost:8080/` im Windows-Browser öffnen.

Tests (nur Standardbibliothek, kein Test-Framework):

```bash
python3 -m unittest discover -s tests
```

Die Image-, Ablauf- und API-Tests brauchen `mtools`/`dosfstools` und werden sonst übersprungen.

## Stand

- Getestet (WSL): Image-Bau mit echtem mtools (Inhalt byte-genau zurückgelesen), gesamter Ablauf
  mit Fake-Gadget (automatische und manuelle Übernahme, Warten bei Druckeraktivität, Erzwingen,
  Neustart, Fehler und Erholung), Web-API und Oberfläche im Browser, configfs-Steuerung gegen
  einen nachgebauten sysfs-Baum.
- **Nicht getestet:** echter Pi Zero 2 W (configfs/dwc2, Loop-Gerät, Lesezähler), der Photon M3 am
  simulierten Stick, Dauer des Image-Baus mit großen Dateien auf dem Pi. Offen ist insbesondere,
  ob der Photon M3 während des Drucks tatsächlich laufend vom Stick liest (dann greift der
  Druckschutz) und ob er einen schreibgeschützten Stick akzeptiert (sonst
  `USBSTICK_READONLY=false`).

## Aufbau

```
usbstick/
  __main__.py   Start, Signale
  config.py     Umgebungsvariablen
  library.py    Ablage: Upload (atomar über .part), Löschen, Namensbereinigung, Snapshot per Hardlinks
  image.py      FAT32-Image bauen und prüfen (mkfs.vfat, mcopy, mdir), Manifest
  gadget.py     ConfigfsGadget (Kernel, Loop-Gerät, Lesezähler), FakeGadget
  manager.py    Ablauf: Änderungen → Image bauen → auf Leerlauf warten → tauschen
  leds.py       Status-LEDs (eigener Dienst): gelb = WLAN, grün = Simulator läuft
  server.py     HTTP-Server und API (http.server)
  web/index.html  Oberfläche
deploy/         install.sh, enable-dwc2.sh, systemd-Units (Simulator, LEDs), Beispielkonfiguration
gehaeuse/       FreeCAD-Makro, Modell und STL des Aufsteckgehäuses
tests/          unittest
```
