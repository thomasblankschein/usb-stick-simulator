#!/bin/sh
# Macht das System robuster gegen hartes Ausschalten (der Pi hängt am USB-Port des Druckers –
# Drucker aus = Strom weg), indem es viel weniger auf die SD-Karte schreibt:
#   - automatische apt-Läufe (Paketlisten, Upgrades) und man-db-Aktualisierung aus
#   - Systemlog nur im RAM (journald Storage=volatile), rsyslog aus, falls installiert
#   - Auslagerung auf die SD-Karte aus (zram, also Swap im RAM, bleibt)
#   - noatime für / und /boot (Lesen schreibt keine Zugriffszeiten mehr)
#   - fsck.repair=yes in cmdline.txt (Dateisystem wird beim Start automatisch repariert)
#
# Aufruf: harden.sh <pfad/zu/cmdline.txt> [pfad/zu/fstab]   (von install.sh benutzt)
# Für Tests: USBSTICK_HARDEN_SERVICES=0 lässt systemctl, swapoff und remount weg,
#            JOURNALD_DIR legt fest, wohin die journald-Einstellung geschrieben wird.
# Mehrfach ausführbar; ändert nur, was fehlt.
set -eu

CMDLINE=${1:?Pfad zu cmdline.txt fehlt}
FSTAB=${2:-/etc/fstab}
JOURNALD_DIR=${JOURNALD_DIR:-/etc/systemd/journald.conf.d}
SERVICES=${USBSTICK_HARDEN_SERVICES:-1}
REBOOT=""

# --- fsck.repair=yes in cmdline.txt (eine einzige Zeile) ---------------------------------------
if grep -q 'fsck\.repair=' "$CMDLINE"; then
    current=$(tr ' ' '\n' < "$CMDLINE" | grep '^fsck\.repair=' | head -n 1)
    if [ "$current" = "fsck.repair=yes" ]; then
        echo "    $CMDLINE enthält bereits fsck.repair=yes"
    else
        echo "    $CMDLINE enthält $current – von Hand gesetzt, bleibt so"
    fi
else
    cp "$CMDLINE" "$CMDLINE.bak-usbstick-harden"
    # an das Ende der (ersten) Zeile anhängen, keine zweite Zeile erzeugen
    line=$(head -n 1 "$CMDLINE" | sed 's/[[:space:]]*$//')
    printf '%s fsck.repair=yes\n' "$line" > "$CMDLINE.tmp-usbstick"
    cat "$CMDLINE.tmp-usbstick" > "$CMDLINE"
    rm -f "$CMDLINE.tmp-usbstick"
    echo "    fsck.repair=yes in $CMDLINE ergänzt (Sicherung: $CMDLINE.bak-usbstick-harden)"
    REBOOT=1
fi

