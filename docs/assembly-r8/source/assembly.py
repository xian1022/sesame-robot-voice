"""Build and test the voice assembly. Argument: work folder with asm/, amp/, new/."""

from pathlib import Path
import sys, itertools, json
import numpy as np
import trimesh as t
from voice_pod import (
    to_trimesh,
    from_trimesh,
    REPO,
    union,
    cyl_y,
    cyl_x,
    box,
    C,
    X_B1,
    Y_BB,
    Y_BT,
    Y_LB,
    Y_LT,
    Y_FLOOR,
    ROOF_Y,
    PAD_H,
    MIC_X,
    BUTTON_X,
    OVER_BOARD,
    X_B0,
    S3_LEN,
    SCREWS,
    LID_FIX,
    CLIP_SCREW_DZ,
    SPK_CH,
    PORT_W,
    PORT_P,
    SHIFT,
    AMP_H,
    X_BAR,
    PORTS,
    NOSE_PORTS,
    PORT_H,
)

work = Path(sys.argv[1])
folder = Path(__file__).parent / "models"
folder.mkdir(exist_ok=True)
scene = t.Scene()
solids = {}
catalog = {}
colors = ["#dfe6e8", "#33465a", "#33846d", "#df9b48", "#ba514d", "#6986bf", "#865892"]


def add(name, obj, col=2, source="envelope", show=True):
    mesh = obj if isinstance(obj, t.Trimesh) else to_trimesh(obj)
    if not isinstance(obj, t.Trimesh):
        solids[name] = obj
    mesh.visual.face_colors = t.visual.color.hex_to_rgba(colors[col])
    if show:
        scene.add_geometry(mesh, node_name=name, geom_name=name)
    catalog[name] = [source, mesh.bounds.round(3).tolist()]


def slab(x, y, w, h, d, z=0):
    return box(x, x + w, y, y + h, C + z - d / 2, C + z + d / 2)


def load(f):
    return t.load(f)


def ref(pattern):
    return load(next((work / "asm").glob(pattern)))


def hulls(mesh):
    return union(
        [
            from_trimesh(g if g.is_volume else g.convex_hull)
            for g in mesh.split(only_watertight=False)
            if len(g.faces) > 5 and np.min(g.extents) > 0.01
        ]
    )


def stl(f):
    return from_trimesh(load(f))


for i, f in enumerate(
    [
        "Battery-Frame",
        "Battery-Door",
        "Top-Cover-Voice",
        "Voice-Pod-Base",
        "Voice-Pod-Lid",
        "Voice-Pod-Button-Clip",
    ]
):
    file = work / "new" / (f + ".stl")
    add(f, stl(file), [1, 1, 0, 0, 5, 3][i], "STL")
for pat in ["SG*", "femur*", "foot*", "91*", "92*"]:
    for f in sorted((work / "asm").glob(pat + ".stl")):
        g = load(f)
        add(f.stem, g, 1 if pat.startswith(("S", "9")) else 0, "STEP")
        if pat.startswith(("S", "f", "foot")):
            solids[f.stem] = from_trimesh(g.convex_hull)
for name, pat in [
    ("OLED", "Display*"),
    ("KCD1", "KCD*"),
    ("S2", "S2*"),
    ("Battery", "145*"),
]:
    if name == "Battery":
        pack = union(
            [cyl_x(0.25, 50.25, 10, C + s * 7, 14) for s in [-1, 1]]
            + [slab(0.25, 3, 50, 14, 14)]
        )
        add("Battery", pack, 5)
        continue
    g = ref(pat)
    if name == "OLED":
        g.apply_translation([-0.57, -1.645, 0])
    if name == "KCD1":
        g.apply_translation([-0.283, 0.283, 0])
    add(name, g, 1 if name != "S2" else 2, "STEP")
    solids[name] = hulls(g)


def s3(length, width):
    x = X_B1 - length
    s = [slab(x, Y_BB, length, 1.6, width), slab(x, Y_BT, 25.5, 3.3, 18)]
    for sign in [-1, 1]:
        z = sign * 11.43
        s.append(slab(x + 1, Y_BB - 2.5, 54, 2.5, 2.54, z))
        for i in range(22):
            s.append(slab(x + 1.4 + i * 2.54, Y_BB - 8.5, 0.64, 12.6, 0.64, z))
        s.extend(
            [
                slab(X_B1 - 7.4, Y_BT, 8, 3.2, 9, sign * 6.5),
                slab(34.3 + SHIFT, Y_BT, 4, 2, 4, sign * 5),
            ]
        )
    return union(s)


