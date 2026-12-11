# -*- coding: utf-8 -*-
"""Aufsteckgehäuse für den USB-Stick-Simulator (Pi Zero 2 W am Anycubic Photon M3).

FreeCAD-Makro: Parameter in P anpassen, dann in FreeCAD ausführen
(Makro → Makros … → Ausführen, oder in der Python-Konsole: exec(open(PFAD).read())).
Es legt das Dokument „Gehaeuse_USB_Stick“ neu an, speichert es neben diesem Skript und
exportiert die druckbaren Teile als STL nach ./stl/.

Koordinaten (mm):
  X  waagerecht entlang der Druckerwand, + = nach hinten (Richtung Z-Achse des Druckers)
  Y  von der Druckerwand weg (Y = 0 ist die Wandfläche)
  Z  senkrecht, Z = 0 ist die Oberkante des schwarzen Sockels
  X = 0 / Z = socket_z ist die Mitte der USB-A-Buchse des Druckers.
  Achtung: Diese Achsen bilden ein Linkssystem. build() spiegelt deshalb alle Teile am Ende
  an der YZ-Ebene (siehe mirrored()); im FreeCAD-Dokument und in den STL zeigt X+ nach VORNE.
  Von außen auf die rechte Druckerseite gesehen liegt die Hinterkante rechts (wie im Foto).

Außenmaße: Nur x_min ist fest. layout() rechnet den Rest so knapp wie möglich aus:
Oberkante direkt über dem Adapter, Pi knapp darunter, Unterkante unter dem Kabelbogen,
Hinterkante hinter dem Micro-USB-Winkelstecker, Tiefe über dem Winkelstecker. Das Gehäuse muss
über der Tischplatte (table_z) enden.

Aufbau:
  Unterteil  Rückwand (liegt an der Druckerwand) + Seitenwände, Käfig für den USB-Winkeladapter,
             Abstandshalter für den Pi, Dome für die Deckelschrauben,
             Bohrung für die RP-SMA-Antennenbuchse in der Oberseite
  Klemme     Platte auf der Rückseite des Adapters; die beiden oberen Pi-Schrauben halten sie
  Deckel     Außenseite mit Lüftungsgitter (Diagonalschlitze) und vier 3-mm-Status-LEDs in
             einer Mulde (Reihe unten mittig), 2× M3, vorne 2 Haken

Form und Lüftung: Umriss mit großen Eckenradien, Fase rund um den Deckel, Schattenfuge zwischen
Unterteil und Deckel. Kamineffekt: Langlöcher im Boden (Zuluft), in der Oberseite über dem Pi
und im Deckel (Abluft).

Verbindung zum Drucker: 90°-Adapter USB-A-Stecker → USB-A-Buchse. Der Stecker steckt in der
Druckerbuchse, der Körper liegt in Steckrichtung (von der Wand weg), der Buchsenturm zeigt nach
unten. Von unten steckt ein Kabel (gerader USB-A-Stecker → Micro-USB-Winkelstecker mit Abgang
nach unten, 11 cm zwischen den Tüllen) im Turm; es läuft als weiter U-Bogen unter dem Pi zu
dessen Datenbuchse. Der Pi liegt vor dem Adapter.

Halt: Der Stecker des Adapters ragt durch eine Öffnung in der dünnen Lippe der Rückwand, die
Stirnseite des Körpers liegt dahinter (Abziehen); ein Käfig führt den Körper seitlich, die
Deckenwand liegt oben auf, die Klemme drückt auf seine Rückseite (Aufstecken). Die Klemme sitzt
zwischen Adapter und Pi und wird von den oberen Pi-Schrauben gehalten.

Alle Maße mit „GESCHÄTZT“ stammen aus einem Foto bzw. aus Standardwerten und müssen vor
dem Druck am echten Teil nachgemessen werden.
"""

import math
import os

import FreeCAD as App
import Part

