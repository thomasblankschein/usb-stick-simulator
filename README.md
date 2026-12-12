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

Aufsteckgehäuse, das nur vom USB-A-Stecker in der Buchse des Druckers gehalten wird und flach an
der Seitenwand liegt. Es ist so knapp wie möglich um Adapter, Pi, Stecker und Kabel gebaut:
Außenmaße 49 × 99,3 × 30 mm (B × H × T), Pi hochkant, vier Status-LEDs als Reihe unten mittig im Deckel. Die Oberkante
liegt direkt über dem Winkeladapter, rund 12 mm unter der Oberkante des schwarzen Sockels; die
Unterkante 111 mm darunter, 9 mm über der Tischplatte (Sockel-Oberkante bis Tisch: 120 mm,
Parameter `table_z` – das Makro bricht ab, wenn das Gehäuse den Tisch erreichen würde). Von außen
gesehen liegt der Schalter des Druckers links neben dem Gehäuse. Die Antennenbuchse sitzt hinten
in der Oberseite; die Paddelantenne (Knickgelenk) steht von dort senkrecht nach oben, neben der
Haube, bis etwa 155 mm über den Sockel. Mit dem Gelenk lässt sie sich nach vorne oder hinten
entlang der Wand abknicken (Parameter `ant_angle`).

**Form und Lüftung:** Der Umriss hat große Eckenradien (R5, `edge_r`), der Deckel eine
umlaufende Fase (`lid_chamfer`). Zwischen Unterteil und Deckel läuft eine Schattenfuge, eine
kleine Fase an beiden Teilen (`joint_chamfer`). Die Lüftung nutzt den Kamineffekt: kühle Luft kommt
durch 9 Langlöcher im Boden herein, steigt am hochkant stehenden Pi auf und zieht durch 10
Langlöcher in der Oberseite direkt über dem Pi und durch das Lüftungsgitter im Deckel ab. Das
Gitter besteht aus diagonalen Schlitzen in einem abgerundeten Feld über fast die ganze Höhe des
Deckels (`grille_*`); um die obere Deckelschraube bleibt ein runder Steg stehen. Die LED-Reihe
sitzt in einer flachen Mulde (`led_recess`). Offene Fläche insgesamt ca. 1700 mm² (Boden 334,
Oberseite 103, Deckel 1279 mm²; das Makro meldet die Werte beim Ausführen), vorher waren es
5 Schlitze mit 160 mm². In der Oberseite sind die Schlitze kurz, weil darunter Winkeladapter,
Klemme und Antennenbuchse liegen.

- [`gehaeuse/gehaeuse.py`](gehaeuse/gehaeuse.py): parametrisches FreeCAD-Makro, alle Maße
  stehen oben im Dictionary `P`. Die Außenmaße rechnet `layout()` daraus aus (nur die Vorderkante
  `x_min` ist fest). Ausführen erzeugt das Modell neu, speichert `gehaeuse_usb_stick.FCStd` und
  exportiert die STL-Dateien.
- [`gehaeuse/stl/`](gehaeuse/stl): `Unterteil.stl`, `Deckel.stl`, `Klemme.stl`
- Im FreeCAD-Dokument zeigt die Gruppe „Platzhalter“ Druckerwand, Tisch, Schalter, Pi mit
  SD-Karte, Winkeladapter, Kabel mit beiden Steckern und Knickschutztüllen, Antennenbuchse,
  Antenne, U.FL-Stecker, Pigtail (15 cm, als Wendel hinter dem Pi), Schrauben und LEDs zur
  Kontrolle (wird nicht exportiert). Beim Ausführen meldet das Makro Außenmaße, Kabellänge,
  kleinsten Biegeradius des Kabels und die offene Fläche der Lüftung.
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
zeigt nach unten. Von unten steckt ein Kabel im Adapter: gerader USB-A-Stecker →
Micro-USB-**Winkelstecker** mit Abgang nach unten, 11 cm zwischen den Knickschutztüllen, ca.
5,5 mm dick. Es läuft vom A-Stecker senkrecht hinter dem Pi hinab, als weiter U-Bogen (Radius
ca. 12 mm, im Modell mindestens 9 mm) unter dem Pi hindurch und neben der Platine senkrecht
hinauf in den Winkelstecker. Der Pi liegt deshalb vor dem Adapter. Für eine engere Schlaufe ist
das Kabel zu dick und für den direkten Weg zu lang – daher die Höhe des Gehäuses.

