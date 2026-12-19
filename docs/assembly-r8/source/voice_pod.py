"""Sesame voice pod: parametric generator.

Builds printable parts in the robot's assembly coordinates (the same frame as
hardware/printing/stl: X = front(-) -> rear(+), Y = up, Z = side):

  Voice-Pod-Base.stl        box that sits on the top-cover roof
  Voice-Pod-Lid.stl         lid with ears, stop-button boss and BOOT window
  Top-Cover-Voice.stl       Top-Cover-No-Ears-v100 + 4 screw holes, wire slot and rocker trim

R8 retains the original ears and relocates the enclosure rearward.
The rear ramp leaves space for the power rocker on the sloped panel.

Holds (see README.md):
  ESP32-S3 N16R8 DevKitC-1 style board (<= 64 x 26 mm), antenna front, USB rear
  INMP441 mic module (<= 14 mm, round or square) under the lid, port facing up
  4020 cavity speaker (<= 40 x 20 x 9.5 mm), lower bay front, firing down
  MAX98357A breakout (<= 18.2 x 20 mm), lower bay rear
  6x6 mm tact switch (stop button) in a boss on the lid

Requires: pip install trimesh manifold3d numpy
Run:      python voice_pod.py [output_dir]
"""

import os
import sys

import manifold3d as m3
import numpy as np
import trimesh

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
TOP_COVERS = os.path.join(REPO, "hardware", "printing", "stl", "top-covers")
COVER_SRC = os.path.join(TOP_COVERS, "Top-Cover-No-Ears-v100.stl")
EARS_SRC = os.path.join(TOP_COVERS, "Top-Cover-Enclosed-v117.stl")

# ---------------------------------------------------------------- parameters
# Measured from the v100/v117 top covers (assembly coordinates, mm).
ROOF_Y = 55.65  # flat roof top surface (measured 55.62)
ROOF_X = (-3.0, 53.0)  # flat roof extent in X
C = 2.35  # roof centre line in Z (cover is not centred on Z=0)
SHIFT = 7.0
X_REAR = 52.0 + SHIFT  # sloped underside clears the rocker

# Part envelopes (measure yours; edit and re-run if they differ).
S3_LEN, S3_W = 64.8, 27.6
S3_T = 1.6
UNDER_BOARD = 13.6
OVER_BOARD = 7.8
MIC_W = 14.8
MIC_STACK = 1.0 + 3.2  # foam gasket + module incl. mic, hanging below the recess
FRONT_ZONE = 1.5  # front wall to PCB stop
SPK_X, SPK_Z = (
    40.8,
    20.6,
)  # 4020 cavity speaker pocket (40 x 20 box type, +0.4 / +0.3 slack)
MAX_X, MAX_Z = 18.6, 20.4  # MAX98357A pocket (board <= 18.2 x 20)

# Shell.
FLOOR = 3.0
WALL_END = 1.6  # front / rear walls
WALL_SIDE = 2.2
LID_T = 2.2
CH_V = 2.5  # vertical edge chamfer
CH_H = 1.2  # top edge chamfer
CH_B = 2.5  # bottom edge chamfer: bottom face ~ roof width
WEDGE_BACK = 1.65  # front-bottom wedge: bottom edge sits this far ahead of the board
WEDGE_TOP = 8.35  # ...and the wedge reaches this height above the roof

# Screws: M2 x 5 self-tapping, from inside the top cover up into the pod floor.
# FDM holes print ~0.1-0.2 mm small, so the drawn sizes are a little over nominal.
PILOT = 1.75  # M2 self-tapping pilot (guides: 1.6-1.9 in PLA)
CLEAR = 2.5  # M2 clearance
COVER_CLEAR = 2.8  # cover holes: lets the 4-screw pattern of two prints line up
PAD_D = 4.4  # >= 1.3 mm of plastic around a pilot
PAD_H = 4.9
USB_WALL = 1.0  # rear wall thickness left around the USB opening
SCREW_DZ = 7.0  # |dz| <= 7: the cover's inner roof is flat only at C-10.3..C+10.6

