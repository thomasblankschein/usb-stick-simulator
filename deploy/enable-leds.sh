#!/bin/sh
# Trägt in config.txt die Status-LED ein, die der Kernel selbst schaltet (dtoverlay=gpio-led):
#   Grün = Zugriff auf die SD-Karte   trigger=mmc0
# Gelb (WLAN) und Blau (Simulator läuft) schaltet der Dienst usb-stick-leds per pinctrl.
# Aufruf: enable-leds.sh <pfad/zu/config.txt> [GPIO grün]   (Standard 27)
#         (von install.sh benutzt, einzeln testbar)
#
# Eine schon vorhandene LED wird am Label erkannt (usbstick-sd) – so bleibt eine von Hand
# geänderte GPIO-Nummer erhalten –, aber nur in einem Abschnitt, der für alle Boards gilt
# ([all] oder vor dem ersten Filter), wie bei enable-dwc2.sh.
#
# Eine kurzzeitige Version trug außerdem Gelb als Kernel-LED ein (label=usbstick-running,
# trigger=default-on). Diese Zeile wird entfernt: Sonst gehört GPIO17 dem Kernel, und der
# Dienst könnte die gelbe WLAN-LED nicht schalten.
set -eu

CONFIG_TXT=${1:?Pfad zu config.txt fehlt}
GREEN=${2:-27}
LABEL=usbstick-sd

if grep -q 'label=usbstick-running' "$CONFIG_TXT"; then
    cp "$CONFIG_TXT" "$CONFIG_TXT.bak-usbstick-leds"
    tmp="$CONFIG_TXT.tmp-usbstick"
    grep -v -e 'label=usbstick-running' -e '^# USB-Stick-Simulator: Status-LEDs gelb = Pi läuft' "$CONFIG_TXT" > "$tmp" || true
    cat "$tmp" > "$CONFIG_TXT"
    rm -f "$tmp"
    echo "    alte Kernel-LED usbstick-running (gelb) aus $CONFIG_TXT entfernt – Neustart nötig"
fi

already=$(awk -v label="label=$LABEL," '
    /^[[:space:]]*\[/ { section = $0; gsub(/[[:space:]]/, "", section); next }
    {
        current = $0; gsub(/[[:space:]]/, "", current)
        if (current ~ /^dtoverlay=gpio-led,/ && index(current ",", label) && (section == "" || section == "[all]")) found = 1
    }
    END { print found ? "ja" : "nein" }
' "$CONFIG_TXT")

if [ "$already" = "ja" ]; then
    echo "    $CONFIG_TXT enthält bereits die LED $LABEL"
    exit 0
fi

[ -f "$CONFIG_TXT.bak-usbstick-leds" ] || cp "$CONFIG_TXT" "$CONFIG_TXT.bak-usbstick-leds"
printf '\n[all]\n# USB-Stick-Simulator: Status-LED grün = Zugriff auf die SD-Karte\ndtoverlay=gpio-led,gpio=%s,label=%s,trigger=mmc0\n' \
    "$GREEN" "$LABEL" >> "$CONFIG_TXT"
echo "    Status-LED grün in $CONFIG_TXT ergänzt (Sicherung: $CONFIG_TXT.bak-usbstick-leds) – Neustart nötig"