P = dict(
    # --- Wandstärken und Spiel ---
    wall=2.0,            # Wandstärke Unterteil
    lid=3.0,             # Deckelstärke (M3-Senkkopf muss ganz versenkt sein)
    lip=1.0,             # Lippe vor dem Stecker (kostet Einstecktiefe! siehe README)
    clr=0.2,             # Spiel für Passungen

    # --- Außenmaße: nur x_min fest, der Rest wird in layout() so knapp wie möglich berechnet ---
    x_min=-18.0,         # vordere Außenkante (Pi 1 mm neben der Wand)
    edge_r=5.0,          # Eckenradius des Umrisses außen (innen edge_r − wall; 0 = eckig)
    lid_chamfer=1.0,     # Fase rund um die Außenseite des Deckels
    joint_chamfer=0.6,   # Schattenfuge: Fase an Unterteil und Deckel an der Stoßkante
    pi_top_gap=1.5,      # obere Platinenkante bis Deckenwand (Kamerabuchse steht 0,8 mm über)
    sd_gap=5.5,          # untere Platinenkante bis Boden (SD-Karte)
    side_gap=0.5,        # Winkelstecker bis hintere Wand
    lid_gap=0.5,         # höchstes Teil (Winkelstecker) bis Deckel

    # --- Buchse am Drucker ---
    socket_z=-17.0,      # Buchsenmitte unter der Sockel-Oberkante (GESCHÄTZT aus Foto)
    table_z=-120.0,      # Tischplatte unter der Sockel-Oberkante (gemessen); Gehäuse muss darüber enden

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

    # --- Kabel: gerader USB-A-Stecker → Micro-USB-Winkelstecker, Abgang nach unten ---
    # Maße aus Fotos mit Lineal (Dicken senkrecht zum Foto nicht sichtbar: GESCHÄTZT)
    cable_len=110.0,     # Kabel zwischen den Knickschutztüllen (gemessen)
    cable_d=5.5,         # Kabeldurchmesser
    cable_a_w=15.7,      # Umspritzung A-Stecker Breite (X)
    cable_a_t=8.0,       # Umspritzung A-Stecker Dicke (Y, GESCHÄTZT)
    cable_a_len=22.0,    # Umspritzung A-Stecker Länge (ragt unter den Turm)
    a_boot_len=10.5,     # Knickschutztülle A-Stecker: Länge
    a_boot_d=(9.6, 7.8), # Knickschutztülle A-Stecker: Ø oben / unten
    micro_out=12.5,      # Winkelstecker: Umspritzung ragt so weit über die Buchse hinaus (X)
    micro_t=8.2,         # Winkelstecker: Dicke (Y, GESCHÄTZT = Ø der Tülle)
    micro_above=5.2,     # Winkelstecker: Umspritzung über der Buchsenmitte
    micro_neck_below=4.9,  # Winkelstecker: oberer Block bis unter die Buchsenmitte
    micro_elbow_x=4.3,   # Winkelstecker: Knie beginnt so weit von der Buchse (X)
    micro_below=8.0,     # Winkelstecker: Knie bis unter die Buchsenmitte
    micro_boot_x=8.4,    # Winkelstecker: Achse von Tülle und Kabel ab Buchse (X)
    micro_boot_d=8.2,    # Winkelstecker: Ø Knickschutztülle
    micro_boot_len=9.3,  # Winkelstecker: Länge Knickschutztülle
    sd_out=2.5,          # SD-Karte steht so weit unten über die Platine (GESCHÄTZT)

    # --- Raspberry Pi Zero 2 W (65 × 30 mm, Löcher 58 × 23 mm, M2.5) ---
    pi_x0=-15.0,         # vordere Platinenkante (Anschlussseite zeigt nach hinten, +X)
    pi_w=30.0,
    pi_l=65.0,
    pi_t=1.6,            # Platinendicke laut STEP-Modell
    # vereinfachtes STEP-Modell des Pi (neben diesem Skript); fehlt es, wird ein Quader gezeichnet
    pi_step="Raspberry Pi Zero 2 W (vereinfacht).step",
    hole_inset=3.5,
    standoff_d=6.5,      # Abstandshalter mit M2,5-Einschmelzgewinde
    standoff_foot_d=8.0, # Fußkegel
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

    # --- Klemme: Platte zwischen Adapter-Rückseite und Pi ---
    clamp_t=2.0,

    # --- Deckel: hinten 2 Schrauben M3, vorne 2 Haken ---
    boss_d=7.5,
    hook_dz=(-12.0, -58.0),  # Lage der Haken relativ zur oberen Platinenkante
    hook_w=8.0,          # Breite der Haken (Z)
    hook_t=1.6,          # Dicke der Hakenzunge
    hook_len=5.0,        # Länge der Zunge unter dem Deckel
    hook_nose=1.0,       # Überstand der Hakennase
    hook_nose_h=1.5,

    # --- RP-SMA-Einbaubuchse in der Oberseite, hinter dem Adapter (1/4"-36 UNS, Normmaße, GESCHÄTZT) ---
    sma_x=19.3,
    sma_y=9.5,
    sma_hole=6.5,
    sma_flat=5.9,        # Maß Abflachung bis gegenüberliegender Rand (0 = rund)
    sma_thread_len=10.0, # Gewinde ab Innenseite der Wand
    sma_hex=8.0,         # Schlüsselweite Bund und Mutter
    sma_hex_t=2.0,
    sma_term_len=5.0,    # Lötanschluss
    sma_shrink_len=5.0,  # Schrumpfschlauch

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
    ant_angle=0.0,       # Knickwinkel: 0 = senkrecht nach oben, + = kippt nach hinten, − = nach vorne

    # --- Pigtail U.FL → RP-SMA ---
    pigtail_len=150.0,
    pigtail_d=1.13,
    ufl_below_usb=7.0,   # U.FL-Buchse (Umbau) unterhalb der Micro-USB-Datenbuchse, an der Platinenkante
    pig_cx=17.5,         # Wendel hinter dem Pi: Mitte X
    pig_dz=-3.5,         # Wendel: Mitte Z relativ zur Datenbuchse
    pig_y0=3.0,          # Wendel: Beginn in Y
    pig_pitch=2.0,
    pig_turns=2.5,

    # --- Status-LEDs 3 mm im Deckel: waagerechte Reihe unten mittig, von außen gesehen von links
    # nach rechts (= von vorne nach hinten) rot, grün, gelb, blau ---
    led_names=("LED_rot", "LED_gruen", "LED_gelb", "LED_blau"),
    led_pitch=4.0,       # Abstand der Bohrungsmitten
    led_dz=8.0,          # Mitte der Reihe über der Unterkante des Gehäuses
    led_hole=3.0,        # Bohrung für den LED-Körper
    led_flange=3.9,      # Kragen der LED, liegt innen am Deckel an
    holder_wall=1.2,     # gemeinsamer Halter innen: Wand um die Kragen-Nut
    holder_len=3.5,

    # --- Durchbrüche ---
    sd_slot_w=0.0,       # Schlitz für die SD-Karte im Boden (0 = keiner; der Boden liegt ~29 mm
                         # unter der Karte, darüber läuft der Kabelbogen – SD-Karte über den Deckel)

    # --- Lüftung (Kamineffekt: Zuluft unten, Abluft oben) ---
    slot_w=2.4,          # Langlöcher in Boden und Oberseite (laufen von der Druckerwand weg)
    slot_pitch=3.6,      # Stege 1,2 mm = 3 Bahnen mit 0,4-mm-Düse
    top_slot_y=(19.6, 24.4),     # Oberseite: über dem Pi, zwischen Klemme und Deckelrand
    bottom_slot_y=(5.0, 21.0),   # Boden
    grille_x=(-12.0, 25.0),      # Deckel: Feld aus Diagonalschlitzen, abgerundetes Rechteck (mittig)
    grille_screw_gap=1.8,        # Steg rund um die Senkung der oberen Deckelschraube im Feld
    grille_min_len=2.5,          # kürzere Schlitzstücke entfallen
    grille_top=5.0,              # Oberkante des Felds unter der Gehäuse-Oberkante
    grille_above_leds=9.0,       # Unterkante des Felds über der LED-Reihe
    grille_r=8.0,                # Eckenradius des Felds
    grille_slot_w=2.2,
    grille_pitch=4.5,            # Abstand der Schlitze (senkrecht zur Schlitzrichtung)
    grille_angle=45.0,
    led_recess=0.6,      # Mulde um die LED-Reihe in der Deckel-Außenseite: Tiefe
    led_recess_w=5.4,    # Breite (Langloch um alle vier LEDs)
)

DOC_NAME = "Gehaeuse_USB_Stick"
HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()


def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, App.Vector(x0, y0, z0))


def cyl_y(x, z, d, y0, y1):
    return Part.makeCylinder(d / 2, y1 - y0, App.Vector(x, y0, z), App.Vector(0, 1, 0))


def cyl_z(x, y, d, z0, z1):
    return Part.makeCylinder(d / 2, z1 - z0, App.Vector(x, y, z0), App.Vector(0, 0, 1))


def hex_z(x, y, af, z0, z1):
    """Sechskant (Schlüsselweite af) entlang Z, Schlüsselflächen quer zu X."""
    r = af / math.sqrt(3)
    pts = [App.Vector(x + r * math.cos(math.radians(a)), y + r * math.sin(math.radians(a)), z0)
           for a in range(30, 390, 60)]
    face = Part.Face(Part.makePolygon(pts + [pts[0]]))
    return face.extrude(App.Vector(0, 0, z1 - z0))