add("S3", s3(62.74, 25.4))
add("Speaker", slab(-13.7 + SHIFT, Y_FLOOR + 1, 40, 9.5, 20), 1)
add(
    "Seal",
    slab(-13.7 + SHIFT, Y_FLOOR, 40, 1, 20)
    - slab(-12.3 + SHIFT, Y_FLOOR - 0.1, 37.2, 1.2, 17.2),
    3,
)
ay = ROOF_Y + AMP_H
add("AmpTape", slab(32 + SHIFT, ay, 17.6, 0.4, 19), 3)
add(
    "MAX98357",
    slab(31.7 + SHIFT, ay + 0.4, 18.2, 1.6, 20) + slab(32.8 + SHIFT, ay + 2, 16, 6, 16),
    6,
)
# Downloaded board (without headers or terminal block) as visual cross-check only.
amp = t.util.concatenate(
    [
        load(f)
        for f in (work / "amp").glob("*.stl")
        if not f.name.startswith(("Header", "PCB_Terminal"))
    ]
)
assert np.all(amp.extents < [18.21, 7.61, 20.01])
catalog["MAX-reference"] = [
    "besi STEP, terminal and header excluded",
    amp.extents.round(3).tolist(),
]
y = Y_LB
add("Mic", cyl_y(MIC_X, C, y - 3.4, y - 0.2, 14) - cyl_y(MIC_X, C, y - 1, y, 1.2), 2)
add(
    "MicFoam",
    cyl_y(MIC_X, C, y - 0.2, y + 0.8, 12) - cyl_y(MIC_X, C, y - 1, y + 1, 3.5),
    3,
)
add("DustMesh", cyl_y(MIC_X, C, y + 0.8, y + 1.05, 6.8), 1)
add(
    "Stop",
    union(
        [slab(BUTTON_X - 3, y, 6, 3.5, 6), cyl_y(BUTTON_X, C, y + 3.5, y + 7, 3.5)]
        + [
            slab(BUTTON_X + dx - 0.32, y - 3.5, 0.64, 3.6, 0.45, z)
            for dx in (-2.25, 2.25)
            for z in (-2.9, 2.9)
        ]
    ),
    4,
)
add("HoldDown", slab(-5 + SHIFT, Y_BT + 3.3, 3, OVER_BOARD - 3.3, 12), 3)
add("FrontFoam", slab(X_B0, Y_BB, S3_LEN - 62.74, 1.6, 15), 3)
for i, (x, z) in enumerate(SCREWS):
    add(
        "Mount" + str(i),
        cyl_y(x, z, 52.98, 54.34, 3.8) + cyl_y(x, z, 54.34, 59.34, 1.7),
        1,
    )
for i, (x, z) in enumerate(LID_FIX):
    add(
        "LidBolt" + str(i),
        cyl_y(x, z, Y_LT, Y_LT + 1.45, 3.8) + cyl_y(x, z, Y_LT - 5, Y_LT, 1.7),
        1,
    )
for i, sign in enumerate([-1, 1]):
    z = C + sign * CLIP_SCREW_DZ
    add(
        "ClipBolt" + str(i),
        cyl_y(BUTTON_X, z, y - 3.2, y - 1.8, 3.8)
        + cyl_y(BUTTON_X, z, y - 1.8, y + 3.2, 1.7),
        1,
    )
    add("Power" + str(i), cyl_y(X_BAR, C + sign * 1.6, 51, 65, 1.6), 4 if i else 1)
    add("AudioBus" + str(i), slab(-6 + SHIFT, 69.3, 36, 1, 1.5, sign * 7.35), 3)
    add("LidBus" + str(i), slab(-5 + SHIFT, 77.1, 32, 1.35, 2.6, sign * 10.4), 3)
add("LM2596", slab(-3.5, 31.35, 53, 1.6, 26) + slab(-0.5, 32.95, 44, 10, 23), 2)
add("MP1584", slab(22, 43.4, 22, 5, 17), 5)
for i, z in enumerate([-5.35, 5.35]):
    add("Cap" + str(i), cyl_x(2, 19.5, 47.72, C + z, 8.5), 1)
    add("SS34-" + str(i), slab(21, 49, 6, 2.5, 4, z), 1)
    add("Divider" + str(i), slab(31, 26, 5, 1.8, 2, z), 3)
add("PH2", slab(23, 49, 12, 3.6, 6), 0)
add("SM2", slab(10, -10.55, 28, 8.0, 9, -5.4), 1)
import carrier