# ---------------------------------------------------------------- derived
X1 = X_REAR
X_B1 = X1 - WALL_END  # board rear edge / rear wall inner face
X_B0 = X_B1 - S3_LEN  # board front edge
X_F = X_B0 - FRONT_ZONE  # front wall inner face
X0 = X_F - WALL_END  # pod front face (top)
X_BOT = X_B0 - WEDGE_BACK  # pod front-bottom edge (face wedge, keeps the OLED visible)

IZ = S3_W / 2  # interior half width
Z0, Z1 = C - IZ - WALL_SIDE, C + IZ + WALL_SIDE

Y_FLOOR = ROOF_Y + FLOOR
Y_BB = Y_FLOOR + UNDER_BOARD  # board bottom
Y_BT = Y_BB + S3_T  # board top
Y_LB = Y_BT + OVER_BOARD  # lid bottom
Y_LT = Y_LB + LID_T  # lid top = pod top

X_SPK0 = X_B0 + 0.3
X_SPK1 = X_SPK0 + SPK_X
X_BAR = X_SPK1 + 1.1 + PAD_D / 2  # crossbar screw row (not tangent to the fence)
X_MAX1 = X_B1 - 0.3
X_MAX0 = X_MAX1 - MAX_X
# Both screw rows land on the flat roof, clear of the rocker.
AMP_H = 7.8
SCREWS = [(x, C + sign * SCREW_DZ) for x in (X_BAR, X_MAX0 + 5.0) for sign in (-1, 1)]
AMP_REST = [(X_MAX1 - 4.0, C + sign * SCREW_DZ) for sign in (-1, 1)]
WIRE_SLOT = (X_BAR - 1.7, X_BAR + 1.7, C - 3.8, C + 3.8)
# The roof now extends under the speaker. The channels open at both sides.
SPK_FOAM = 1.0  # foam gasket under the speaker rim
SPK_RIM = 1.7
SPK_CAV = 1.35
PORT_W, PORT_P, PORT_H = 2.65, 3.8, 2.05
PORTS = [-2.8 + i * PORT_P for i in range(9)]
NOSE_PORTS = [C + q for q in (-6, -3, 0, 3, 6)]
SPK_CH = (
    X_SPK0 + SPK_RIM,
    X_SPK1 - SPK_RIM,
    C - SPK_Z / 2 + SPK_RIM,
    C + SPK_Z / 2 - SPK_RIM,
)

# Microphone acoustics (bottom-port INMP441 sealed to the lid with a foam ring).
# Port depth : diameter < 2 : 1 and a dust mesh over the port (Espressif guide).
MIC_PORT = 2.0  # through hole in the lid (1.1 mm above the mesh seat)
MESH_D, MESH_T = 7.0, 0.3  # pocket for an acoustic dust-mesh disc above the gasket

# Mic hangs over the radio shield with 1.1 mm nominal clearance.
MIC_X = 6.8 + SHIFT
BUTTON_X = 23.1 + SHIFT
WINDOW = (X_B1 - 18.5, X_B1 - 4.5)
BTN_POCKET = 6.6
BTN_HOLE = 4.3  # actuator (3.5 mm) hole
# Clip bar across Z under the switch; the switch legs point straight down
# at X +-2.25, beside the 3 mm bar. Screws at Z +- CLIP_SCREW_DZ.
CLIP = (3.0, 16.6, 1.8)
CLIP_PAD = 5.0  # bar widens to this X width where |dz| >= 4
CLIP_SCREW_DZ = 5.7
# Fits between printed parts.
RIM = IZ + 4.8
LID_FIX = [(x, C + sign * (IZ + 2.4)) for x in (X0 + 4.5, X1 - 5.5) for sign in (-1, 1)]


def box(x0, x1, y0, y1, z0, z1):
    return m3.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def cyl_y(x, z, y0, y1, d, seg=40):
    # manifold cylinders run along +Z; rotate so they run along +Y
    c = m3.Manifold.cylinder(y1 - y0, d / 2, d / 2, seg)
    return c.rotate([-90, 0, 0]).translate([x, y0, z])