def rounded_box(x0, x1, y0, y1, z0, z1, r):
    """Quader mit gerundeten Kanten in Y-Richtung (= Ecken des Umrisses in der XZ-Ansicht)."""
    b = box(x0, x1, y0, y1, z0, z1)
    if r <= 0:
        return b
    return b.makeFillet(r, [e for e in b.Edges if abs(e.BoundBox.YMax - e.BoundBox.YMin) > 1e-6])


def edges_at_y(shape, y):
    """Alle Kanten, die ganz in der Ebene Y = y liegen (Umriss einer Stirnfläche)."""
    return [e for e in shape.Edges
            if abs(e.BoundBox.YMin - y) < 1e-6 and abs(e.BoundBox.YMax - y) < 1e-6]


def stadium(a, b, w, axis, t0, t1):
    """Langloch mit runden Enden (Mittelpunkte a, b; Breite w), extrudiert von t0 bis t1.
    axis "y": a, b = (x, z), Loch entlang Y; axis "z": a, b = (x, y), Loch entlang Z."""
    def v(u, s):
        return App.Vector(u, t0, s) if axis == "y" else App.Vector(u, s, t0)
    (u1, s1), (u2, s2) = a, b
    r = w / 2
    L = math.hypot(u2 - u1, s2 - s1)
    if L < 1e-6:
        face = Part.Face(Part.Wire(Part.makeCircle(r, v(u1, s1),
                                                   App.Vector(0, 1, 0) if axis == "y" else App.Vector(0, 0, 1))))
    else:
        du, ds = (u2 - u1) / L, (s2 - s1) / L
        nu, ns = -ds * r, du * r
        A, B = v(u1 + nu, s1 + ns), v(u2 + nu, s2 + ns)
        C, D = v(u2 - nu, s2 - ns), v(u1 - nu, s1 - ns)
        face = Part.Face(Part.Wire([Part.LineSegment(A, B).toShape(),
                                    Part.Arc(B, v(u2 + du * r, s2 + ds * r), C).toShape(),
                                    Part.LineSegment(C, D).toShape(),
                                    Part.Arc(D, v(u1 - du * r, s1 - ds * r), A).toShape()]))
    return face.extrude(App.Vector(0, t1 - t0, 0) if axis == "y" else App.Vector(0, 0, t1 - t0))


def stadium_area(a, b, w):
    return math.hypot(b[0] - a[0], b[1] - a[1]) * w + math.pi * (w / 2) ** 2


def slot_row(lo, hi, pitch):
    """X-Lagen einer Schlitzreihe: so viele wie zwischen lo und hi passen, mittig verteilt."""
    n = int(math.floor((hi - lo) / pitch + 1e-9)) + 1
    x0 = (lo + hi) / 2 - (n - 1) / 2 * pitch
    return [x0 + i * pitch for i in range(n)]


def wall_slots(p):
    """Langlöcher in Oberseite und Boden: (Name, [(a, b)]) mit a, b = (x, y) der Mittelpunkte.
    Sie bleiben aus den gerundeten Ecken heraus, unten auch aus dem Deckeldom vorne."""
    r = p["slot_w"] / 2
    lo = p["x_min"] + max(p["edge_r"], p["wall"]) + 1 + r
    hi = p["x_max"] - max(p["edge_r"], p["wall"]) - 1 - r
    bx, bz, by = boss_positions(p)[1]
    lo_bottom = max(lo, bx + p["boss_d"] / 2 + 1.5 + r)
    out = []
    for name, (ya, yb), xs in (("oben", p["top_slot_y"], slot_row(lo, hi, p["slot_pitch"])),
                               ("unten", p["bottom_slot_y"], slot_row(lo_bottom, hi, p["slot_pitch"]))):
        out.append((name, [((x, ya + r), (x, yb - r)) for x in xs]))
    return out


def grille_slots(p):
    """Diagonalschlitze im Deckel: [(a, b)] mit a, b = (x, z) der Mittelpunkte. Die Schlitze
    füllen ein abgerundetes Rechteck; ihre runden Enden folgen dessen Rand und einem runden
    Freiraum um jede Deckelschraube, die im Feld liegt."""
    r = p["grille_slot_w"] / 2
    x0, x1 = p["grille_x"][0] + r, p["grille_x"][1] - r
    z1 = p["z_max"] - p["grille_top"] - r
    z0 = led_positions(p)[0][2] + p["grille_above_leds"] + r
    rr = max(p["grille_r"] - r, 0.0)
    keep = p["m3_csk_d"] / 2 + p["grille_screw_gap"] + r
    screws_xz = [(x, z) for x, z, y in boss_positions(p)]

    def inside(x, z):
        if not (x0 <= x <= x1 and z0 <= z <= z1):
            return False
        if any((x - sx) ** 2 + (z - sz) ** 2 < keep * keep for sx, sz in screws_xz):
            return False
        dx = max(x0 + rr - x, 0.0, x - (x1 - rr))
        dz = max(z0 + rr - z, 0.0, z - (z1 - rr))
        return dx * dx + dz * dz <= rr * rr

    a = math.radians(p["grille_angle"])
    d = (math.cos(a), math.sin(a))
    n = (-d[1], d[0])
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    big = math.hypot(x1 - x0, z1 - z0)
    steps = int(2 * big / 0.05)
    out = []
    k_max = int(big / p["grille_pitch"]) + 1
    for k in range(-k_max, k_max + 1):
        s = k * p["grille_pitch"]
        # zusammenhängende Abschnitte innerhalb des Felds (der Freiraum kann eine Linie teilen)
        runs, start, prev = [], None, None
        for i in range(steps + 1):
            t = -big + i * 0.05
            if inside(cx + n[0] * s + d[0] * t, cz + n[1] * s + d[1] * t):
                start = t if start is None else start
                prev = t
            elif start is not None:
                runs.append((start, prev))
                start = None
        if start is not None:
            runs.append((start, prev))
        for t0, t1 in runs:
            if t1 - t0 < p["grille_min_len"]:
                continue
            out.append(((cx + n[0] * s + d[0] * t0, cz + n[1] * s + d[1] * t0),
                        (cx + n[0] * s + d[0] * t1, cz + n[1] * s + d[1] * t1)))
    return out


def fuse(shapes):
    result = shapes[0]
    for s in shapes[1:]:
        result = result.fuse(s)
    return result.removeSplitter()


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


def micro_port(p):
    """Mitte der Micro-USB-Datenbuchse des Pi: (x Platinenkante, y, z)."""
    port_z = p["pi_z_top"] - p["pi_l"] + 41.4   # 41,4 mm vom SD-Ende
    return p["pi_x0"] + p["pi_w"], p["pi_y"] + p["pi_t"] + 1.35, port_z


def micro_face(p):
    """Stirnseite der Micro-USB-Buchse (dort liegt die Umspritzung des Steckers an)."""
    return p["pi_x0"] + p["pi_w"] + 0.8


