# -*- coding: utf-8 -*-
"""Aufsteckgehäuse für den USB-Stick-Simulator (Pi Zero 2 W am Anycubic Photon M3).

FreeCAD-Makro: Parameter in P anpassen, dann in FreeCAD ausführen
(Makro → Makros … → Ausführen, oder in der Python-Konsole: exec(open(PFAD).read())).
Es legt das Dokument „Gehaeuse_USB_Stick“ neu an, speichert es neben diesem Skript und
exportiert die druckbaren Teile als STL nach ./stl/.

Koordinaten (mm):
  X  waagerecht entlang der Druckerwand, + = nach hinten (Richtung Z-Achse des Druckers)
  Y  von der Druckerwand weg (Y = 0 ist die Wandfläche)
  Z  senkrecht, Z = 0 ist die Oberkante des schwarzen Sockels (Gehäuse schließt dort bündig ab)
  X = 0 / Z = socket_z ist die Mitte der USB-A-Buchse des Druckers.
  Achtung: Diese Achsen bilden ein Linkssystem. build() spiegelt deshalb alle Teile am Ende
  an der YZ-Ebene (siehe mirrored()); im FreeCAD-Dokument und in den STL zeigt X+ nach VORNE.
  Von außen auf die rechte Druckerseite gesehen liegt die Hinterkante rechts (wie im Foto).

Aufbau:
  Unterteil  Rückwand (liegt an der Druckerwand) + Seitenwände, Käfig für den USB-Winkeladapter,
             Abstandshalter für den Pi, Dome für die Deckelschrauben,
             Bohrung für die RP-SMA-Antennenbuchse oben, Schlitz für die SD-Karte unten
  Klemme     Bügel, der den Adapter von hinten gegen die Rückwand drückt (2× M2)
  Deckel     Außenseite mit Lüftungsschlitzen und drei 3-mm-Status-LEDs (4× M2)

Verbindung zum Drucker: 90°-Adapter USB-A-Stecker → USB-A-Buchse. Der Stecker steckt in der
Druckerbuchse, der Körper liegt in Steckrichtung (von der Wand weg), der Buchsenturm zeigt nach
unten. Von unten steckt ein kurzes Kabel mit geraden Steckern (USB-A → Micro-USB) im Turm; es
läuft hinter dem Pi zu dessen Datenbuchse. Der Pi liegt vor dem Adapter.

Halt: Der Stecker des Adapters ragt durch eine Öffnung in der dünnen Lippe der Rückwand, die
Stirnseite des Körpers liegt dahinter (Abziehen); ein Käfig führt den Körper seitlich und oben,
die Klemme drückt auf seine Rückseite (Aufstecken).

Alle Maße mit „GESCHÄTZT“ stammen aus einem Foto bzw. aus Standardwerten und müssen vor
dem Druck am echten Teil nachgemessen werden.
"""

import os

import FreeCAD as App
import Part