def cyl_x(x0, x1, y, z, d, seg=40):
    c = m3.Manifold.cylinder(x1 - x0, d / 2, d / 2, seg)
    return c.rotate([0, 90, 0]).translate([x0, y, z])


def cone_y(x, z, y0, y1, d0, d1, seg=40):
    c = m3.Manifold.cylinder(y1 - y0, d0 / 2, d1 / 2, seg)
    return c.rotate([-90, 0, 0]).translate([x, y0, z])


def chamfer_box(x0, x1, y0, y1, z0, z1, cv=CH_V, cb=CH_B, ct=CH_H):
    """Box with chamfered vertical edges (cv) and bottom/top edges (cb/ct)."""
    ym0, ym1 = y0 + cb, y1 - ct
    a = box(x0, x1, ym0, ym1, z0 + cv, z1 - cv)
    b = box(x0 + cv, x1 - cv, ym0, ym1, z0, z1)
    lo = box(x0 + cb, x1 - cb, y0, ym0 + 0.01, z0 + cv, z1 - cv)
    lo = m3.Manifold.batch_hull(
        [lo, box(x0 + cv, x1 - cv, y0, ym0 + 0.01, z0 + cb, z1 - cb)]
    )
    hi = box(x0 + cv + ct, x1 - cv - ct, ym1 - 0.01, y1, z0 + cv + ct, z1 - cv - ct)
    return m3.Manifold.batch_hull([a, b, lo, hi])


def union(parts):
    return m3.Manifold.batch_boolean(parts, m3.OpType.Add)


def to_trimesh(man):
    mesh = man.to_mesh()
    return trimesh.Trimesh(
        vertices=np.asarray(mesh.vert_properties)[:, :3],
        faces=np.asarray(mesh.tri_verts),
        process=True,
    )


def from_trimesh(tm):
    mesh = m3.Mesh(
        vert_properties=np.asarray(tm.vertices, dtype=np.float32),
        tri_verts=np.asarray(tm.faces, dtype=np.uint32),
    )
    man = m3.Manifold(mesh)
    if man.status() != m3.Error.NoError:
        raise RuntimeError(f"mesh is not manifold: {man.status()}")
    return man