def micro_plug(p):
    """Hüllquader des Micro-USB-Winkelsteckers samt Tülle: (x0, x1, y0, y1, z0, z1)."""
    x_edge, py, pz = micro_port(p)
    x0 = micro_face(p)
    return (x0, x0 + p["micro_out"], py - p["micro_t"] / 2, py + p["micro_t"] / 2,
            pz - p["micro_below"] - p["micro_boot_len"], pz + p["micro_above"])


def micro_plug_shape(p):
    """Winkelstecker nach Foto: oberer Block an der Buchse, Knie, Tülle nach unten."""
    x_edge, py, pz = micro_port(p)
    x0 = micro_face(p)
    y0, y1 = py - p["micro_t"] / 2, py + p["micro_t"] / 2
    upper = box(x0, x0 + p["micro_out"], y0, y1, pz - p["micro_neck_below"], pz + p["micro_above"])
    knee = box(x0 + p["micro_elbow_x"], x0 + p["micro_out"], y0, y1, pz - p["micro_below"],
               pz - p["micro_neck_below"] + 0.01)
    zb = pz - p["micro_below"]
    boot = cyl_z(x0 + p["micro_boot_x"], py, p["micro_boot_d"], zb - p["micro_boot_len"], zb + 0.01)
    return fuse([upper, knee, boot])


def micro_cable_end(p):
    """Ende der Tülle am Winkelstecker; das Kabel geht dort senkrecht nach unten weiter."""
    x_edge, py, pz = micro_port(p)
    return App.Vector(micro_face(p) + p["micro_boot_x"], py,
                      pz - p["micro_below"] - p["micro_boot_len"])


def a_cable_end(p):
    """Ende der Tülle am A-Stecker; das Kabel geht dort senkrecht nach unten weiter."""
    tx0, tx1, ty0, ty1, tz0, tz1 = adapter_tower(p)
    return App.Vector(0, (ty0 + ty1) / 2, tz0 - p["cable_a_len"] - p["a_boot_len"])


def cable_radius(p):
    """Radius des U-Bogens: halber Abstand zwischen den beiden senkrechten Kabelenden."""
    return (micro_cable_end(p).x - a_cable_end(p).x) / 2


def cable_curve(p, zc):
    """Kabelführung (Kabelmitte) als weiter U-Bogen unter dem Pi:
    vom A-Stecker senkrecht zwischen den unteren Abstandshaltern hinab, Halbkreis (Mitte auf
    Höhe zc) unter dem Pi hindurch zur Anschlussseite, dort senkrecht nach oben in die Tülle
    des Winkelsteckers. Im Bogen wandert das Kabel von der Tiefe des A-Steckers (hinter dem Pi)
    zur Tiefe des Winkelsteckers (neben der Platine)."""
    a, m = a_cable_end(p), micro_cable_end(p)
    R = cable_radius(p)
    xc = a.x + R
    n = 24
    pts = []

    def add(v):
        if not pts or (v - pts[-1]).Length > 1e-6:
            pts.append(v)

    for i in range(n + 1):                                          # senkrecht hinab
        add(App.Vector(a.x, a.y, a.z + (zc - a.z) * i / n))
    for i in range(1, 4 * n + 1):                                   # Halbkreis
        t = i / (4 * n)
        ph = math.pi * (1 + t)
        add(App.Vector(xc + R * math.cos(ph), a.y + (m.y - a.y) * (1 - math.cos(math.pi * t)) / 2,
                       zc + R * math.sin(ph)))
    for i in range(1, n + 1):                                       # senkrecht hinauf
        add(App.Vector(m.x, m.y, zc + (m.z - zc) * i / n))
    # angenähert statt interpoliert: die dicht interpolierte Kurve wellt sich, MakePipeShell scheitert
    bs = Part.BSplineCurve()
    bs.approximate(Points=pts, DegMax=5, Tolerance=0.05)
    return bs


def min_bend_radius(bs, n=600):
    r = 1e9
    for i in range(1, n):
        k = bs.curvature(bs.FirstParameter + (bs.LastParameter - bs.FirstParameter) * i / n)
        if k > 1e-9:
            r = min(r, 1 / k)
    return r


def layout(p):
    """Abgeleitete Maße: Gehäuse so knapp wie möglich um Adapter, Pi, Winkelstecker und Kabel."""
    q = dict(p)
    w = q["wall"]
    q["z_max"] = q["socket_z"] + q["adapter_h"] / 2 + q["clr"] + w      # Deckenwand liegt auf dem Adapter
    q["pi_z_top"] = q["z_max"] - w - q["pi_top_gap"]
    q["pi_y"] = q["lip"] + q["adapter_l"] + q["clamp_t"]                 # Pi liegt auf der Klemme
    mx0, mx1, my0, my1, mz0, mz1 = micro_plug(q)
    q["x_max"] = math.ceil((mx1 + q["side_gap"] + w) * 2) / 2
    q["depth"] = math.ceil((my1 + q["lid_gap"] + q["lid"]) * 2) / 2
    # U-Bogen des Kabels unter dem Pi: so tief, dass das Kabel (cable_len) genau hineinpasst.
    # Er muss unter dem Fußkegel des hinteren unteren Abstandshalters durch.
    r = q["cable_d"] / 2
    R = cable_radius(q)
    xc = a_cable_end(q).x + R
    pi_bottom = q["pi_z_top"] - q["pi_l"]
    sx = q["pi_x0"] + q["pi_w"] - q["hole_inset"]
    fr = q["standoff_foot_d"] / 2
    foot_bottom = pi_bottom + q["hole_inset"] - fr
    depth_at = [math.sqrt(max(R * R - (x - xc) ** 2, 0.0)) for x in (sx - fr, sx + fr)]
    hi = foot_bottom - r - 0.3 + min(depth_at)
    L = q["cable_len"]
    if cable_curve(q, hi).length() > L:
        raise ValueError("Kabel zu kurz für den U-Bogen unter dem Pi")
    lo = hi - 80
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if cable_curve(q, mid).length() > L else (lo, mid)
    q["cable_z"] = hi
    floor = min(pi_bottom - q["sd_gap"], hi - R - r - 0.3)
    q["z_min"] = floor - w
    if q["z_min"] < q["table_z"] + 1.0:
        raise ValueError(f"Gehäuse reicht bis {q['z_min']:.1f} mm und stößt auf den Tisch ({q['table_z']} mm)")
    return q


def led_positions(p):
    """LED-Reihe: (Name, x, z), waagerecht mittig über der Unterkante, in Parameter-X von vorne
    nach hinten – von außen gesehen von links nach rechts."""
    n = len(p["led_names"])
    xc = (p["x_min"] + p["x_max"]) / 2
    z = p["z_min"] + p["led_dz"]
    return [(name, xc + (i - (n - 1) / 2) * p["led_pitch"], z) for i, name in enumerate(p["led_names"])]