P = dict(
    # --- Wandstärken und Spiel ---
    wall=2.0,            # Wandstärke Unterteil
    lid=3.0,             # Deckelstärke (M3-Senkkopf muss ganz versenkt sein)
    lip=1.0,             # Lippe vor dem Stecker (kostet Einstecktiefe! siehe README)
    clr=0.2,             # Spiel für Passungen

    # --- Außenmaße relativ zur Buchsenmitte (X) bzw. Sockel-Oberkante (Z) ---
    x_min=-18.0,         # vordere Außenkante   (Abstand zum Schalter beachten, GESCHÄTZT)
    x_max=46.0,          # hintere Außenkante   (Hinterkante Drucker ca. +55, GESCHÄTZT)
    z_min=-80.0,         # Unterkante
    depth=32.0,          # Gesamttiefe inkl. Deckel
    edge_r=1.5,          # Kantenrundung außen (0 = keine)

    # --- Buchse am Drucker ---
    socket_z=-17.0,      # Buchsenmitte unter der Sockel-Oberkante (GESCHÄTZT aus Foto)

    # --- USB-Winkeladapter A-Stecker → A-Buchse, 90°, Buchse nach unten ---
    # Maße aus Fotos mit Lineal (ref/USB-Winkeladapter_*.JPEG), Normmaße als Maßstab – GESCHÄTZT
    shell_w=12.0,        # Stecker: Metallhülse Breite (Norm)
    shell_h=4.5,         # Stecker: Metallhülse Höhe (Norm)
    shell_len=12.0,      # Stecker: Länge, steckt in der Druckerbuchse
    adapter_l=16.2,      # Körper: Länge in Steckrichtung (Y), ohne Stecker
    adapter_w=16.8,      # Körper: Breite (X)
    adapter_h=6.0,       # Körper: Höhe (Z), mittig zum Stecker
    tower_l=10.0,        # Buchsenturm: Länge in Steckrichtung (Y)
    tower_w=16.0,        # Buchsenturm: Breite (X)
    tower_h=9.0,         # Buchsenturm: ragt so weit unter den Körper
    tower_offset=0.5,    # Buchsenturm: Abstand vom hinteren Körperende
    socket_open_w=12.5,  # Öffnung der A-Buchse (Norm)
    socket_open_h=5.12,
    socket_open_depth=12.0,

    # --- Kabel A → Micro-USB mit geraden Steckern (Standardwerte, GESCHÄTZT) ---
    cable_a_w=16.0,      # Umspritzung A-Stecker Breite (X)
    cable_a_t=8.0,       # Umspritzung A-Stecker Dicke (Y)
    cable_a_len=25.0,    # Umspritzung A-Stecker Länge (ragt unter den Turm)
    micro_w=10.5,        # Umspritzung Micro-USB-Stecker Breite (entlang der Platinenkante)
    micro_t=7.0,         # Umspritzung Micro-USB-Stecker Dicke
    micro_len=20.0,      # Umspritzung Micro-USB-Stecker Länge (ragt über die Platinenkante)

    # --- Raspberry Pi Zero 2 W (65 × 30 mm, Löcher 58 × 23 mm, M2.5) ---
    pi_x0=-15.0,         # vordere Platinenkante (Anschlussseite zeigt nach hinten, +X)
    pi_z_top=-7.5,       # obere Platinenkante (SD-Karte unten)
    pi_w=30.0,
    pi_l=65.0,
    pi_t=1.6,            # Platinendicke laut STEP-Modell
    # vereinfachtes STEP-Modell des Pi (neben diesem Skript); fehlt es, wird ein Quader gezeichnet
    pi_step="Raspberry Pi Zero 2 W (vereinfacht).step",
    pi_y=21.5,           # Platinenunterseite über der Druckerwand (vor Adapter und Klemme,
                         # über den Panheads der Klemmenschrauben)
    hole_inset=3.5,
    standoff_d=6.5,      # Abstandshalter mit M2,5-Einschmelzgewinde
    standoff_foot_d=8.0, # Fußkegel (größer stößt an den Adapterkörper)
    standoff_foot_h=4.0,

    # --- Einschmelzgewinde (PCTG) und Schrauben ---
    # Bohrungsdurchmesser an den Hersteller der Einsätze anpassen!
    insert_m25_d=3.6,    # Bohrung für M2,5-Einsatz
    insert_m25_len=5.0,
    insert_m3_d=4.0,     # Bohrung für M3-Einsatz
    insert_m3_len=6.0,
    m25_clear=2.7,       # Durchgang M2,5 / Freiraum unter dem Einsatz
    m25_head_d=4.5,      # Panhead M2,5
    m25_head_h=1.8,
    m25_screw_len=10.0,  # Gewindelänge der M2,5-Schrauben
    m3_clear=3.4,        # Durchgang M3
    m3_csk_d=6.3,        # Senkung M3 (Kopf Ø 6, 90°)
    m3_screw_len=12.0,   # längste vorgesehene Deckelschraube (8/10/12 mm passen)

    # --- Klemme für den Adapter: Säulen neben dem Buchsenturm ---
    post_d=6.5,
    post_z_offset=-7.0,  # Säulenmitte relativ zur Buchsenmitte (unter dem Adapterkörper)
    clamp_t=2.0,

    # --- Deckel: hinten 2 Schrauben M3, vorne 2 Haken ---
    boss_d=7.5,
    hook_z=(-25.0, -60.0),
    hook_w=8.0,          # Breite der Haken (Z)
    hook_t=1.6,          # Dicke der Hakenzunge
    hook_len=5.0,        # Länge der Zunge unter dem Deckel
    hook_nose=1.0,       # Überstand der Hakennase
    hook_nose_h=1.5,

    # --- RP-SMA-Einbaubuchse in der hinteren Seitenwand, unten ---
    # (von vorne/außen gesehen rechts unten; 1/4"-36 UNS, Normmaße, GESCHÄTZT)
    sma_y=15.0,          # Lage in der Tiefe
    sma_z=-64.0,         # Höhe (oberhalb des unteren Deckeldoms)
    sma_hole=6.5,
    sma_flat=5.9,        # Maß Abflachung bis gegenüberliegender Rand (0 = rund)
    sma_thread_len=10.0, # Gewinde ab Innenseite der Wand
    sma_hex=8.0,         # Schlüsselweite Bund und Mutter
    sma_hex_t=2.0,

    # --- Antenne mit Knickgelenk (Fotos ref/Antenne_*.JPEG, Maße entlang der Achse ab Anschluss) ---
    ant_conn_d=13.2,     # Rändelmutter + Anschlussstück
    ant_conn_len=26.8,
    ant_pivot=31.0,      # Gelenkachse
    ant_knuckle_d=11.7,
    ant_knuckle_end=41.1,
    ant_barrel_d=13.2,   # Schaft unter dem Paddel
    ant_blade_start=66.0,
    ant_len=165.0,       # Gesamtlänge gestreckt
    ant_blade_w=17.7,
    ant_blade_t=9.0,     # Paddeldicke (nicht fotografiert, GESCHÄTZT)
    ant_engage=6.0,      # so weit schraubt die Antenne auf das Gewinde
    ant_angle=90.0,      # Knickwinkel: 0 = gestreckt nach hinten, 90 = Paddel senkrecht nach oben

    # --- Pigtail U.FL → RP-SMA ---
    pigtail_len=150.0,
    pigtail_d=1.13,
    ufl_below_usb=7.0,   # U.FL-Buchse (Umbau) unterhalb der Micro-USB-Datenbuchse, an der Platinenkante

    # --- Status-LEDs 3 mm im Deckel (von oben: rot, gelb, grün) ---
    # neben dem Pi auf der Anschlussseite, unterhalb des Micro-USB-Steckers
    led_x=22.0,
    led_z=(-46.0, -53.0, -60.0),
    led_hole=3.1,        # LED-Körper 3 mm
    led_flange=3.9,      # Kragen der LED, liegt innen am Deckel an
    holder_d=6.0,        # Haltehülse innen
    holder_len=3.5,

    # --- Durchbrüche ---
    sd_slot_w=16.0,
    vent_n=5,
    vent_w=2.0,
    vent_l=20.0,
)