# ---------------------------------------------------------------- base
def build_base():
    # Unobstructed drop-in opening. A flared shoulder carries four pan heads.
    body = chamfer_box(X0, X1, ROOF_Y, Y_LB, Z0, Z1, ct=0)
    lip = m3.Manifold.batch_hull(
        [
            box(X0 + 2.5, X1 - 2.5, Y_LB - 8, Y_LB - 7.9, Z0, Z1),
            box(X0 + 2.5, X1 - 2.5, Y_LB - 5, Y_LB, C - RIM, C + RIM),
            box(X0, X1, Y_LB - 5, Y_LB, C - RIM + 3, C + RIM - 3),
        ]
    )
    wedge = front_wedge()
    body = (body + lip) - wedge
    cav = box(X_F, X_B1, Y_FLOOR, Y_LT + 1, C - IZ, C + IZ)
    cav -= front_wedge(offset=WALL_END)
    body -= cav

    solids = []
    # front shelf (full width ahead of the board) + ledges front and rear
    # under the board between the header rows only (|dz| < 9)
    solids.append(box(X_F - 0.1, X_B0, Y_BB - 1.2, Y_BB, C - IZ, C + IZ))
    solids.append(box(X_F - 0.1, X_B0, Y_BB - 0.2, Y_BB + 1.7, C - 8, C + 8))
    solids.append(
        m3.Manifold.batch_hull(
            [
                box(X_F - 0.1, X_F + 0.3, Y_BB - 4.7, Y_BB - 4.6, C - IZ, C + IZ),
                box(X_F - 0.1, X_B0, Y_BB - 1.3, Y_BB - 1, C - IZ, C + IZ),
            ]
        )
    )
    # front ledge long enough for the shortest board (62.5) pushed to the rear
    solids.append(
        box(X_B0 - 0.1, X_B1 - 62.5 + 1.5, Y_BB - 0.8, Y_BB, C - 8.5, C + 8.5)
    )
    solids.append(box(X_B1 - 1.5, X_B1 + 0.1, Y_BB - 0.8, Y_BB, C - 8.5, C + 8.5))
    fence_h = 2.5
    # speaker pocket: side fences + rear fence
    sz = SPK_Z / 2
    for zs in (-1, 1):
        za, zb = sorted((C + zs * sz, C + zs * (sz + 1.0)))
        solids.append(box(X_SPK0, X_SPK1, Y_FLOOR, Y_FLOOR + fence_h, za, zb))
    solids.append(
        box(X_SPK1, X_SPK1 + 1.0, Y_FLOOR, Y_FLOOR + fence_h, C - sz - 1, C + sz + 1)
    )
    # screw crossbar between speaker and amp
    solids.append(box(X_SPK1 + 1.0, X_MAX0, Y_FLOOR, Y_FLOOR + 1.0, C - IZ, C + IZ))
    # amp pocket: side fences
    mz = MAX_Z / 2
    for zs in (-1, 1):
        za, zb = sorted((C + zs * mz, C + zs * (mz + 1.0)))
        solids.append(box(X_MAX0, X_MAX1, Y_FLOOR, Y_FLOOR + fence_h, za, zb))
    # screw pads
    for x, z in SCREWS + AMP_REST:
        solids.append(
            cyl_y(x, z, ROOF_Y, ROOF_Y + (PAD_H if x == X_BAR else AMP_H), PAD_D)
        )
    body = body + union(solids)

    # Rear ramp with a parallel internal floor and a short bridge at the end.
    def ramp(x, y, rise=5.9):
        return m3.Manifold.batch_hull(
            [
                box(x, 64, 50, y, Z0 - 1, Z1 + 1),
                box(x + rise, 64, 50, y + rise, Z0 - 1, Z1 + 1),
            ]
        )

    body += ramp(48.6, ROOF_Y + 1.45) ^ box(
        48.6, X_B1 + 0.1, ROOF_Y, Y_BB, C - IZ, C + IZ
    )
    body = body - wedge - ramp(50.85, ROOF_Y - 0.001, 6.3)

    cuts = []
    # Open notch lets pre-soldered USB shells descend without a bridge.
    cuts.append(box(X_B1 - 0.2, X1 + 1, Y_BT - 1.4, Y_LT + 1, C - 12.4, C + 12.4))
    cuts.append(box(X_B1 + USB_WALL, X1 + 1, Y_BT - 2.7, Y_LT + 1, C - 13.2, C + 13.2))
    for x, z in LID_FIX:
        cuts.append(cyl_y(x, z, Y_LB - 4.4, Y_LB + 0.1, PILOT))
    for x, z in SCREWS:
        cuts.append(cyl_y(x, z, ROOF_Y - 1, ROOF_Y + PAD_H - 0.3, PILOT))
    # power wire slot
    x0, x1, z0, z1 = WIRE_SLOT
    cuts.append(box(x0, x1, ROOF_Y - 1, Y_FLOOR + 1.1, z0, z1))
    # speaker front chamber: recess in the floor inside the gasket seat
    cx0, cx1, cz0, cz1 = SPK_CH
    cuts.append(box(cx0, cx1, Y_FLOOR - SPK_CAV, Y_FLOOR + 0.1, cz0, cz1))
    for x in PORTS:
        cuts.append(box(x, x + PORT_W, ROOF_Y - 1, ROOF_Y + PORT_H, Z0 - 1, Z1 + 1))
    for z in NOSE_PORTS:
        cuts.append(
            box(
                X0 - 1, SPK_CH[0] + 1.1, ROOF_Y - 1, ROOF_Y + PORT_H, z - 0.95, z + 0.95
            )
        )
    # ventilation slots in the side walls (S3 / amplifier heat)
    for x in np.arange(X_SPK0 + 3.0, X_SPK1 - 2.0, 4.0):
        cuts.append(box(x, x + 1.6, Y_FLOOR + 2.0, Y_FLOOR + 8.0, Z0 - 1, Z1 + 1))
    for x in (41, 45, 49, 53):
        cuts.append(box(x, x + 1.6, Y_FLOOR + 3, Y_FLOOR + 9, Z0 - 1, Z1 + 1))
    return body - union(cuts)