def pi_holes(p):
    xs = (p["pi_x0"] + p["hole_inset"], p["pi_x0"] + p["pi_w"] - p["hole_inset"])
    zs = (p["pi_z_top"] - p["hole_inset"], p["pi_z_top"] - p["pi_l"] + p["hole_inset"])
    return [(x, z) for x in xs for z in zs]


def is_upper(p, z):
    """Obere Pi-Löcher: Abstandshalter enden an der Klemme, die Schrauben halten sie mit."""
    return z > p["pi_z_top"] - p["pi_l"] / 2


def boss_positions(p):
    """Dome für die Deckelschrauben: (x, z, y0). Oben ein kurzer Dom an der hinteren Wand
    zwischen Antennenbuchse und Winkelstecker (dahinter bleibt Platz für das Pigtail), unten ein
    durchgehender Dom in der vorderen Ecke – hinten unten läuft der Kabelbogen."""
    off = p["wall"] + p["boss_d"] / 2
    y_top = p["depth"] - p["lid"]
    y0 = y_top - (p["m3_screw_len"] - p["lid"] + 1.5)
    z_upper = micro_plug(p)[5] + p["boss_d"] / 2 + 1.0
    # unten in der Ecke: bei großem Eckenradius genau in dessen Mittelpunkt, sonst schneidet die
    # Fase am Deckel in die Senkung
    if p["edge_r"] >= p["m3_csk_d"] / 2 + p["lid_chamfer"] + 0.5:
        off_lo = p["edge_r"]
    else:
        off_lo = off
    return [(p["x_max"] - off, z_upper, y0), (p["x_min"] + off_lo, p["z_min"] + off_lo, p["wall"])]


def boss_bracket(p, x, z, y0):
    """Kurzer Dom an der hinteren Wand, Unterseite 45° schräg zur Wand (ohne Stütze druckbar)."""
    r = p["boss_d"] / 2
    xw = p["x_max"] - p["wall"] + 0.01
    y_top = p["depth"] - p["lid"]
    drop = xw - (x - r)
    side = Part.Face(Part.makePolygon([App.Vector(x - r, y_top, z - r), App.Vector(x - r, y0, z - r),
                                       App.Vector(xw, y0 - drop, z - r), App.Vector(xw, y_top, z - r),
                                       App.Vector(x - r, y_top, z - r)]))
    prism = side.extrude(App.Vector(0, 0, 2 * r))
    d_shape = cyl_y(x, z, p["boss_d"], y0 - drop - 1, y_top).fuse(box(x, xw, y0 - drop - 1, y_top, z - r, z + r))
    return prism.common(d_shape)


def insert_hole(x, z, top_y, insert_d, insert_len, clear_d, depth):
    """Bohrung für ein Einschmelzgewinde von oben (+Y) plus Freiraum für das Schraubenende."""
    hole = cyl_y(x, z, insert_d, top_y - insert_len - 0.5, top_y + 1)
    return hole.fuse(cyl_y(x, z, clear_d, top_y - depth, top_y))


def a_plug_box(p):
    """Umspritzung des A-Steckers unter dem Turm: (x0, x1, y0, y1, z0, z1)."""
    tx0, tx1, ty0, ty1, tz0, tz1 = adapter_tower(p)
    yc = (ty0 + ty1) / 2
    return (-p["cable_a_w"] / 2, p["cable_a_w"] / 2, yc - p["cable_a_t"] / 2, yc + p["cable_a_t"] / 2,
            tz0 - p["cable_a_len"], tz0)


def make_unterteil(p):
    w, c = p["wall"], p["clr"]
    y_top = p["depth"] - p["lid"]
    zt = p["z_max"]
    outer = rounded_box(p["x_min"], p["x_max"], 0, y_top, p["z_min"], zt, p["edge_r"])
    if p["joint_chamfer"] > 0:                  # Schattenfuge zum Deckel
        outer = outer.makeChamfer(p["joint_chamfer"], edges_at_y(outer, y_top))
    inner = rounded_box(p["x_min"] + w, p["x_max"] - w, w, y_top + 1, p["z_min"] + w, zt - w,
                        max(p["edge_r"] - w, 0))
    shell = outer.cut(inner)

    bx0, bx1, by0, by1, bz0, bz1 = adapter_body(p)
    adds = []

    # Käfig: Seitenwände neben dem Adapterkörper bis zur Deckenwand (oben liegt die Deckenwand auf)
    cw = 1.6
    adds.append(box(bx0 - c - cw, bx0 - c, w, by1, bz0 - c, zt - w + 0.01))
    adds.append(box(bx1 + c, bx1 + c + cw, w, by1, bz0 - c, zt - w + 0.01))
    # Abstandshalter für den Pi (oben nur bis zur Klemme), mit Fußkegel gegen Abbrechen
    for x, z in pi_holes(p):
        top = by1 if is_upper(p, z) else p["pi_y"]
        adds.append(cyl_y(x, z, p["standoff_d"], w, top))
        adds.append(Part.makeCone(p["standoff_foot_d"] / 2, p["standoff_d"] / 2, p["standoff_foot_h"],
                                  App.Vector(x, w, z), App.Vector(0, 1, 0)))
    # Dome für die Deckelschrauben
    for x, z, y0 in boss_positions(p):
        adds.append(boss_bracket(p, x, z, y0) if y0 > w + 0.01 else cyl_y(x, z, p["boss_d"], y0, y_top))

    part = fuse([shell] + adds)

    cuts = []
    # Freiraum für Adapterkörper (inkl. Tasche in der Rückwand bis auf die Lippe) und Buchsenturm
    cuts.append(box(bx0 - c, bx1 + c, p["lip"], by1 + 0.01, bz0 - c, bz1 + c))
    tx0, tx1, ty0, ty1, tz0, tz1 = adapter_tower(p)
    cuts.append(box(tx0 - c, tx1 + c, ty0 - c, ty1 + c, tz0 - 0.01, tz1 + 0.01))
    ax0, ax1, ay0, ay1, az0, az1 = a_plug_box(p)
    cuts.append(box(ax0 - c, ax1 + c, ay0 - c, ay1 + c, az0 - p["a_boot_len"], az1))
    # Öffnung für den Stecker durch die Lippe
    sz = p["socket_z"]
    cuts.append(box(-p["shell_w"] / 2 - c, p["shell_w"] / 2 + c, -1, p["lip"] + 0.01,
                    sz - p["shell_h"] / 2 - c, sz + p["shell_h"] / 2 + c))
    # Einschmelzgewinde: Pi M2,5 (Schraube 10 mm, oben zusätzlich durch die Klemme), Deckel M3 (8–12 mm)
    for x, z in pi_holes(p):
        if is_upper(p, z):
            cuts.append(insert_hole(x, z, by1, p["insert_m25_d"], p["insert_m25_len"], p["m25_clear"],
                                    p["m25_screw_len"] - p["pi_t"] - p["clamp_t"] + 1))
        else:
            cuts.append(insert_hole(x, z, p["pi_y"], p["insert_m25_d"], p["insert_m25_len"], p["m25_clear"],
                                    p["m25_screw_len"] - p["pi_t"] + 1))
    for x, z, y0 in boss_positions(p):
        cuts.append(insert_hole(x, z, y_top, p["insert_m3_d"], p["insert_m3_len"], p["m3_clear"] - 0.2,
                                p["m3_screw_len"] - p["lid"] + 1))
    # Fenster für die Haken des Deckels in der vorderen Wand
    for dz in p["hook_dz"]:
        z = p["pi_z_top"] + dz
        hw = p["hook_w"] / 2 + c
        ny0 = y_top - p["hook_len"]
        cuts.append(box(p["x_min"] - 1, p["x_min"] + w + 1, ny0 - c, ny0 + p["hook_nose_h"] + 0.3, z - hw, z + hw))
    # RP-SMA-Buchse in der Oberseite (D-Loch, Abflachung zum Deckel hin)
    hole = cyl_z(p["sma_x"], p["sma_y"], p["sma_hole"], zt - w - 1, zt + 1)
    if p["sma_flat"] > 0:
        r = p["sma_hole"] / 2
        flat_y = p["sma_y"] - r + p["sma_flat"]
        hole = hole.common(box(p["sma_x"] - r - 1, p["sma_x"] + r + 1, p["sma_y"] - r - 1, flat_y,
                               zt - w - 2, zt + 2))
    cuts.append(hole)
    # Lüftung: Langlöcher im Boden (Zuluft) und in der Oberseite über dem Pi (Abluft)
    for name, slots in wall_slots(p):
        z0 = zt - w - 1 if name == "oben" else p["z_min"] - 1
        for a, b in slots:
            cuts.append(stadium(a, b, p["slot_w"], "z", z0, z0 + w + 2))
    # Schlitz für die SD-Karte in der Unterseite (optional)
    if p["sd_slot_w"] > 0:
        xc = p["pi_x0"] + p["pi_w"] / 2
        cuts.append(box(xc - p["sd_slot_w"] / 2, xc + p["sd_slot_w"] / 2, p["pi_y"] - 3,
                        p["pi_y"] + p["pi_t"] + 4, p["z_min"] - 1, p["z_min"] + w + 1))

    for cut in cuts:
        part = part.cut(cut)
    return part.removeSplitter()