DOC_NAME = "Gehaeuse_USB_Stick"
HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()


def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, App.Vector(x0, y0, z0))


def cyl_y(x, z, d, y0, y1):
    return Part.makeCylinder(d / 2, y1 - y0, App.Vector(x, y0, z), App.Vector(0, 1, 0))


def cyl_z(x, y, d, z0, z1):
    return Part.makeCylinder(d / 2, z1 - z0, App.Vector(x, y, z0), App.Vector(0, 0, 1))


def cyl_x(y, z, d, x0, x1):
    return Part.makeCylinder(d / 2, x1 - x0, App.Vector(x0, y, z), App.Vector(1, 0, 0))


def hex_x(y, z, af, x0, x1):
    """Sechskant (Schlüsselweite af) entlang X."""
    import math
    r = af / math.sqrt(3)
    pts = [App.Vector(x0, y + r * math.cos(math.radians(a)), z + r * math.sin(math.radians(a)))
           for a in range(0, 360, 60)]
    face = Part.Face(Part.makePolygon(pts + [pts[0]]))
    return face.extrude(App.Vector(x1 - x0, 0, 0))


def fuse(shapes):
    result = shapes[0]
    for s in shapes[1:]:
        result = result.fuse(s)
    return result.removeSplitter()


def pi_holes(p):
    xs = (p["pi_x0"] + p["hole_inset"], p["pi_x0"] + p["pi_w"] - p["hole_inset"])
    zs = (p["pi_z_top"] - p["hole_inset"], p["pi_z_top"] - p["pi_l"] + p["hole_inset"])
    return [(x, z) for x in xs for z in zs]


def boss_positions(p):
    """Dome für die Deckelschrauben – nur hinten: vorne liegt der Pi direkt an der Wand."""
    off = p["wall"] + p["boss_d"] / 2
    return [(p["x_max"] - off, -off), (p["x_max"] - off, p["z_min"] + off)]


def insert_hole(x, z, top_y, insert_d, insert_len, clear_d, depth):
    """Bohrung für ein Einschmelzgewinde von oben (+Y) plus Freiraum für das Schraubenende."""
    hole = cyl_y(x, z, insert_d, top_y - insert_len - 0.5, top_y + 1)
    return hole.fuse(cyl_y(x, z, clear_d, top_y - depth, top_y))


def adapter_body(p):
    """Körper des Winkeladapters: (x0, x1, y0, y1, z0, z1). Stirnseite liegt an der Lippe."""
    sz = p["socket_z"]
    return (-p["adapter_w"] / 2, p["adapter_w"] / 2, p["lip"], p["lip"] + p["adapter_l"],
            sz - p["adapter_h"] / 2, sz + p["adapter_h"] / 2)


def adapter_tower(p):
    """Buchsenturm unter dem Körper: (x0, x1, y0, y1, z0, z1); Öffnung unten (z0)."""
    bx0, bx1, by0, by1, bz0, bz1 = adapter_body(p)
    y1 = by1 - p["tower_offset"]
    return (-p["tower_w"] / 2, p["tower_w"] / 2, y1 - p["tower_l"], y1, bz0 - p["tower_h"], bz0)


def post_positions(p):
    """Säulen der Klemme: neben dem Buchsenturm, unter dem Adapterkörper (über ihm stehen die
    oberen Abstandshalter des Pi)."""
    off = p["tower_w"] / 2 + p["clr"] + p["post_d"] / 2 + 0.3
    z = p["socket_z"] + p["post_z_offset"]
    return [(-off, z), (off, z)]