def front_wedge(offset=0.0):
    """Prism removing the front-bottom corner (lets you see the OLED face from
    above). offset > 0 returns the same prism moved inwards (for the cavity)."""
    p0 = np.array([X_BOT, ROOF_Y])
    p1 = np.array([X0, ROOF_Y + WEDGE_TOP])
    d = p1 - p0
    n = np.array([-d[1], d[0]]) / np.linalg.norm(d)  # points out (front/down)
    a, b = p0 - 2 * d, p1 + 2 * d
    far = n * 40.0
    poly = np.array(
        [a - n * offset, b - n * offset, b + far, a + far], dtype=np.float64
    )
    x, y = poly[:, 0], poly[:, 1]
    if np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)) < 0:  # make it CCW
        poly = poly[::-1].copy()
    cs = m3.CrossSection([poly])
    return m3.Manifold.extrude(cs, Z1 - Z0 + 4).translate([0, 0, Z0 - 2])


# ---------------------------------------------------------------- lid
def ears():
    """The Enclosed-v117 ears (incl. colour inlays), cut off at the roof."""
    src = from_trimesh(trimesh.load(EARS_SRC))
    e = src ^ box(-6.0, 8.0, ROOF_Y - 0.02, 70.0, -20.0, 25.0)
    # sit them on the lid, behind the lid screws, same Z as on the original
    return e.translate([X_B0 + 4.4 - (-4.3), Y_LT - ROOF_Y, 0.0])


def build_lid():
    lid = chamfer_box(X0, X1, Y_LB, Y_LT, C - RIM, C + RIM, cv=3, cb=0.35, ct=0.65)
    lid += ears()
    boss_top = Y_LB + 3.5 + 1.0  # switch body (clip hangs below the lid) + top skin
    # square boss, a little longer towards the mic; stops 0.5 mm short of the BOOT window
    bx0, bx1 = BUTTON_X - 5.0, min(BUTTON_X + 5.3, WINDOW[0] - 0.5)
    lid += m3.Manifold.batch_hull(
        [
            box(bx0, bx1, Y_LT - 0.01, boss_top - 1.0, C - 8.6, C + 8.6),
            box(bx0 + 1.0, bx1 - 1.0, boss_top - 0.01, boss_top, C - 7.6, C + 7.6),
        ]
    )

    cuts = []
    # tact switch pocket from below and actuator hole
    h = BTN_POCKET / 2
    cuts.append(box(BUTTON_X - h, BUTTON_X + h, Y_LB - 1, boss_top - 1.0, C - h, C + h))
    cuts.append(cyl_y(BUTTON_X, C, boss_top - 1.5, boss_top + 1, BTN_HOLE))
    # two M2 pilots for the clip bar that holds the switch in from below
    for dz in (-CLIP_SCREW_DZ, CLIP_SCREW_DZ):
        cuts.append(cyl_y(BUTTON_X, C + dz, Y_LB - 1, Y_LB + 4.0, PILOT))
    # INMP441: locating recess (foam gasket ring goes here) + sound port
    m = MIC_W / 2
    cuts.append(box(MIC_X - m, MIC_X + m, Y_LB - 1, Y_LB + 0.8, C - m, C + m))
    cuts.append(
        cyl_y(MIC_X, C, Y_LB + 0.7, Y_LB + 0.8 + MESH_T, MESH_D)
    )  # dust mesh disc
    cuts.append(cyl_y(MIC_X, C, Y_LB, Y_LT + 1, MIC_PORT))
    cuts.append(cone_y(MIC_X, C, Y_LT - 0.4, Y_LT + 0.01, MIC_PORT, MIC_PORT + 0.8))
    # Paired access openings, keeping a central rib.
    for sign in (-1, 1):
        lo, hi = sorted((C + sign * 1.1, C + sign * 10.2))
        cuts.append(box(*WINDOW, Y_LB - 2, Y_LT + 1, lo, hi))
    for x, z in LID_FIX:
        cuts.append(cyl_y(x, z, Y_LB - 1, Y_LT + 6, CLEAR))
    return lid - union(cuts)