def make_klemme(p):
    """Platte auf der Rückseite des Adapterkörpers; liegt auf den oberen Abstandshaltern, der Pi
    liegt auf ihr, die oberen Pi-Schrauben gehen durch sie hindurch."""
    bx0, bx1, by0, y0, bz0, bz1 = adapter_body(p)
    ups = [(x, z) for x, z in pi_holes(p) if is_upper(p, z)]
    r = p["standoff_d"] / 2
    x0 = min(x for x, z in ups) - r
    x1 = max(x for x, z in ups) + r
    zc = ups[0][1]
    plate = box(x0, x1, y0, y0 + p["clamp_t"], min(zc - r, bz0), p["z_max"] - p["wall"] - 0.5)
    for x, z in ups:
        plate = plate.cut(cyl_y(x, z, p["m25_clear"] + 0.2, y0 - 1, y0 + p["clamp_t"] + 1))
    return plate.removeSplitter()


def make_deckel(p):
    w, c = p["wall"], p["clr"]
    y0 = p["depth"] - p["lid"]
    zt = p["z_max"]
    plate = rounded_box(p["x_min"], p["x_max"], y0, p["depth"], p["z_min"], zt, p["edge_r"])
    if p["lid_chamfer"] > 0:                    # Fase rund um die Außenseite
        plate = plate.makeChamfer(p["lid_chamfer"], edges_at_y(plate, p["depth"]))
    if p["joint_chamfer"] > 0:                  # Schattenfuge zum Unterteil
        plate = plate.makeChamfer(p["joint_chamfer"], edges_at_y(plate, y0))
    # Zentrierrand, der in das Unterteil greift (Ecken folgen der Innenrundung des Unterteils)
    ri = max(p["edge_r"] - w - c, 0)
    rim_out = rounded_box(p["x_min"] + w + c, p["x_max"] - w - c, y0 - 2.5, y0, p["z_min"] + w + c, zt - w - c, ri)
    rim_in = rounded_box(p["x_min"] + w + c + 1.2, p["x_max"] - w - c - 1.2, y0 - 3, y0 + 0.01,
                         p["z_min"] + w + c + 1.2, zt - w - c - 1.2, max(ri - 1.2, 0))
    rim = rim_out.cut(rim_in)
    for x, z, yb in boss_positions(p):
        rd = p["boss_d"] / 2 + c + 0.2
        rim = rim.cut(cyl_y(x, z, 2 * rd, y0 - 3, y0 + 0.01))
        if yb > w + 0.01:                       # kurzer Dom: hängt an der hinteren Wand
            rim = rim.cut(box(x, p["x_max"], y0 - 3, y0 + 0.01, z - rd, z + rd))
    # Aussparung im Rand für den Micro-USB-Winkelstecker
    mx0, mx1, my0, my1, mz0, mz1 = micro_plug(p)
    rim = rim.cut(box(mx0 - 0.5, mx1 + 0.5, my0 - 0.5, y0 + 0.01, mz0 - 0.5, mz1 + 0.5))
    part = plate.fuse(rim)
    # LED-Reihe: gemeinsamer Halter innen mit einer Nut für die Kragen (bei 4 mm Teilung passen
    # keine Einzelhülsen), LED von innen einstecken, Kragen liegt am Deckel an
    leds = led_positions(p)
    xs = [x for name, x, z in leds]
    zl = leds[0][2]
    fl = p["led_flange"] / 2 + c
    hw = p["holder_wall"]
    part = part.fuse(box(min(xs) - fl - hw, max(xs) + fl + hw, y0 - p["holder_len"], y0 + 0.01,
                         zl - fl - hw, zl + fl + hw))
    part = part.cut(box(min(xs) - fl, max(xs) + fl, y0 - p["holder_len"] - 1, y0, zl - fl, zl + fl))
    for name, x, z in leds:
        part = part.cut(cyl_y(x, z, p["led_hole"], y0 - 1, p["depth"] + 1))
    # flache Mulde um die LED-Reihe in der Außenseite
    if p["led_recess"] > 0:
        part = part.cut(stadium((min(xs), zl), (max(xs), zl), p["led_recess_w"], "y",
                                p["depth"] - p["led_recess"], p["depth"] + 1))
    # Haken vorne: Zunge innen an der vorderen Wand, Nase greift in ein Fenster der Wand
    xi = p["x_min"] + w + c
    for dz in p["hook_dz"]:
        z = p["pi_z_top"] + dz
        hw = p["hook_w"] / 2
        ny0 = y0 - p["hook_len"]
        part = part.fuse(box(xi, xi + p["hook_t"], ny0, y0 + 0.01, z - hw, z + hw))
        part = part.fuse(box(xi - p["hook_nose"], xi + 0.01, ny0, ny0 + p["hook_nose_h"], z - hw, z + hw))
    # Schrauben hinten: M3-Senkkopf (90°), Kopf bündig in der Außenseite
    csk_h = (p["m3_csk_d"] - p["m3_clear"]) / 2
    for x, z, yb in boss_positions(p):
        part = part.cut(cyl_y(x, z, p["m3_clear"], y0 - 4, p["depth"] + 1))
        cone = Part.makeCone(p["m3_clear"] / 2, p["m3_csk_d"] / 2, csk_h,
                             App.Vector(x, p["depth"] - csk_h, z), App.Vector(0, 1, 0))
        part = part.cut(cone.fuse(cyl_y(x, z, p["m3_csk_d"], p["depth"] - 0.01, p["depth"] + 1)))
    # Lüftungsgitter: Diagonalschlitze in einem abgerundeten Feld über fast die ganze Höhe
    grille = fuse([stadium(a, b, p["grille_slot_w"], "y", y0 - 1, p["depth"] + 1) for a, b in grille_slots(p)])
    part = part.cut(grille)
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
    """RP-SMA-Einbaubuchse in der Oberseite mit Pigtail-Ende; liefert (Form, Punkt wo das Kabel austritt)."""
    x, y = p["sma_x"], p["sma_y"]
    wall_in = p["z_max"] - p["wall"]
    hx, ht = p["sma_hex"], p["sma_hex_t"]
    z_term = wall_in - ht - p["sma_term_len"]
    z_end = z_term - p["sma_shrink_len"]
    parts = [
        hex_z(x, y, hx, wall_in - ht, wall_in),                        # Bund innen
        cyl_z(x, y, 6.35, wall_in, wall_in + p["sma_thread_len"]),     # Gewinde durch die Wand
        hex_z(x, y, hx, p["z_max"], p["z_max"] + ht),                  # Mutter außen
        cyl_z(x, y, 5.0, z_term, wall_in - ht),                        # Lötanschluss
        cyl_z(x, y, 3.0, z_end, z_term),                               # Schrumpfschlauch
    ]
    return fuse(parts), App.Vector(x, y, z_end)