def micro_port(p):
    """Mitte der Micro-USB-Datenbuchse des Pi: (x Platinenkante, y, z)."""
    port_z = p["pi_z_top"] - p["pi_l"] + 41.4   # 41,4 mm vom SD-Ende
    return p["pi_x0"] + p["pi_w"], p["pi_y"] + p["pi_t"] + 1.35, port_z


def make_unterteil(p):
    w, c = p["wall"], p["clr"]
    y_top = p["depth"] - p["lid"]
    outer = box(p["x_min"], p["x_max"], 0, y_top, p["z_min"], 0)
    if p["edge_r"] > 0:
        # die vier Ecken der Umrisskontur (Kanten in Y-Richtung) runden
        edges = [e for e in outer.Edges if abs(e.BoundBox.YMin - e.BoundBox.YMax) > 1e-6]
        outer = outer.makeFillet(p["edge_r"], edges)
    inner = box(p["x_min"] + w, p["x_max"] - w, w, y_top + 1, p["z_min"] + w, -w)
    shell = outer.cut(inner)

    bx0, bx1, by0, by1, bz0, bz1 = adapter_body(p)
    adds = []

    # Käfig um den Adapterkörper (links, rechts, oben; unten frei für Buchsenturm und Kabel)
    cw = 1.6
    adds.append(box(bx0 - c - cw, bx0 - c, w, by1, bz0 - c, bz1 + c + cw))
    adds.append(box(bx1 + c, bx1 + c + cw, w, by1, bz0 - c, bz1 + c + cw))
    adds.append(box(bx0 - c - cw, bx1 + c + cw, w, by1, bz1 + c, bz1 + c + cw))
    # Säulen für die Klemme, bis zur Rückseite des Körpers
    for x, z in post_positions(p):
        adds.append(cyl_y(x, z, p["post_d"], w, by1))
    # Abstandshalter für den Pi, mit Fußkegel gegen Abbrechen
    for x, z in pi_holes(p):
        adds.append(cyl_y(x, z, p["standoff_d"], w, p["pi_y"]))
        adds.append(Part.makeCone(p["standoff_foot_d"] / 2, p["standoff_d"] / 2, p["standoff_foot_h"],
                                  App.Vector(x, w, z), App.Vector(0, 1, 0)))
    # Dome für die Deckelschrauben
    for x, z in boss_positions(p):
        adds.append(cyl_y(x, z, p["boss_d"], w, y_top))

    part = fuse([shell] + adds)

    cuts = []
    # Tasche für die Stirnseite des Adapterkörpers in der Rückwand (bis auf die Lippe)
    cuts.append(box(bx0 - c, bx1 + c, p["lip"], w + 0.01, bz0 - c, bz1 + c))
    # Öffnung für den Stecker durch die Lippe
    sz = p["socket_z"]
    cuts.append(box(-p["shell_w"] / 2 - c, p["shell_w"] / 2 + c, -1, p["lip"] + 0.01,
                    sz - p["shell_h"] / 2 - c, sz + p["shell_h"] / 2 + c))
    # Einschmelzgewinde: Klemme und Pi M2,5 (Schraube 10 mm), Deckel M3 (8–12 mm)
    for x, z in post_positions(p):
        cuts.append(insert_hole(x, z, by1, p["insert_m25_d"], p["insert_m25_len"], p["m25_clear"],
                                p["m25_screw_len"] - p["clamp_t"] + 1))
    for x, z in pi_holes(p):
        cuts.append(insert_hole(x, z, p["pi_y"], p["insert_m25_d"], p["insert_m25_len"], p["m25_clear"],
                                p["m25_screw_len"] - p["pi_t"] + 1))
    for x, z in boss_positions(p):
        cuts.append(insert_hole(x, z, y_top, p["insert_m3_d"], p["insert_m3_len"], p["m3_clear"] - 0.2,
                                p["m3_screw_len"] - p["lid"] + 1))
    # Fenster für die Haken des Deckels in der vorderen Wand
    for z in p["hook_z"]:
        hw = p["hook_w"] / 2 + c
        ny0 = y_top - p["hook_len"]
        cuts.append(box(p["x_min"] - 1, p["x_min"] + w + 1, ny0 - c, ny0 + p["hook_nose_h"] + 0.3, z - hw, z + hw))
    # RP-SMA-Buchse in der hinteren Seitenwand, unten (D-Loch, Abflachung oben)
    hole = cyl_x(p["sma_y"], p["sma_z"], p["sma_hole"], p["x_max"] - w - 1, p["x_max"] + 1)
    if p["sma_flat"] > 0:
        r = p["sma_hole"] / 2
        flat_z = p["sma_z"] - r + p["sma_flat"]
        hole = hole.common(box(p["x_max"] - w - 2, p["x_max"] + 2, p["sma_y"] - r - 1, p["sma_y"] + r + 1,
                               p["sma_z"] - r - 1, flat_z))
    cuts.append(hole)
    # Schlitz für die SD-Karte in der Unterseite
    xc = p["pi_x0"] + p["pi_w"] / 2
    cuts.append(box(xc - p["sd_slot_w"] / 2, xc + p["sd_slot_w"] / 2, p["pi_y"] - 3, p["pi_y"] + p["pi_t"] + 4,
                    p["z_min"] - 1, p["z_min"] + w + 1))

    for cut in cuts:
        part = part.cut(cut)
    return part.removeSplitter()