**Halt des Adapters:** Sein Stecker ragt durch eine Öffnung in einer 1 mm dünnen Lippe der
Rückwand, die Stirnseite des Körpers liegt dahinter in einer Tasche. Ein Käfig führt den Körper
seitlich, oben liegt die Deckenwand des Gehäuses auf. Beim Abziehen nimmt die Lippe den Adapter
mit. Beim Aufstecken drückt die Klemme auf seine Rückseite: eine 2-mm-Platte zwischen Adapter und
Pi, gehalten von den beiden oberen Pi-Schrauben. Die Lippe kostet 1 mm Einstecktiefe: Steckt der
Adapter dadurch nicht sicher, `lip` verkleinern (z. B. 0,6 mm) oder auf 0 setzen und den Adapter
zusätzlich einkleben.

**Befestigungen** (gedruckt in PCTG, alle Gewinde als Einschmelzgewinde):

| Was | Schrauben | Einsätze | Ausführung |
|---|---|---|---|
| Pi unten | 2× M2,5 × 10, Panhead | 2× M2,5 × 5 | Abstandshalter Ø 6,5 mm, 17,2 mm hoch, mit Fußkegel Ø 8 mm; Einsatz oben, darunter Freiraum für das Schraubenende |
| Pi oben + Klemme | 2× M2,5 × 10, Panhead | 2× M2,5 × 5 | Schraube geht durch Pi und Klemme in die Abstandshalter neben dem Adapterkörper; diese enden an der Rückseite des Adapters |
| Deckel | 2× M3 Senkkopf, 8 mm (10 und 12 mm passen auch) | 2× M3 × 6 | oben hinten ein kurzer Dom an der hinteren Wand (Unterseite 45° schräg, druckt ohne Stütze), unten vorne ein Dom in der Ecke (hinten unten läuft das Kabel); Senkung im 3 mm dicken Deckel, Kopf bündig |
| Deckel vorne | – | – | 2 Haken: Zunge innen an der vorderen Wand, Nase rastet in ein Fenster der Wand |

Neben dem Pi ist vorne kein Platz für Dome: Er liegt dort direkt an der Wand. Den Deckel deshalb
vorne zuerst einhaken (Haken in die Fenster), dann absenken und verschrauben. Die Bohrungen für
die Einsätze (`insert_m25_d` = 3,6 mm, `insert_m3_d` = 4,0 mm) an die Angaben des Herstellers
anpassen. Die Gruppe „Platzhalter“ enthält alle Schrauben zur Kontrolle von Kopffreiheit und Länge.

**Teile:**