def antenna(p):
    """Paddelantenne mit Knickgelenk, auf die Buchse geschraubt (Achse entlang +Z)."""
    x, y = p["sma_x"], p["sma_y"]
    z0 = p["z_max"] - p["wall"] + p["sma_thread_len"] - p["ant_engage"]   # Stirnseite der Rändelmutter
    pivot = z0 + p["ant_pivot"]
    lower = cyl_z(x, y, p["ant_conn_d"], z0, z0 + p["ant_conn_len"])
    lower = lower.fuse(cyl_z(x, y, p["ant_knuckle_d"], z0 + p["ant_conn_len"], pivot))
    w, t = p["ant_blade_w"], p["ant_blade_t"]
    tip_c = z0 + p["ant_len"] - w / 2
    upper = fuse([
        cyl_z(x, y, p["ant_knuckle_d"], pivot, z0 + p["ant_knuckle_end"]),
        cyl_z(x, y, p["ant_barrel_d"], z0 + p["ant_knuckle_end"], z0 + p["ant_blade_start"]),
        box(x - w / 2, x + w / 2, y - t / 2, y + t / 2, z0 + p["ant_blade_start"], tip_c),
        cyl_y(x, tip_c, w, y - t / 2, y + t / 2),                     # runde Spitze
    ])
    # Gelenkachse quer zur Wand (Y): Paddel klappt in der XZ-Ebene, also entlang der Druckerwand
    upper.rotate(App.Vector(x, y, pivot), App.Vector(0, 1, 0), p["ant_angle"])
    return lower.fuse(upper)


def pigtail(p, end):
    """U.FL-Stecker am Pi und 15-cm-Kabel: unter dem Winkelstecker um die Platinenkante, als
    Wendel hinter dem Pi, dann nach oben zur Einbaubuchse.

    Der Radius der Wendel wird so gelöst, dass das Kabel genau pigtail_len lang ist.
    """
    x_edge, py, pz = micro_port(p)
    ufl_x, ufl_z = x_edge - 2.5, pz - p["ufl_below_usb"]
    ufl_y0 = p["pi_y"] + p["pi_t"]
    ufl = box(ufl_x - 1.5, ufl_x + 1.5, ufl_y0, ufl_y0 + 2.5, ufl_z - 1.5, ufl_z + 1.5)
    start = App.Vector(ufl_x, ufl_y0 + 1.3, ufl_z)
    cx, cz = p["pig_cx"], pz + p["pig_dz"]
    y0, pitch, turns = p["pig_y0"], p["pig_pitch"], p["pig_turns"]

    def points(r):
        pts = [start, App.Vector(ufl_x + 0.5, start.y, ufl_z - 3),
               App.Vector(ufl_x + 0.8, start.y, ufl_z - 4.0),
               App.Vector(x_edge + 0.8, start.y - 0.3, ufl_z - 5.0),
               App.Vector(x_edge + 1.8, p["pi_y"] - 0.2, ufl_z - 5.5),
               App.Vector(x_edge + 2.3, p["pi_y"] - 2.7, ufl_z - 5.0)]
        n = 24 * int(math.ceil(turns))
        for i in range(n + 1):
            a = 2 * math.pi * turns * i / n
            pts.append(App.Vector(cx + r * math.sin(a), y0 + pitch * turns * i / n, cz - r * math.cos(a)))
        pts += [App.Vector(end.x, end.y, end.z - 5), end]
        return pts

    def curve(r):
        bs = Part.BSplineCurve()
        bs.interpolate(points(r))
        return bs

    lo, hi = 2.0, p["x_max"] - p["wall"] - 0.6 - cx - p["pigtail_d"] / 2
    if curve(hi).length() < p["pigtail_len"]:
        raise ValueError("Pigtail passt nicht: mehr Windungen (pig_turns) vorsehen")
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


def usb_cable(p):
    """Kabel zwischen den Tüllen von A-Stecker und Micro-Winkelstecker (siehe cable_curve());
    liefert (Form, Länge)."""
    bs = cable_curve(p, p["cable_z"])
    path = Part.Wire(bs.toShape())
    e = path.Edges[0]
    circle = Part.Wire(Part.makeCircle(p["cable_d"] / 2, e.valueAt(e.FirstParameter), e.tangentAt(e.FirstParameter)))
    return path.makePipeShell([circle], True, True), bs.length()


