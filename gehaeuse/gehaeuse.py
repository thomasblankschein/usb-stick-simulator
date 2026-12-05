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
  Unterteil  Rückwand (liegt an der Druckerwand) + Seitenwände, Tasche für den gewinkelten
             USB-A-Stecker, Abstandshalter für den Pi, Dome für die Deckelschrauben,
             Bohrung für die RP-SMA-Antennenbuchse oben, Schlitz für die SD-Karte unten
  Klemme     Bügel, der den USB-A-Stecker von hinten in die Tasche drückt (2× M2)
  Deckel     Außenseite mit Lüftungsschlitzen und drei 3-mm-Status-LEDs (4× M2)

Der USB-A-Stecker wird am Absatz zwischen Metallhülse und Umspritzung gehalten: Die Hülse
ragt durch eine Öffnung in der dünnen Lippe der Rückwand, die Umspritzung liegt dahinter
(Abziehen), die Klemme drückt von hinten (Aufstecken).

Alle Maße mit „GESCHÄTZT“ stammen aus einem Foto bzw. aus Standardwerten und müssen vor
dem Druck am echten Teil nachgemessen werden.
"""

import os

import FreeCAD as App
import Part

P = dict(
    # --- Wandstärken und Spiel ---
    wall=2.0,            # Wandstärke Unterteil
    lid=2.0,             # Deckelstärke
    lip=1.0,             # Lippe vor dem Stecker (kostet Einstecktiefe! siehe README)
    clr=0.2,             # Spiel für Passungen

    # --- Außenmaße relativ zur Buchsenmitte (X) bzw. Sockel-Oberkante (Z) ---
    x_min=-18.0,         # vordere Außenkante   (Abstand zum Schalter beachten, GESCHÄTZT)
    x_max=30.0,          # hintere Außenkante   (Hinterkante Drucker ca. +55, GESCHÄTZT)
    z_min=-80.0,         # Unterkante
    depth=24.0,          # Gesamttiefe inkl. Deckel
    edge_r=1.5,          # Kantenrundung außen (0 = keine)

    # --- Buchse am Drucker ---
    socket_z=-17.0,      # Buchsenmitte unter der Sockel-Oberkante (GESCHÄTZT aus Foto)

    # --- USB-A-Stecker, 90° gewinkelt, Kabel nach unten (Standardwerte, GESCHÄTZT) ---
    shell_w=12.0,        # Metallhülse Breite
    shell_h=4.5,         # Metallhülse Höhe
    shell_len=12.0,      # Metallhülse Länge (steckt in der Buchse)
    block_w=16.0,        # Umspritzung Breite (X)
    block_l=20.0,        # Umspritzung Länge in Kabelrichtung (Z)
    block_t=9.0,         # Umspritzung Dicke (Y)
    block_above=6.0,     # Umspritzung oberhalb der Hülsenmitte

    # --- Raspberry Pi Zero 2 W (65 × 30 mm, Löcher 58 × 23 mm, M2.5) ---
    pi_x0=-15.0,         # vordere Platinenkante (Anschlussseite zeigt nach hinten, +X)
    pi_z_top=-7.5,       # obere Platinenkante (SD-Karte unten)
    pi_w=30.0,
    pi_l=65.0,
    pi_t=1.6,            # Platinendicke laut STEP-Modell
    # vereinfachtes STEP-Modell des Pi (neben diesem Skript); fehlt es, wird ein Quader gezeichnet
    pi_step="Raspberry Pi Zero 2 W (vereinfacht).step",
    pi_y=13.0,           # Platinenunterseite über der Druckerwand
    hole_inset=3.5,
    standoff_d=5.0,
    standoff_hole=2.2,   # Vorbohrung für M2.5 selbstschneidend

    # --- Klemme für den Stecker ---
    post_d=5.0,
    post_hole=1.8,       # Vorbohrung für M2 selbstschneidend
    clamp_t=2.0,

    # --- Deckelschrauben ---
    boss_d=5.0,
    boss_hole=1.8,       # Vorbohrung für M2 selbstschneidend
    screw_hole=2.4,      # Durchgang M2
    screw_head=4.2,      # Senkung für Schraubenkopf
    screw_head_depth=1.0,

    # --- RP-SMA-Einbaubuchse (1/4"-36 UNS, Standardwerte, GESCHÄTZT) ---
    sma_x=18.0,
    sma_y=12.0,
    sma_hole=6.5,
    sma_flat=5.9,        # Maß Abflachung bis gegenüberliegender Rand (0 = rund)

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
    off = p["wall"] + p["boss_d"] / 2
    return [(x, z) for x in (p["x_min"] + off, p["x_max"] - off) for z in (-off, p["z_min"] + off)]


def block_box(p):
    """Lage der Stecker-Umspritzung: (x0, x1, z0, z1)."""
    top = p["socket_z"] + p["block_above"]
    return (-p["block_w"] / 2, p["block_w"] / 2, top - p["block_l"], top)


def post_positions(p):
    bx0, bx1, bz0, bz1 = block_box(p)
    zc = (bz0 + bz1) / 2
    off = p["block_w"] / 2 + p["clr"] + p["post_d"] / 2 + 0.2
    return [(-off, zc), (off, zc)]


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

    bx0, bx1, bz0, bz1 = block_box(p)
    block_y1 = p["lip"] + p["block_t"]
    adds = []

    # Käfig um die Umspritzung (links, rechts, oben; unten offen für das Kabel)
    cw = 1.6
    adds.append(box(bx0 - c - cw, bx0 - c, w, block_y1, bz0 - c, bz1 + c + cw))
    adds.append(box(bx1 + c, bx1 + c + cw, w, block_y1, bz0 - c, bz1 + c + cw))
    adds.append(box(bx0 - c - cw, bx1 + c + cw, w, block_y1, bz1 + c, bz1 + c + cw))
    # Säulen für die Klemme
    for x, z in post_positions(p):
        adds.append(cyl_y(x, z, p["post_d"], w, block_y1))
    # Abstandshalter für den Pi
    for x, z in pi_holes(p):
        adds.append(cyl_y(x, z, p["standoff_d"], w, p["pi_y"]))
    # Dome für die Deckelschrauben
    for x, z in boss_positions(p):
        adds.append(cyl_y(x, z, p["boss_d"], w, y_top))

    part = fuse([shell] + adds)

    cuts = []
    # Tasche für die Umspritzung in der Rückwand (bis auf die Lippe)
    cuts.append(box(bx0 - c, bx1 + c, p["lip"], w + 0.01, bz0 - c, bz1 + c))
    # Öffnung für die Metallhülse durch die Lippe
    sz = p["socket_z"]
    cuts.append(box(-p["shell_w"] / 2 - c, p["shell_w"] / 2 + c, -1, p["lip"] + 0.01,
                    sz - p["shell_h"] / 2 - c, sz + p["shell_h"] / 2 + c))
    # Bohrungen
    for x, z in post_positions(p):
        cuts.append(cyl_y(x, z, p["post_hole"], w, block_y1 + 1))
    for x, z in pi_holes(p):
        cuts.append(cyl_y(x, z, p["standoff_hole"], w, p["pi_y"] + 1))
    for x, z in boss_positions(p):
        cuts.append(cyl_y(x, z, p["boss_hole"], w, y_top + 1))
    # RP-SMA-Buchse in der Oberseite (D-Loch)
    hole = cyl_z(p["sma_x"], p["sma_y"], p["sma_hole"], -w - 1, 1)
    if p["sma_flat"] > 0:
        r = p["sma_hole"] / 2
        flat_x = p["sma_x"] - r + p["sma_flat"]
        hole = hole.common(box(p["sma_x"] - r - 1, flat_x, p["sma_y"] - r - 1, p["sma_y"] + r + 1, -w - 2, 2))
    cuts.append(hole)
    # Schlitz für die SD-Karte in der Unterseite
    xc = p["pi_x0"] + p["pi_w"] / 2
    cuts.append(box(xc - p["sd_slot_w"] / 2, xc + p["sd_slot_w"] / 2, p["pi_y"] - 3, p["pi_y"] + p["pi_t"] + 4,
                    p["z_min"] - 1, p["z_min"] + w + 1))

    for cut in cuts:
        part = part.cut(cut)
    return part.removeSplitter()


def make_klemme(p):
    bx0, bx1, bz0, bz1 = block_box(p)
    y0 = p["lip"] + p["block_t"]
    posts = post_positions(p)
    zc = posts[0][1]
    half = abs(posts[0][0]) + p["post_d"] / 2
    plate = box(-half, half, y0, y0 + p["clamp_t"], zc - 5, zc + 5)
    for x, z in posts:
        plate = plate.cut(cyl_y(x, z, p["screw_hole"], y0 - 1, y0 + p["clamp_t"] + 1))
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
    for x, z in boss_positions(p):
        part = part.cut(cyl_y(x, z, p["screw_hole"], y0 - 4, p["depth"] + 1))
        part = part.cut(cyl_y(x, z, p["screw_head"], p["depth"] - p["screw_head_depth"], p["depth"] + 1))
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


def make_dummies(p):
    """Platzhalter zur Kontrolle (werden nicht exportiert)."""
    d = {}
    d["Drucker_Wand"] = box(-70, 60, -3, 0, -90, 0)
    d["Drucker_Schalter"] = box(-36 - 7.5, -36 + 7.5, -1, 0.5, p["socket_z"] - 6, p["socket_z"] + 6)
    d["Pi_Zero_2W"] = pi_model(p)
    bx0, bx1, bz0, bz1 = block_box(p)
    sz = p["socket_z"]
    plug = box(bx0, bx1, p["lip"], p["lip"] + p["block_t"], bz0, bz1)
    plug = plug.fuse(box(-p["shell_w"] / 2, p["shell_w"] / 2, p["lip"] - p["shell_len"], p["lip"],
                         sz - p["shell_h"] / 2, sz + p["shell_h"] / 2))
    d["USB_A_Winkelstecker"] = plug
    port_z = p["pi_z_top"] - p["pi_l"] + 41.4   # Micro-USB-Datenbuchse, 41,4 mm vom SD-Ende
    x_edge = p["pi_x0"] + p["pi_w"]
    d["MicroUSB_Winkelstecker"] = box(x_edge - 1, x_edge + 11, p["pi_y"] - 2, p["pi_y"] + 6, port_z - 5.5, port_z + 5.5)
    sma = cyl_z(p["sma_x"], p["sma_y"], 6.35, -p["wall"] - 4, 8)
    sma = sma.fuse(cyl_z(p["sma_x"], p["sma_y"], 9.2, -p["wall"] - 2.5, -p["wall"]))
    d["RP_SMA_Buchse"] = sma
    d["Antenne"] = cyl_z(p["sma_x"], p["sma_y"], 10, 8, 108)
    y0 = p["depth"] - p["lid"]
    for name, z in zip(("LED_rot", "LED_gelb", "LED_gruen"), p["led_z"]):
        led = cyl_y(p["led_x"], z, 3.0, y0, y0 + 4.3)          # Körper mit Kuppel (vereinfacht)
        led = led.fuse(cyl_y(p["led_x"], z, 3.8, y0 - 1.0, y0))  # Kragen
        d[name] = led
    return d


DUMMY_COLORS = {
    "Pi_Zero_2W": (0.1, 0.5, 0.25),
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
            if name.startswith("LED"):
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