def make_klemme(p):
    """Bügel auf der Rückseite des Adapterkörpers, auf die beiden Säulen geschraubt."""
    bx0, bx1, by0, y0, bz0, bz1 = adapter_body(p)
    posts = post_positions(p)
    zc = posts[0][1]
    half = abs(posts[0][0]) + p["post_d"] / 2
    # von den Säulen bis über die Rückseite des Körpers, oben Luft zu den Pi-Abstandshaltern
    top = bz1 - 1.0
    plate = box(-half, half, y0, y0 + p["clamp_t"], zc - p["post_d"] / 2, top)
    for x, z in posts:
        plate = plate.cut(cyl_y(x, z, p["m25_clear"] + 0.2, y0 - 1, y0 + p["clamp_t"] + 1))
    return plate.removeSplitter()


def make_deckel(p):
    w, c = p["wall"], p["clr"]
    y0 = p["depth"] - p["lid"]
    plate = box(p["x_min"], p["x_max"], y0, p["depth"], p["z_min"], 0)
    if p["edge_r"] > 0:
        edges = [e for e in plate.Edges if abs(e.BoundBox.YMin - e.BoundBox.YMax) > 1e-6]
        plate = plate.makeFillet(p["edge_r"], edges)
    # Zentrierrand, der in das Unterteil greift
    rim_out = box(p["x_min"] + w + c, p["x_max"] - w - c, y0 - 2.5, y0, p["z_min"] + w + c, -w - c)
    rim_in = box(p["x_min"] + w + c + 1.2, p["x_max"] - w - c - 1.2, y0 - 3, y0 + 0.01,
                 p["z_min"] + w + c + 1.2, -w - c - 1.2)
    rim = rim_out.cut(rim_in)
    for x, z in boss_positions(p):
        rim = rim.cut(cyl_y(x, z, p["boss_d"] + 2 * c + 0.4, y0 - 3, y0 + 0.01))
    part = plate.fuse(rim)
    # Haltehülsen für die LEDs (LED von innen einstecken, Kragen liegt am Deckel an)
    for z in p["led_z"]:
        part = part.fuse(cyl_y(p["led_x"], z, p["holder_d"], y0 - p["holder_len"], y0 + 0.01))
    for z in p["led_z"]:
        part = part.cut(cyl_y(p["led_x"], z, p["led_hole"], y0 - p["holder_len"] - 1, p["depth"] + 1))
        part = part.cut(cyl_y(p["led_x"], z, p["led_flange"] + 2 * c, y0 - p["holder_len"] - 1, y0))
    # Haken vorne: Zunge innen an der vorderen Wand, Nase greift in ein Fenster der Wand
    xi = p["x_min"] + w + c
    for z in p["hook_z"]:
        hw = p["hook_w"] / 2
        ny0 = y0 - p["hook_len"]
        part = part.fuse(box(xi, xi + p["hook_t"], ny0, y0 + 0.01, z - hw, z + hw))
        part = part.fuse(box(xi - p["hook_nose"], xi + 0.01, ny0, ny0 + p["hook_nose_h"], z - hw, z + hw))
    # Schrauben hinten: M3-Senkkopf (90°), Kopf bündig in der Außenseite
    csk_h = (p["m3_csk_d"] - p["m3_clear"]) / 2
    for x, z in boss_positions(p):
        part = part.cut(cyl_y(x, z, p["m3_clear"], y0 - 4, p["depth"] + 1))
        cone = Part.makeCone(p["m3_clear"] / 2, p["m3_csk_d"] / 2, csk_h,
                             App.Vector(x, p["depth"] - csk_h, z), App.Vector(0, 1, 0))
        part = part.cut(cone.fuse(cyl_y(x, z, p["m3_csk_d"], p["depth"] - 0.01, p["depth"] + 1)))
    # Lüftungsschlitze über dem Prozessor
    xc = p["pi_x0"] + p["pi_w"] / 2
    zc = p["pi_z_top"] - p["pi_l"] / 2
    n = p["vent_n"]
    for i in range(n):
        z = zc + (i - (n - 1) / 2) * (p["vent_w"] * 2)
        part = part.cut(box(xc - p["vent_l"] / 2, xc + p["vent_l"] / 2, y0 - 4, p["depth"] + 1,
                            z - p["vent_w"] / 2, z + p["vent_w"] / 2))
    return part.removeSplitter()