def screws(p):
    """Alle Schrauben eingeschraubt (Kopf + Schaft) – zur Kontrolle von Kopffreiheit und Länge."""
    out = []
    hd, hh, ln = p["m25_head_d"], p["m25_head_h"], p["m25_screw_len"]
    top = p["pi_y"] + p["pi_t"]
    for x, z in pi_holes(p):                                  # Pi: Panhead auf der Platine
        out += [cyl_y(x, z, hd, top, top + hh), cyl_y(x, z, 2.5, top - ln, top)]
    csk_h = (6.0 - 3.0) / 2
    for x, z, y0 in boss_positions(p):                        # Deckel: M3 × 12 Senkkopf (längste)
        out.append(Part.makeCone(1.5, 3.0, csk_h, App.Vector(x, p["depth"] - csk_h, z), App.Vector(0, 1, 0)))
        out.append(cyl_y(x, z, 3.0, p["depth"] - p["m3_screw_len"], p["depth"] - csk_h))
    return Part.makeCompound(out)


def make_dummies(p):
    """Platzhalter zur Kontrolle (werden nicht exportiert)."""
    d = {}
    d["Drucker_Wand"] = box(-70, 60, -3, 0, p["table_z"], 0)
    d["Drucker_Tisch"] = box(-70, 60, -3, 40, p["table_z"] - 3, p["table_z"])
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
    a_plug = a_plug.fuse(box(*a_plug_box(p)))
    az0 = a_plug_box(p)[4]
    d0, d1 = p["a_boot_d"]
    a_plug = a_plug.fuse(Part.makeCone(d0 / 2, d1 / 2, p["a_boot_len"], App.Vector(0, yc, az0 + 0.01),
                                       App.Vector(0, 0, -1)))
    d["Kabel_A_Stecker"] = a_plug.removeSplitter()
    # Kabel: Micro-USB-Winkelstecker in der Datenbuchse des Pi, Kabel nach unten
    d["Kabel_MicroUSB_Winkelstecker"] = micro_plug_shape(p)
    # SD-Karte, steht unten über die Platine
    pb = p["pi_z_top"] - p["pi_l"]
    xc = p["pi_x0"] + p["pi_w"] / 2
    ys = p["pi_y"] + p["pi_t"] + 0.5
    d["SD_Karte"] = box(xc - 5.5, xc + 5.5, ys, ys + 0.8, pb - p["sd_out"], pb - p["sd_out"] + 15)
    d["Kabel_USB"] = usb_cable(p)[0]
    sma, pigtail_end = sma_bulkhead(p)
    d["RP_SMA_Buchse"] = sma
    d["Antenne"] = antenna(p)
    ufl, pig = pigtail(p, pigtail_end)
    d["UFL_Stecker"] = ufl
    d["Pigtail"] = pig
    d["Schrauben"] = screws(p)
    y0 = p["depth"] - p["lid"]
    for name, x, z in led_positions(p):
        led = cyl_y(x, z, 3.0, y0, y0 + 4.3)                    # Körper mit Kuppel (vereinfacht)
        led = led.fuse(cyl_y(x, z, 3.8, y0 - 1.0, y0))            # Kragen
        led = led.fuse(box(x - 0.25, x + 0.25, y0 - 5.0, y0 - 1.0, z - 1.5, z + 1.5))  # Beinchen, gekürzt
        d[name] = led
    return d


DUMMY_COLORS = {
    "Pi_Zero_2W": (0.1, 0.5, 0.25),
    "USB_Winkeladapter": (0.15, 0.15, 0.15),
    "Kabel_A_Stecker": (0.25, 0.4, 0.8),
    "Kabel_MicroUSB_Winkelstecker": (0.25, 0.4, 0.8),
    "Kabel_USB": (0.25, 0.4, 0.8),
    "SD_Karte": (0.2, 0.3, 0.7),
    "Antenne": (0.1, 0.1, 0.1),
    "RP_SMA_Buchse": (0.85, 0.7, 0.2),
    "UFL_Stecker": (0.85, 0.7, 0.2),
    "Pigtail": (0.5, 0.5, 0.5),
    "LED_rot": (0.9, 0.1, 0.1),
    "LED_gelb": (0.95, 0.8, 0.1),
    "LED_blau": (0.1, 0.3, 0.95),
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
    q = layout(p)
    fcstd = os.path.join(HERE, "gehaeuse_usb_stick.FCStd")
    # auch eine per Datei → Öffnen geladene Kopie schließen (anderer interner Name, gleiche Datei),
    # sonst warnt FreeCAD beim Speichern vor „identischem physischem Pfad“
    for name, d in list(App.listDocuments().items()):
        if name == DOC_NAME or (d.FileName and os.path.normcase(os.path.abspath(d.FileName))
                                == os.path.normcase(os.path.abspath(fcstd))):
            App.closeDocument(name)
    doc = App.newDocument(DOC_NAME)

    parts = {
        "Unterteil": mirrored(make_unterteil(q)),
        "Klemme": mirrored(make_klemme(q)),
        "Deckel": mirrored(make_deckel(q)),
    }
    colors = {"Unterteil": (0.2, 0.2, 0.22), "Klemme": (0.85, 0.45, 0.1), "Deckel": (0.3, 0.3, 0.33)}
    for name, shape in parts.items():
        obj = doc.addObject("Part::Feature", name)
        obj.Shape = shape
        if App.GuiUp:
            obj.ViewObject.ShapeColor = colors[name]

    grp = doc.addObject("App::DocumentObjectGroup", "Platzhalter")
    for name, shape in make_dummies(q).items():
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
    report["Außenmaße (B × H × T)"] = (q["x_max"] - q["x_min"], round(q["z_max"] - q["z_min"], 1), q["depth"])
    report["USB-Kabel zwischen den Tüllen"] = round(usb_cable(q)[1], 1)
    report["Kabelebene unter dem Pi (Z)"] = round(q["cable_z"], 1)
    report["Kabel: kleinster Biegeradius"] = round(min_bend_radius(cable_curve(q, q["cable_z"])), 1)
    for name, slots in wall_slots(q):
        report[f"Lüftung {name} (Anzahl, mm²)"] = (len(slots), round(sum(stadium_area(a, b, q["slot_w"])
                                                                         for a, b in slots)))
    gs = grille_slots(q)
    report["Lüftung Deckel (Anzahl, mm²)"] = (len(gs), round(sum(stadium_area(a, b, q["grille_slot_w"])
                                                                for a, b in gs)))

    if export:
        import MeshPart
        stl_dir = os.path.join(HERE, "stl")
        os.makedirs(stl_dir, exist_ok=True)
        for name, shape in parts.items():
            mesh = MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.05, AngularDeflection=0.2, Relative=False)
            mesh.write(os.path.join(stl_dir, f"{name}.stl"))
        doc.saveAs(fcstd)
    return doc, report


if __name__ == "__main__" or App.GuiUp:
    _doc, _report = build()
    print("Gehäuse gebaut:", _report)