# --- noatime für / und /boot bzw. /boot/firmware in fstab --------------------------------------
if [ -f "$FSTAB" ]; then
    changed=$(awk '
        /^[[:space:]]*#/ || NF < 4 { next }
        ($2 == "/" || $2 == "/boot" || $2 == "/boot/firmware") && ("," $4 ",") !~ /,noatime,/ { print $2 }
    ' "$FSTAB")
    if [ -n "$changed" ]; then
        cp "$FSTAB" "$FSTAB.bak-usbstick-harden"
        awk '
            BEGIN { OFS = "\t" }
            /^[[:space:]]*#/ || NF < 4 { print; next }
            ($2 == "/" || $2 == "/boot" || $2 == "/boot/firmware") && ("," $4 ",") !~ /,noatime,/ {
                opts = $4
                gsub(/(^|,)(relatime|strictatime|atime)(,|$)/, ",", opts)
                gsub(/^,+|,+$/, "", opts); gsub(/,,+/, ",", opts)
                $4 = (opts == "" ? "noatime" : opts ",noatime")
            }
            { print }
        ' "$FSTAB" > "$FSTAB.tmp-usbstick"
        cat "$FSTAB.tmp-usbstick" > "$FSTAB"
        rm -f "$FSTAB.tmp-usbstick"
        for mp in $changed; do
            echo "    noatime für $mp in $FSTAB ergänzt (Sicherung: $FSTAB.bak-usbstick-harden)"
            if [ "$SERVICES" = 1 ]; then
                mount -o remount,noatime "$mp" 2>/dev/null || REBOOT=1
            fi
        done
    else
        echo "    $FSTAB: / und /boot schon mit noatime"
    fi
fi

# --- Systemlog nur im RAM -----------------------------------------------------------------------
JCONF="$JOURNALD_DIR/usb-stick-simulator.conf"
WANT='[Journal]
# USB-Stick-Simulator: Log nur im RAM – schont die SD-Karte, geht beim Neustart verloren
Storage=volatile
RuntimeMaxUse=16M'
if [ -f "$JCONF" ] && [ "$(cat "$JCONF")" = "$WANT" ]; then
    echo "    Systemlog schon nur im RAM ($JCONF)"
else
    mkdir -p "$JOURNALD_DIR"
    printf '%s\n' "$WANT" > "$JCONF"
    echo "    Systemlog nur im RAM ($JCONF)"
    if [ "$SERVICES" = 1 ]; then
        systemctl restart systemd-journald || true
        if [ -d /var/log/journal ]; then
            echo "    alte Logs liegen noch in /var/log/journal (belegen nur Platz):" \
                 "sudo rm -rf /var/log/journal"
        fi
    fi
fi

[ "$SERVICES" = 1 ] || { [ -n "$REBOOT" ] && echo "    Neustart nötig"; exit 0; }

# --- rsyslog (schreibt /var/log/syslog usw.) ------------------------------------------------------
if systemctl list-unit-files rsyslog.service >/dev/null 2>&1 \
        && systemctl is-enabled rsyslog.service >/dev/null 2>&1; then
    systemctl disable --now rsyslog.service >/dev/null 2>&1 || true
    echo "    rsyslog ausgeschaltet (Log steht im Journal: journalctl)"
fi

# --- automatische apt-Läufe und man-db ------------------------------------------------------------
for unit in apt-daily.timer apt-daily-upgrade.timer man-db.timer; do
    if [ "$(systemctl is-enabled "$unit" 2>/dev/null || true)" = masked ]; then
        continue
    fi
    if systemctl cat "$unit" >/dev/null 2>&1; then
        systemctl stop "$unit" >/dev/null 2>&1 || true
        systemctl mask "$unit" >/dev/null 2>&1 || true
        echo "    $unit ausgeschaltet"
    fi
done
if systemctl is-enabled unattended-upgrades.service >/dev/null 2>&1; then
    systemctl disable --now unattended-upgrades.service >/dev/null 2>&1 || true
    echo "    unattended-upgrades ausgeschaltet"
fi

# --- Auslagerung auf die SD-Karte -------------------------------------------------------------------
if command -v dphys-swapfile >/dev/null 2>&1; then
    dphys-swapfile swapoff >/dev/null 2>&1 || true
    dphys-swapfile uninstall >/dev/null 2>&1 || true
    systemctl disable --now dphys-swapfile.service >/dev/null 2>&1 || true
    echo "    Auslagerungsdatei (dphys-swapfile) ausgeschaltet"
fi
# übrige Swap-Dateien/-Partitionen auf der Karte (zram liegt im RAM und bleibt)
swapon --show=NAME,TYPE --noheadings 2>/dev/null | while read -r name type; do
    case "$name" in
        /dev/zram*) ;;
        *) if swapoff "$name" 2>/dev/null; then
               echo "    Swap $name ($type) abgeschaltet – bis zum Neustart; dauerhaft in seiner" \
                    "Konfiguration ausschalten"
           fi ;;
    esac
done || true

if [ -n "$REBOOT" ]; then
    echo "    Neustart nötig, damit alles wirkt"
fi