carrier.build(add, work)
add("Balance3", slab(36, -9.8, 12, 6, 10, 6.0), 0)
add("Connector-Tray", carrier.belly(), 1, "STL")
carrier.battery_wires(add)
for k, g in [
    ("M2x5", cyl_y(0, 0, 0, 5, 2) + cyl_y(0, 0, 5, 6.4, 3.8)),
    ("M2_5x5", cyl_y(0, 0, 0, 5, 2.5) + cyl_y(0, 0, 5, 6.5, 4.5)),
    ("USBplug", slab(0, 0, 14, 7, 12)),
    ("HeatShrink", cyl_x(0, 10, 0, 0, 3) - cyl_x(-1, 11, 0, 0, 2)),
    ("ZipTie", slab(0, 0, 80, 1, 2.5)),
    ("Breadboard400", slab(0, 0, 83, 9, 55)),
    ("Dupont", slab(0, 0, 14, 2.54, 2.54)),
    ("Charger", slab(0, 0, 65, 25, 40)),
]:
    to_trimesh(g).export(folder / (k + ".stl"))
    catalog[k] = ["bench / size reference only", g.bounding_box()]
scene.apply_transform(np.diag([0.001, 0.001, 0.001, 1]))
scene.export(folder / "Sesame.glb")
sub = t.Scene()
for k in list(catalog):
    if k in scene.geometry and (
        catalog[k][0] == "envelope"
        or k in ("OLED", "KCD1", "Battery", "S2")
        or k.startswith("SG90")
    ):
        sub.add_geometry(scene.geometry[k], geom_name=k, node_name=k)
sub.apply_transform(np.diag([0.001, 0.001, 0.001, 1]))
sub.export(folder / "Electronics.glb")
(folder / "catalog.json").write_text(json.dumps(catalog, indent=1))
old = {k for k in solids if catalog[k][0] == "STEP"}


def overlap(a, b):
    if np.any(
        np.maximum(a.bounding_box()[:3], b.bounding_box()[:3])
        >= np.minimum(a.bounding_box()[3:], b.bounding_box()[3:])
    ):
        return 0
    return (a ^ b).volume()


errors = []


def check(name, vol):
    print(name, round(vol, 5))
    if vol > 0.001:
        errors.append(name)


original_frame = stl(Path(REPO) / "hardware/printing/stl/Internal-Frame-v121.stl")
count = 0
for i, j in itertools.combinations(solids, 2):
    if {i, j} <= old:
        continue
    count += 1
    vol = overlap(solids[i], solids[j])
    if i == "Battery-Frame" and j in old and vol > 0.001:
        prior = overlap(original_frame, solids[j])
        print("existing STEP proxy contact", j, round(prior, 4), round(vol, 4))
        # Fail on any NEW contact, including displaced volumes.
        vol = ((solids[i] ^ solids[j]) - original_frame).volume()
    if j == "KCD1" and i == "Top-Cover-Voice":
        # Relaxed rocker spring wings intentionally protrude beyond the lands.
        tabs = solids[i] ^ solids[j]
        print("relaxed KCD1 contact", round(vol, 4))
        keepouts = union(
            [
                box(74.6, 77.2, -10.5, -4.9, -7.85, -7.19),
                box(74.6, 77.2, -10.5, -4.9, 11.96, 12.6),
            ]
        ).rotate([0, 0, 45])
        vol = (tabs - keepouts).volume()
    if vol > 0.001:
        errors.append(i + " vs " + j)
    if vol > 0.001:
        print(
            "overlap",
            i,
            j,
            round(vol, 4),
            np.round((solids[i] ^ solids[j]).bounding_box(), 2),
        )
print("static pairs", count)
# Connect outside the shell, then lower the two wired boards into the bonded carrier.
frame = solids["Battery-Frame"]
seat = solids["Servo-Carrier"]
area = overlap(frame, solids["Carrier-Tape"].translate([0, -0.06, 0])) / 0.057756
print("bond footprint mm2", round(area, 2))
assert area > 54
harness = list(scene.geometry)[97:165]
assert len(harness) == 68 and sum(k.endswith("-Plug") for k in harness) == 8
check(
    "bench: insert separately into open seats",
    max(
        overlap(solids[k].translate([0, h, 0]), obj)
        for obj in (frame, seat, solids["Lower-Shoe"], solids["Connector-Tray"])
        for h in np.arange(0, 6.21, 0.2)
        for k in harness
        if (
            k.startswith("L")
            == (obj in (solids["Lower-Shoe"], solids["Connector-Tray"]))
        )
    ),
)
check(
    "plug insertion on bench",
    max(
        overlap(solids[k].translate([x, 0, 0]), solids[j])
        for k in harness
        if k.endswith("-Plug")
        for x in np.arange(0, 6.21, 0.2)
        for j in harness
        if j != k and "-Lead-" not in j
    ),
)
base = solids["Voice-Pod-Base"]
lid = solids["Voice-Pod-Lid"]
stationary = union(
    [
        base,
        solids["Speaker"],
        solids["MAX98357"],
        solids["Power0"],
        solids["Power1"],
        solids["AudioBus0"],
        solids["AudioBus1"],
    ]
)
for length, width in [(62.5, 26), (62.74, 25.4), (64, 26), (64.5, 26)]:
    board = s3(length, width)
    check(
        "S3 vertical " + str(length),
        max(
            overlap(stationary, board.translate([0, h, 0]))
            for h in np.linspace(0, 16, 81)
        ),
    )