def pi_model(p):
    """Pi Zero 2 W als Platzhalter: vereinfachtes STEP-Modell, sonst ein Quader mit Löchern.

    Das STEP-Modell liegt in seinen eigenen Koordinaten: Platine in der XZ-Ebene, X = lange
    Seite (SD-Karte bei X = −32,5), Z = kurze Seite (Buchsen bei Z = +15), Y = Dicke
    (Unterseite Y = −0,8, Bauteile oben bei +Y). Hier liegt der Pi hochkant: SD-Karte unten,
    Buchsen nach hinten (+X), Bauteile nach außen (+Y), Unterseite auf den Abstandshaltern.
    Diese Zuordnung (X_param = Z_step, Y_param = Y_step, Z_param = X_step) ist eine Spiegelung –
    passend zu den gespiegelten Parameter-Koordinaten (siehe mirrored()). Umgesetzt als echte
    Drehung plus Spiegelung, weil Part keine Matrix mit negativer Determinante transformiert.
    """
    path = os.path.join(HERE, p["pi_step"]) if p.get("pi_step") else ""
    xc = p["pi_x0"] + p["pi_w"] / 2
    zc = p["pi_z_top"] - p["pi_l"] / 2
    if path and os.path.isfile(path):
        shape = Part.read(path)
        # Drehung: x' = −Z, y' = Y, z' = X; danach Spiegelung x' → −x' ergibt x = Z, y = Y, z = X
        # transformShape statt transformGeometry: Letzteres macht alle Flächen zu B-Splines
        shape.transformShape(App.Matrix(0, 0, -1, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 1))
        shape = shape.mirror(App.Vector(0, 0, 0), App.Vector(1, 0, 0))
        shape.translate(App.Vector(xc, p["pi_y"] + 0.8, zc))
        return shape
    pcb = box(p["pi_x0"], p["pi_x0"] + p["pi_w"], p["pi_y"], p["pi_y"] + p["pi_t"],
              p["pi_z_top"] - p["pi_l"], p["pi_z_top"])
    for x, z in pi_holes(p):
        pcb = pcb.cut(cyl_y(x, z, 2.75, p["pi_y"] - 1, p["pi_y"] + 3))
    return pcb


def sma_bulkhead(p):
    """RP-SMA-Einbaubuchse mit Pigtail-Ende; liefert (Form, Punkt wo das Kabel austritt)."""
    y, z = p["sma_y"], p["sma_z"]
    wall_in = p["x_max"] - p["wall"]
    hx, ht = p["sma_hex"], p["sma_hex_t"]
    parts = [
        hex_x(y, z, hx, wall_in - ht, wall_in),                        # Bund innen
        cyl_x(y, z, 6.35, wall_in, wall_in + p["sma_thread_len"]),     # Gewinde durch die Wand
        hex_x(y, z, hx, p["x_max"], p["x_max"] + ht),                  # Mutter außen
        cyl_x(y, z, 5.0, wall_in - ht - 5.0, wall_in - ht),            # Lötanschluss
        cyl_x(y, z, 3.0, wall_in - ht - 20.0, wall_in - ht - 5.0),     # Schrumpfschlauch
    ]
    return fuse(parts), App.Vector(wall_in - ht - 20.0, y, z)


def antenna(p):
    """Paddelantenne mit Knickgelenk, auf die Buchse geschraubt (Achse entlang +X)."""
    y, z = p["sma_y"], p["sma_z"]
    x0 = p["x_max"] - p["wall"] + p["sma_thread_len"] - p["ant_engage"]   # Stirnseite der Rändelmutter
    pivot = x0 + p["ant_pivot"]
    lower = cyl_x(y, z, p["ant_conn_d"], x0, x0 + p["ant_conn_len"])
    lower = lower.fuse(cyl_x(y, z, p["ant_knuckle_d"], x0 + p["ant_conn_len"], pivot))
    w, t = p["ant_blade_w"], p["ant_blade_t"]
    tip_c = x0 + p["ant_len"] - w / 2
    upper = fuse([
        cyl_x(y, z, p["ant_knuckle_d"], pivot, x0 + p["ant_knuckle_end"]),
        cyl_x(y, z, p["ant_barrel_d"], x0 + p["ant_knuckle_end"], x0 + p["ant_blade_start"]),
        box(x0 + p["ant_blade_start"], tip_c, y - t / 2, y + t / 2, z - w / 2, z + w / 2),
        cyl_y(tip_c, z, w, y - t / 2, y + t / 2),                     # runde Spitze
    ])
    # Gelenkachse quer zur Wand (Y): Paddel klappt in der XZ-Ebene nach oben
    upper.rotate(App.Vector(pivot, y, z), App.Vector(0, 1, 0), -p["ant_angle"])
    return lower.fuse(upper)