| Teil | Hinweis |
|---|---|
| USB-Winkeladapter A-Stecker → A-Buchse, 90°, Buchse zeigt im Drucker nach unten | Fotos mit Lineal: `ref/USB-Winkeladapter_*.JPEG` (nur lokal) |
| USB-Kabel A (gerade) → Micro-USB-Winkelstecker, Abgang nach unten, 11 cm zwischen den Tüllen | Datenkabel, kein reines Ladekabel. Stecker im Modell nach Fotos mit Lineal; ein anderes Kabel: `cable_len`, `cable_d` und die Steckermaße anpassen, das Makro passt die Höhe an |
| RP-SMA-Einbaubuchse mit U.FL-Pigtail, 15 cm | Bohrung 6,5 mm mit Abflachung in der Oberseite |
| Paddelantenne 2,4 GHz mit Knickgelenk, RP-SMA, ca. 165 mm | Fotos: `ref/Antenne_*.JPEG` (nur lokal) |
| 4× Schraube M2,5 × 10, Panhead + 4 Einschmelzgewinde M2,5 × 5 | Pi (oben zugleich Klemme) |
| 2× Schraube M3 × 8, Senkkopf + 2 Einschmelzgewinde M3 × 6 | Deckel |
| 4 LEDs 3 mm (rot, grün, gelb, blau) mit Vorwiderständen, Litze | siehe [Status-LEDs](#status-leds) |

**Vor dem Druck nachmessen** und in `P` anpassen. Diese Werte sind aus dem Foto geschätzt bzw.
Standardwerte:

| Parameter | Wert | Was |
|---|---|---|
| `socket_z` | −17 mm | Buchsenmitte unter der Sockel-Oberkante |
| `table_z` | −120 mm | Tischplatte unter der Sockel-Oberkante (gemessen) |
| `x_min` | −18 mm | Vorderkante relativ zur Buchsenmitte; Schalter ca. 36 mm davor. Die Hinterkante (+31 mm) ergibt sich aus dem Winkelstecker |
| `shell_w`, `shell_h`, `shell_len` | 12 × 4,5 × 12 mm | Stecker des Winkeladapters (Norm) |
| `adapter_l`, `adapter_w`, `adapter_h` | 16,2 × 16,8 × 6,0 mm | Körper des Winkeladapters (Länge in Steckrichtung × Breite × Höhe). `adapter_l` bestimmt, wo Klemme und Pi liegen, `adapter_h` die Oberkante des Gehäuses |
| `tower_l`, `tower_w`, `tower_h`, `tower_offset` | 10 × 16 × 9 mm, 0,5 mm | Buchsenturm unter dem Körper, Abstand vom hinteren Ende |
| `cable_len`, `cable_d` | 110 / 5,5 mm | Kabel zwischen den Tüllen (gemessen) und Durchmesser (aus Foto) – bestimmen die Höhe des Gehäuses |
| `cable_a_w`, `cable_a_len`, `a_boot_*` | 15,7 × 22 mm, Tülle 10,5 mm, Ø 9,6 → 7,8 | A-Stecker (Foto); Dicke `cable_a_t` 8 mm geschätzt |
| `micro_*` | Überstand 12,5, über/unter der Mitte 5,2 / 8, Tülle Ø 8,2 × 9,3 mm | Winkelstecker (Foto); Dicke `micro_t` 8,2 mm geschätzt – bestimmt die Tiefe, der Überstand die Breite |
| `sma_hole`, `sma_flat`, `sma_x`, `sma_y` | 6,5 / 5,9 mm, Lage 19,3 / 9,5 mm | Einbaubuchse: Bohrung und Lage in der Oberseite |
| `ant_*` | Ø 13,2 / Gelenk bei 31 mm / Paddel 17,7 × 9 mm, 165 mm lang | Antenne; Paddeldicke nicht fotografiert |

**Montage:** Einschmelzgewinde einsetzen (4 Abstandshalter, 2 Deckeldome) → Antennenbuchse oben
einsetzen (Bund innen, Mutter außen) → Winkeladapter von innen in den Käfig legen (Stecker durch
die Lippe, Buchse nach unten) → Kabel unten in den Adapter stecken → Klemme auf die Rückseite des
Adapters legen → Pi auflegen und mit 4 Schrauben festschrauben (die oberen beiden halten die
Klemme) → Winkelstecker in die Datenbuchse („USB“), Kabelbogen unter den Pi legen → Pigtail
auf die U.FL-Buchse, unter dem Winkelstecker um die Platinenkante und als Wendel hinter den Pi →
LEDs von innen in den Halter unten im Deckel stecken (Kragen liegt in der Nut innen am Deckel an,
mit einem Tropfen Heißkleber sichern) und mit Litze an die Stiftleiste anschließen; den
Kabelbogen darunter bei Bedarf etwas nach unten drücken → Deckel vorne einhaken und
verschrauben. An die SD-Karte kommt man nur bei abgenommenem Deckel (der frühere Schlitz im Boden
liegt jetzt fast 3 cm unter der Karte, darüber läuft das Kabel; `sd_slot_w` > 0 schaltet ihn
wieder ein).

**Druck:** Unterteil mit der Rückwand nach unten, Deckel mit der Außenseite nach unten, Klemme
flach. Material: PCTG (FDM); kein Filament mit Metall- oder Carbonanteil (WLAN). Die Haken
des Deckels stehen beim Druck senkrecht nach oben; ihre 1-mm-Nase druckt ohne Stützmaterial.
Die Langlöcher in Boden und Oberseite stehen beim Druck senkrecht (oben nur 2,4 mm Brücke), die
Stege dazwischen sind 1,2 mm breit (3 Bahnen mit 0,4-mm-Düse). Die LED-Mulde liegt beim Druck
unten auf dem Bett; die Schicht darüber überbrückt 5,4 mm.

Nicht verifiziert: Das Gehäuse ist noch nicht gedruckt und nicht am Drucker anprobiert. Der
Kabelverlauf ist ein Modell – ein echtes Kabel legt sich etwas anders. Ob die
senkrechte Antenne beim Abnehmen der Haube stört, am Drucker prüfen (sie steht 3–16 mm vor der
Wand).

### Status-LEDs

Im Deckel sitzen vier LEDs als waagerechte Reihe unten mittig, von außen gesehen von links nach
rechts rot, grün, gelb, blau (Bohrungen Ø 3 mm, 4 mm Mittenabstand).

| LED | Bedeutung | Geschaltet von | Anschluss |
|---|---|---|---|
| Rot | Strom | – (direkt an 3,3 V) | Pin 1 (3,3 V) → 470 Ω → LED → GND (Pin 6) |
| Grün | Zugriff auf die SD-Karte (flackert beim Lesen und Schreiben) | Kernel, Trigger `mmc0` | GPIO27 (Pin 13) → 470 Ω → LED → GND (Pin 14) |
| Gelb | WLAN verbunden | Dienst `usb-stick-leds` | GPIO17 (Pin 11) → 470 Ω → LED → GND (Pin 9) |
| Blau | leuchtet dauerhaft, solange der USB-Stick-Simulator läuft und der Stick leer ist; **blinkt** mit 1 Hz, sobald Dateien auf dem Stick liegen | Dienst `usb-stick-leds` | GPIO22 (Pin 15) → 100 Ω → LED → GND (Pin 20) |

#### Verkabelung an der 40-poligen Stiftleiste

![Verkabelung der vier Status-LEDs an der Stiftleiste des Pi Zero 2 W](docs/led-verkabelung.svg)

In der Grafik liegen die LEDs so nebeneinander, dass sich keine Leitungen kreuzen; im Deckel ist
die Reihenfolge von außen rot, grün, gelb, blau. Dasselbe als Text:

Lage der Stiftleiste – Pi von oben (Bauteilseite), `X` = belegt, `o` = frei:

```
+----------------------------------------------------------+
|      2 o o X o o o X o o X o o o o o o o o o o 40        |
|      1 X o o o X X X X o o o o o o o o o o o o 39        |
|                                                          |
|SD-Karte           Raspberry Pi Zero 2 W                  |
|                                                          |
|         mini-HDMI                     USB   PWR          |
+----------------------------------------------------------+
```

Pin 1 liegt an der Seite der SD-Karte in der inneren Reihe (eckige Lötöse), die geraden Pins
liegen am Platinenrand. Belegt sind nur Pins aus der ersten Hälfte (1–20):

```
                               Pin           Pin
                                   +-------+
Rot  + über 470 Ohm  --> 3,3 V   1 | X   o | 2   5 V
                         GPIO2   3 | o   o | 4   5 V
                         GPIO3   5 | o   X | 6   GND     <-- Rot  - direkt
                         GPIO4   7 | o   o | 8   GPIO14
Gelb - direkt        --> GND     9 | X   o | 10  GPIO15
Gelb + über 470 Ohm  --> GPIO17 11 | X   o | 12  GPIO18
Grün + über 470 Ohm  --> GPIO27 13 | X   X | 14  GND     <-- Grün - direkt
Blau + über 100 Ohm  --> GPIO22 15 | X   o | 16  GPIO23
                         3,3 V  17 | o   o | 18  GPIO24
                         GPIO10 19 | o   X | 20  GND     <-- Blau - direkt
                                21 | o   o | 22
                                   :  ...  :
                                39 | o   o | 40
                                   +-------+
                                     ^   ^
                                 innen   Platinenrand
```

Jede LED ist ein eigener Stromkreis (`+` = Anode, langes Bein; `-` = Kathode, kurzes Bein an
der abgeflachten Seite des Kragens):

```
Rot   Pin  1 (3,3 V)  ---[ 470 Ohm ]---(+ LED -)---  Pin  6 (GND)
Grün  Pin 13 (GPIO27) ---[ 470 Ohm ]---(+ LED -)---  Pin 14 (GND)
Gelb  Pin 11 (GPIO17) ---[ 470 Ohm ]---(+ LED -)---  Pin  9 (GND)
Blau  Pin 15 (GPIO22) ---[ 100 Ohm ]---(+ LED -)---  Pin 20 (GND)
```

Der Widerstand darf auch auf der GND-Seite sitzen; wichtig ist nur die Richtung der LED.

Pin-Nummern = Stiftleiste des Pi (Pin 1 ist die eckige Lötöse). Bei der LED ist das lange Bein
die Anode (+), es zeigt zum Widerstand bzw. GPIO. 470 Ω ergeben etwa 2–3 mA – bei normalen
3-mm-LEDs gut sichtbar und weit unter der Belastungsgrenze der GPIOs. Blaue LEDs brauchen etwa
3 V und leuchten an 3,3 V mit 470 Ω kaum, deshalb 100 Ω. Für die grüne LED eine „klassische“
grüne (ca. 2,1 V, 565–570 nm) nehmen: Reingrüne/blaugrüne LEDs brauchen ebenfalls etwa 3 V (dann
auch 100 Ω).

**Grün** schaltet der Kernel selbst, ohne Software: `install.sh` trägt dafür über
`deploy/enable-leds.sh` eine Zeile in `config.txt` ein (wirksam nach dem Neustart):

```
dtoverlay=gpio-led,gpio=27,label=usbstick-sd,trigger=mmc0
```

Grün zeigt jeden Zugriff auf die SD-Karte: das Bauen eines Images, aber auch Lesezugriffe des
Druckers, soweit sie nicht aus dem Zwischenspeicher bedient werden. Anderer GPIO: die Zeile in
`config.txt` von Hand ändern (`install.sh` erkennt sie am Label und lässt sie stehen). Eine
Zeile mit `label=usbstick-running` aus einer kurzzeitigen Zwischenversion (Gelb als Kernel-LED)
entfernt das Skript, weil sie GPIO17 für den Dienst blockieren würde.

**Gelb und Blau** schaltet der eigene Dienst `usb-stick-leds` (getrennt vom Simulator, damit
Gelb das WLAN auch anzeigt, wenn der Simulator steht). Er fragt jede Sekunde ab:

- **Gelb:** `/sys/class/net/wlan0/operstate` ist `up` (mit dem Access Point verbunden)
- **Blau:** `/api/status` des Simulators antwortet – dann leuchtet Blau, solange der simulierte
  Stick leer ist, und blinkt mit 1 Hz (0,5 s an, 0,5 s aus), sobald Dateien darauf liegen. Es
  zählt, was der Drucker sieht (`stickFiles`): Eine hochgeladene Datei lässt Blau erst blinken,
  wenn sie übernommen ist. Hängt oder steht der Simulator, geht Blau spätestens nach ein paar
  Sekunden aus. Ist die Anmeldung eingeschaltet, nimmt der Dienst dieselben Zugangsdaten aus
  `/etc/usb-stick-simulator.env`

Geschaltet wird mit `pinctrl` (Raspberry Pi OS ab Bookworm). `install.sh` richtet den Dienst ein
und startet ihn neu – anders als der Simulator darf er jederzeit neu starten. GPIOs ändern oder
eine LED weglassen: `USBSTICK_LED_WLAN_GPIO` / `USBSTICK_LED_SERVICE_GPIO` in
`/etc/usb-stick-simulator.env` (`off` = keine LED; 27 gehört Grün), Schnittstelle:
`USBSTICK_LED_INTERFACE`, Abfragetakt: `USBSTICK_LED_INTERVAL`; danach
`sudo systemctl restart usb-stick-leds`. Log: `journalctl -u usb-stick-leds -f`.

Eine fehlgeschlagene Übernahme zeigen die LEDs nicht an (früher blinkte dafür Grün) – sie steht
in der Web-Oberfläche.

Nicht verifiziert: Die Kernel-LED (Grün) ist noch nicht auf dem Pi ausprobiert. Leuchtet sie
nicht, zeigt `ls /sys/class/leds`, ob `usbstick-sd` angelegt wurde, und
`cat /sys/class/leds/usbstick-sd/trigger`, welche Trigger es gibt (die SD-Karte ist beim Zero
2 W `mmc0`).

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
(falls nicht vorhanden) und aktiviert den systemd-Dienst `usb-stick-simulator`. Außerdem stellt
es das System so ein, dass es weniger auf die SD-Karte schreibt (siehe
[Schutz bei hartem Ausschalten](#schutz-bei-hartem-ausschalten)).

Danach: Web-Oberfläche unter `http://<pi-name>.local/`, Log mit
`journalctl -u usb-stick-simulator -f`.

Spätere Updates: siehe [Aktualisieren](#aktualisieren).

### Schutz bei hartem Ausschalten

Hängt der Pi am USB-Port des Druckers, ist jedes Ausschalten des Druckers ein hartes Abschalten
des Pi. Schreibt das System in diesem Moment auf die SD-Karte, können Dateien beschädigt werden –
typisches Bild: `apt` stürzt mit „Bus error“ ab, oder Systembefehle fehlen plötzlich.
`install.sh` ruft deshalb `deploy/harden.sh` auf, das die Schreibzugriffe stark verringert:

| Was | Wirkung |
|---|---|
| `apt-daily`, `apt-daily-upgrade`, `man-db` (Timer) ausgeschaltet, `unattended-upgrades` aus, falls installiert | keine Paket-Downloads und Cache-Neubauten im Hintergrund mehr – Updates nur noch von Hand |
| Systemlog nur im RAM (`/etc/systemd/journald.conf.d/usb-stick-simulator.conf`, höchstens 16 MB), `rsyslog` aus, falls installiert | Log schreibt nicht mehr auf die Karte, **geht aber beim Neustart verloren** |
| Auslagerungsdatei (`dphys-swapfile`) aus | keine Swap-Schreibzugriffe; Swap im RAM (zram) bleibt |
| `noatime` für `/` und `/boot/firmware` in `/etc/fstab` | Lesen schreibt keine Zugriffszeiten |
| `fsck.repair=yes` in `cmdline.txt` | Dateisystemfehler werden beim Start automatisch repariert (bei aktuellen Images meist schon gesetzt) |

Das Skript ändert nur, was fehlt, legt vorher Sicherungen an (`*.bak-usbstick-harden`) und lässt
eine von Hand gesetzte `fsck.repair`-Einstellung stehen. Der Simulator selbst schreibt seine
Dateien so, dass nach einem Stromausfall die alte oder die neue Fassung vollständig da ist
(Zwischendatei, `fsync`, Umbenennen, `fsync` des Ordners) – das gilt für Uploads, Images, deren
Manifest und den Zeiger auf das aktuelle Image.

Ein Restrisiko bleibt: Während eines Uploads oder Image-Baus wird weiter geschrieben, und
billige Karten können bei Stromausfall auch intern Daten verlieren. Deshalb: eine Markenkarte
(A1/A2, besser „High Endurance“) und ein ausreichend starker USB-Port bzw. ein eigenes Netzteil.
Komplett schreibgeschützt (System im RAM-Overlay, Daten auf eigener Partition) wäre noch
robuster, macht aber Updates umständlicher.

Weil `apt` nicht mehr automatisch läuft: Betriebssystem ab und zu von Hand aktualisieren (siehe
[Aktualisieren](#betriebssystem)). Alte Logs von vorher liegen ggf. noch in `/var/log/journal`
und können gelöscht werden (`sudo rm -rf /var/log/journal`).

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
  `journalctl -u usb-stick-simulator -n 30` (das Log liegt nur im RAM und beginnt mit jedem
  Neustart neu).
- Bricht `install.sh` gleich am Anfang bei den Paketen mit „Bus error“ ab, ist meist der
  apt-Cache beschädigt oder die Karte voll: `df -h /` prüfen, dann
  `sudo rm -f /var/cache/apt/*.bin && sudo apt-get update` und `install.sh` erneut. Fehlen
  sogar Befehle wie `df`, ist das System selbst beschädigt – Karte neu aufsetzen.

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
| `GET` | `/api/openapi.json` | formale Beschreibung der API (OpenAPI 3.1) |
| `GET` | `/api/docs` | Testseite: alle Endpunkte mit Formularen zum Ausprobieren |

**OpenAPI und Testseite:** `/api/openapi.json` beschreibt alle Endpunkte mit Parametern,
Statuscodes und den JSON-Strukturen (`Status`, `FileInfo`, …); importierbar z. B. in Postman,
Bruno oder den Swagger-Editor. Ist die Anmeldung eingeschaltet, enthält sie HTTP Basic als
Sicherheitsschema. `/api/docs` (auch verlinkt unten in der Web-Oberfläche) baut aus dieser
Beschreibung eine Testseite: Endpunkt aufklappen, Parameter eintragen bzw. Datei wählen,
„Ausführen“ – angezeigt werden Status, Dauer, Antwort und der passende `curl`-Befehl. Löschen und
`force=1` fragen vorher nach. Die Seite braucht kein Internet und keine fremden Bibliotheken.
Die Beschreibung steht in `usbstick/openapi.py`; ein Test ruft jeden Endpunkt auf und prüft
Statuscodes und Antworten gegen sie.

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
  leds.py       Status-LEDs (eigener Dienst): gelb = WLAN, blau = Simulator läuft (blinkt mit Dateien)
  server.py     HTTP-Server und API (http.server)
  openapi.py    OpenAPI-3.1-Beschreibung der API
  web/index.html  Oberfläche
  web/docs.html   Testseite für die API (/api/docs)
deploy/         install.sh, enable-dwc2.sh, enable-leds.sh (grün in config.txt),
                harden.sh (weniger Schreibzugriffe auf die SD-Karte),
                systemd-Units (Simulator, LEDs), Beispielkonfiguration
gehaeuse/       FreeCAD-Makro, Modell und STL des Aufsteckgehäuses
tests/          unittest
```