for name, dx, dy in [("Speaker", 3.6, 2), ("MAX98357", -2, 1)]:
    obj = solids[name]
    path = (
        [(dx, h) for h in np.linspace(24, dy, 111)]
        + [(x, dy) for x in np.linspace(dx, 0, 41)]
        + [(0, h) for h in np.linspace(dy, 0, 21)]
    )
    check(
        name + " insertion",
        max(overlap(base, obj.translate([x, h, 0])) for x, h in path),
    )
moving = union(
    [lid, solids["Voice-Pod-Button-Clip"]]
    + [
        solids[k]
        for k in (
            "Mic",
            "MicFoam",
            "DustMesh",
            "Stop",
            "ClipBolt0",
            "ClipBolt1",
            "LidBus0",
            "LidBus1",
            "HoldDown",
        )
    ]
)
check(
    "lid assembly",
    max(
        overlap(moving.translate([0, h, 0]), base + solids["S3"])
        for h in np.linspace(0, 15, 76)
    ),
)
for sign in [-1, 1]:
    check(
        "key access " + str(sign),
        overlap(moving, cyl_y(36.3 + SHIFT, C + sign * 5, Y_BT + 2, 90, 6)),
    )
    check(
        "USB plug neck " + str(sign),
        overlap(base + lid, slab(51 + SHIFT, Y_BT - 0.65, 4, 4.6, 10, sign * 6.5)),
    )
check("mic port", overlap(lid, cyl_y(MIC_X, C, Y_LB, Y_LT + 1, 1.9)))
for x in PORTS:
    check(
        "side duct " + str(x),
        overlap(
            base + solids["Top-Cover-Voice"],
            slab(x + 0.05, ROOF_Y + 0.05, PORT_W - 0.1, PORT_H - 0.1, 33),
        ),
    )
for z in NOSE_PORTS:
    check(
        "nose duct " + str(z),
        overlap(
            base,
            box(
                -11,
                SPK_CH[0] + 0.95,
                ROOF_Y + 0.05,
                ROOF_Y + PORT_H - 0.05,
                z - 0.9,
                z + 0.9,
            ),
        ),
    )
# Horizontal clearance for approaching the two ends from behind.
for x, y in [(58.6, 54.8), (65, 49)]:
    check("rocker access " + str(x), overlap(base, cyl_x(x, 82, y, C, 10)))
    tool = cyl_x(0, 22, 0, C, 9).rotate([0, 0, 45]).translate([x, y, 0])
    check("45 degree rocker probe " + str(x), overlap(base, tool))
for x, z in LID_FIX:
    check("driver access " + str((x, z)), overlap(lid, cyl_y(x, z, Y_LT + 0.02, 99, 5)))
# Distinct from R4, the battery and door are tested against the original frame.
pack = solids["Battery"]
door = solids["Battery-Door"]
check(
    "battery insertion",
    max(overlap(pack.translate([0, -h, 0]), frame) for h in np.arange(0, 12, 0.25)),
)
check(
    "door closure",
    max(overlap(door.translate([0, -h, 0]), pack) for h in np.arange(0, 9, 0.25)),
)
for axis in range(3):
    for sign in (-1, 1):
        d = [0, 0, 0]
        for step in range(1, 31):
            d[axis] = sign * 0.05 * step
            if max(overlap(pack.translate(d), k) for k in (frame, door)) > 0.001:
                break
        print("battery offset tested", axis, sign, round((step - 1) * 0.05, 2))
for key in harness:
    if not key.endswith("-Plug"):
        continue
    x, y, z, x1, y1, z1 = solids[key].bounding_box()
    # 2.80 wide, 7.96 tall, lateral mounting uncertainty 0.10 per side.
    gauge = box(x, x1, y - 0.30, y1 + 0.30, z - 0.25, z1 + 0.25)
    check(
        "plug gauge " + key,
        max(
            overlap(gauge, solids[k])
            for k in (
                "Servo-Carrier",
                "Lower-Shoe",
                "Connector-Tray",
                "Battery-Frame",
                "Top-Cover-Voice",
                "LM2596",
                "SM2",
                "Balance3",
            )
        ),
    )
for name, x, dx, z, width in [
    ("right", 0.5, 50, -11.8, 2),
    ("centre", 5, 13, 8.98, 1.6),
    ("rear", 36, 12, 12.55, 1.8),
]:
    contact = overlap(door, slab(x, -1.01, dx, 0.06, width, z)) / 0.05
    print("tray adhesive land", name, round(contact, 2))
    assert contact > 10
if errors:
    raise RuntimeError(errors)
print("PASS for modeled dimensions and stated spring exception")