def pigtail(p, end):
    """U.FL-Stecker am Pi und 15-cm-Kabel als Schlaufe hinter dem Pi bis zur Einbaubuchse.

    Die Schlaufe (Wendel, zwei Windungen) wird im Radius so angepasst, dass das Kabel genau
    pigtail_len lang ist.
    """
    import math
    x_edge, py, pz = micro_port(p)
    ufl_x, ufl_z = x_edge - 2.5, pz - p["ufl_below_usb"]
    ufl_y0 = p["pi_y"] + p["pi_t"]
    ufl = box(ufl_x - 1.5, ufl_x + 1.5, ufl_y0, ufl_y0 + 2.5, ufl_z - 1.5, ufl_z + 1.5)
    start = App.Vector(ufl_x, ufl_y0 + 1.3, ufl_z)
    cx, cz, y0, pitch, turns = 32.0, -52.0, 6.0, 2.0, 2

    def points(r):
        pts = [start, App.Vector(ufl_x + 4, start.y, ufl_z - 1), App.Vector(19, 20, ufl_z - 3),
               App.Vector(cx - 4, 12, cz + r + 1)]
        n = 24 * turns
        for i in range(n + 1):
            a = 2 * math.pi * turns * i / n
            pts.append(App.Vector(cx + r * math.sin(a), y0 + pitch * turns * i / n, cz + r * math.cos(a)))
        pts += [App.Vector(end.x - 2, end.y - 2, end.z + 4), App.Vector(end.x - 0.5, end.y, end.z), end]
        return pts

    def curve(r):
        bs = Part.BSplineCurve()
        bs.interpolate(points(r))
        return bs

    lo, hi = 2.0, 14.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if curve(mid).length() < p["pigtail_len"]:
            lo = mid
        else:
            hi = mid
    path = Part.Wire(curve((lo + hi) / 2).toShape())
    e = path.Edges[0]
    tangent = e.tangentAt(e.FirstParameter)
    circle = Part.Wire(Part.makeCircle(p["pigtail_d"] / 2, e.valueAt(e.FirstParameter), tangent))
    cable = path.makePipeShell([circle], True, True)
    return ufl, cable


def screws(p):
    """Alle Schrauben eingeschraubt (Kopf + Schaft) – zur Kontrolle von Kopffreiheit und Länge."""
    out = []
    hd, hh, ln = p["m25_head_d"], p["m25_head_h"], p["m25_screw_len"]
    top = p["pi_y"] + p["pi_t"]
    for x, z in pi_holes(p):                                  # Pi: Panhead auf der Platine
        out += [cyl_y(x, z, hd, top, top + hh), cyl_y(x, z, 2.5, top - ln, top)]
    y0 = adapter_body(p)[3] + p["clamp_t"]
    for x, z in post_positions(p):                            # Klemme
        out += [cyl_y(x, z, hd, y0, y0 + hh), cyl_y(x, z, 2.5, y0 - ln, y0)]
    csk_h = (6.0 - 3.0) / 2
    for x, z in boss_positions(p):                            # Deckel: M3 × 12 Senkkopf (längste)
        out.append(Part.makeCone(1.5, 3.0, csk_h, App.Vector(x, p["depth"] - csk_h, z), App.Vector(0, 1, 0)))
        out.append(cyl_y(x, z, 3.0, p["depth"] - p["m3_screw_len"], p["depth"] - csk_h))
    return Part.makeCompound(out)


def make_dummies(p):
    """Platzhalter zur Kontrolle (werden nicht exportiert)."""
    d = {}
    d["Drucker_Wand"] = box(-70, 60, -3, 0, -90, 0)
    d["Drucker_Schalter"] = box(-36 - 7.5, -36 + 7.5, -1, 0.5, p["socket_z"] - 6, p["socket_z"] + 6)
    d["Pi_Zero_2W"] = pi_model(p)
    sz = p["socket_z"]
    # USB-Winkeladapter: Körper + Stecker + Buchsenturm mit Öffnung nach unten
    bx0, bx1, by0, by1, bz0, bz1 = adapter_body(p)
    tx0, tx1, ty0, ty1, tz0, tz1 = adapter_tower(p)
    yc = (ty0 + ty1) / 2
    adapter = box(bx0, bx1, by0, by1, bz0, bz1)
    adapter = adapter.fuse(box(-p["shell_w"] / 2, p["shell_w"] / 2, p["lip"] - p["shell_len"], p["lip"],
                               sz - p["shell_h"] / 2, sz + p["shell_h"] / 2))
    adapter = adapter.fuse(box(tx0, tx1, ty0, ty1, tz0, tz1 + 0.01))
    opening = box(-p["socket_open_w"] / 2, p["socket_open_w"] / 2, yc - p["socket_open_h"] / 2,
                  yc + p["socket_open_h"] / 2, tz0 - 1, tz0 + p["socket_open_depth"])
    d["USB_Winkeladapter"] = adapter.cut(opening).removeSplitter()
    # Kabel: gerader A-Stecker von unten im Turm
    a_plug = box(-p["shell_w"] / 2, p["shell_w"] / 2, yc - p["shell_h"] / 2, yc + p["shell_h"] / 2,
                 tz0, tz0 + p["shell_len"])
    a_plug = a_plug.fuse(box(-p["cable_a_w"] / 2, p["cable_a_w"] / 2, yc - p["cable_a_t"] / 2,
                             yc + p["cable_a_t"] / 2, tz0 - p["cable_a_len"], tz0))
    d["Kabel_A_Stecker"] = a_plug
    # Kabel: gerader Micro-USB-Stecker in der Datenbuchse des Pi
    x_edge, py, pz = micro_port(p)
    d["Kabel_MicroUSB_Stecker"] = box(x_edge + 0.8, x_edge + 0.8 + p["micro_len"], py - p["micro_t"] / 2,
                                      py + p["micro_t"] / 2, pz - p["micro_w"] / 2, pz + p["micro_w"] / 2)
    sma, pigtail_end = sma_bulkhead(p)
    d["RP_SMA_Buchse"] = sma
    d["Antenne"] = antenna(p)
    ufl, pig = pigtail(p, pigtail_end)
    d["UFL_Stecker"] = ufl
    d["Pigtail"] = pig
    d["Schrauben"] = screws(p)
    y0 = p["depth"] - p["lid"]
    for name, z in zip(("LED_rot", "LED_gelb", "LED_gruen"), p["led_z"]):
        led = cyl_y(p["led_x"], z, 3.0, y0, y0 + 4.3)          # Körper mit Kuppel (vereinfacht)
        led = led.fuse(cyl_y(p["led_x"], z, 3.8, y0 - 1.0, y0))  # Kragen
        d[name] = led
    return d