def build_button_clip():
    """Bar screwed under the switch; the switch legs point down beside it."""
    cx, cz, ct = CLIP
    y0 = Y_LB - ct
    plate = box(BUTTON_X - cx / 2, BUTTON_X + cx / 2, y0, Y_LB, C - cz / 2, C + cz / 2)
    for zs in (-1, 1):  # wider ends around the screws, clear of the legs (|dz| <= 3.5)
        za, zb = sorted((C + zs * 4.0, C + zs * cz / 2))
        plate += box(BUTTON_X - CLIP_PAD / 2, BUTTON_X + CLIP_PAD / 2, y0, Y_LB, za, zb)
    for dz in (-CLIP_SCREW_DZ, CLIP_SCREW_DZ):
        plate -= cyl_y(BUTTON_X, C + dz, y0 - 1, Y_LB + 1, CLEAR)
    return plate


# ---------------------------------------------------------------- cover
def build_cover():
    cover = from_trimesh(trimesh.load(COVER_SRC))
    cuts = [cyl_y(x, z, ROOF_Y - 6, ROOF_Y + 1, COVER_CLEAR) for (x, z) in SCREWS]
    x0, x1, z0, z1 = WIRE_SLOT
    cuts.append(box(x0, x1, ROOF_Y - 6, ROOF_Y + 1, z0, z1))
    # Centre the rocker in its sloped panel. Retain the spring catch lands.
    cuts.append(box(74.8, 78, -14.38, -0.98, -7.21, 11.98).rotate([0, 0, 45]))
    # Flare the bezel toward the viewer, retaining the display seat.
    curves = []
    for x, wide, top, low, radius in [
        (-0.65, 11.66, 6.57, -6.12, 0.48),
        (-2.1, 12.85, 7.94, -6.82, 1.18),
    ]:
        for z in (-wide + radius, wide - radius):
            for h in (low + radius, top - radius):
                curves.append(cyl_x(x - 0.01, x + 0.01, h, z, radius * 2))
    cuts.append(
        m3.Manifold.batch_hull(curves)
        .rotate([0, 0, -20])
        .translate([-6.61, 41.82, 2.36])
    )
    return cover - union(cuts)


def main():
    out = (
        sys.argv[1]
        if len(sys.argv) > 1
        else os.path.join(REPO, "hardware", "printing", "stl", "voice-pod")
    )
    os.makedirs(out, exist_ok=True)
    from carrier import carrier, door, belly, frame

    parts = {
        "Servo-Carrier.stl": carrier(),
        "Battery-Door.stl": door(),
        "Battery-Frame.stl": frame(),
        "Connector-Tray.stl": belly(),
        "Voice-Pod-Base.stl": build_base(),
        "Voice-Pod-Lid.stl": build_lid(),
        "Voice-Pod-Button-Clip.stl": build_button_clip(),
        "Top-Cover-Voice.stl": build_cover(),
    }
    for name, man in parts.items():
        tm = to_trimesh(man)
        tm.export(os.path.join(out, name))
        print(
            f"{name:24s} watertight={tm.is_watertight} vol={tm.volume:8.0f} mm3 "
            f"bounds={np.round(tm.bounds, 1).tolist()}"
        )
    print(f"pod   X {X0:.1f}..{X1:.1f}  Z {Z0:.2f}..{Z1:.2f}  Y {ROOF_Y}..{Y_LT:.1f}")
    print(
        f"board X {X_B0:.1f}..{X_B1:.1f}  Y {Y_BB:.1f}..{Y_BT:.1f}  lid Y {Y_LB:.1f}..{Y_LT:.1f}"
    )
    print(f"screws {[(round(x, 1), round(z, 2)) for x, z in SCREWS]}")


if __name__ == "__main__":
    main()