DUMMY_COLORS = {
    "Pi_Zero_2W": (0.1, 0.5, 0.25),
    "USB_Winkeladapter": (0.15, 0.15, 0.15),
    "Kabel_A_Stecker": (0.25, 0.4, 0.8),
    "Kabel_MicroUSB_Stecker": (0.25, 0.4, 0.8),
    "Antenne": (0.1, 0.1, 0.1),
    "RP_SMA_Buchse": (0.85, 0.7, 0.2),
    "UFL_Stecker": (0.85, 0.7, 0.2),
    "Pigtail": (0.5, 0.5, 0.5),
    "LED_rot": (0.9, 0.1, 0.1),
    "LED_gelb": (0.95, 0.8, 0.1),
    "LED_gruen": (0.1, 0.8, 0.2),
}


def mirrored(shape):
    """Spiegelt an der YZ-Ebene (X → −X).

    Die Parameter rechnen mit X+ = hinten, Y+ = von der Wand weg, Z+ = oben. Das ist ein
    LINKSsystem – FreeCAD rechnet rechtshändig. Ohne Spiegelung wäre das Teil spiegelverkehrt
    (die erste Version war es: von außen lag die Hinterkante links statt rechts, die Box hätte
    über den Schalter geragt). Im fertigen Modell zeigt X+ daher nach vorne.
    """
    return shape.mirror(App.Vector(0, 0, 0), App.Vector(1, 0, 0))


def build(p=P, export=True):
    if DOC_NAME in App.listDocuments():
        App.closeDocument(DOC_NAME)
    doc = App.newDocument(DOC_NAME)

    parts = {
        "Unterteil": mirrored(make_unterteil(p)),
        "Klemme": mirrored(make_klemme(p)),
        "Deckel": mirrored(make_deckel(p)),
    }
    colors = {"Unterteil": (0.2, 0.2, 0.22), "Klemme": (0.85, 0.45, 0.1), "Deckel": (0.3, 0.3, 0.33)}
    for name, shape in parts.items():
        obj = doc.addObject("Part::Feature", name)
        obj.Shape = shape
        if App.GuiUp:
            obj.ViewObject.ShapeColor = colors[name]

    grp = doc.addObject("App::DocumentObjectGroup", "Platzhalter")
    for name, shape in make_dummies(p).items():
        obj = doc.addObject("Part::Feature", name)
        obj.Shape = mirrored(shape)
        grp.addObject(obj)
        if App.GuiUp:
            obj.ViewObject.Transparency = 70 if name.startswith("Drucker") else 40
            obj.ViewObject.ShapeColor = DUMMY_COLORS.get(name, (0.7, 0.7, 0.7))
            if name.startswith(("LED", "Antenne", "RP_SMA", "UFL", "Pigtail")):
                obj.ViewObject.Transparency = 0

    doc.recompute()
    report = {name: (shape.isValid(), round(shape.Volume, 1)) for name, shape in parts.items()}

    if export:
        import MeshPart
        stl_dir = os.path.join(HERE, "stl")
        os.makedirs(stl_dir, exist_ok=True)
        for name, shape in parts.items():
            mesh = MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.05, AngularDeflection=0.2, Relative=False)
            mesh.write(os.path.join(stl_dir, f"{name}.stl"))
        doc.saveAs(os.path.join(HERE, "gehaeuse_usb_stick.FCStd"))
    return doc, report


if __name__ == "__main__" or App.GuiUp:
    _doc, _report = build()
    print("Gehäuse gebaut:", _report)
