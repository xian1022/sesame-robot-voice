"""Sesame voice pod: parametric generator.

Builds printable parts in the robot's assembly coordinates (the same frame as
hardware/printing/stl: X = front(-) -> rear(+), Y = up, Z = side):

  Voice-Pod-Base.stl        box that sits on the top-cover roof
  Voice-Pod-Lid.stl         lid with ears, stop-button boss and BOOT window
  Top-Cover-Voice.stl       Top-Cover-No-Ears-v100 + 4 screw holes + wire slot

Why No-Ears: the pod is longer than the flat roof. It overhangs the face like
a cap visor instead of the rear, because the power rocker switch sits on the
rear slope of the cover and must stay reachable. The ears move onto the lid.

Holds (see README.md):
  ESP32-S3 N16R8 DevKitC-1 style board (<= 64 x 26 mm), antenna front, USB rear
  INMP441 mic module (<= 14 mm, round or square) under the lid, port facing up
  4020 cavity speaker (<= 40.5 x 20.6 x 10 mm), lower bay front, firing down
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
ROOF_Y = 55.65       # flat roof top surface (measured 55.62)
ROOF_X = (-3.0, 53.0)  # flat roof extent in X
C = 2.35             # roof centre line in Z (cover is not centred on Z=0)
X_REAR = 52.0        # pod rear face; the rocker switch housing starts at X~55

# Part envelopes (measure yours; edit and re-run if they differ).
S3_LEN, S3_W = 64.5, 26.6       # S3 pocket (board 62.7-64 x 25.4-25.6)
S3_T = 1.6
UNDER_BOARD = 11.5              # floor -> board bottom (8.5 mm header pins; speaker <= 9.5 on 1 mm foam)
OVER_BOARD = 5.0                # board top -> lid underside (module 3.3 mm, mic 3.2 mm)
MIC_W = 14.4                    # INMP441 recess under the lid, port facing up
FRONT_ZONE = 3.4                # front wall -> board front edge (lid screw blocks)
SPK_X, SPK_Z = 40.5, 20.4       # 4020 cavity speaker pocket (40 x 20 box type)
MAX_X, MAX_Z = 18.2, 20.0       # MAX98357A pocket (17.8 x 19.3 board)

# Shell.
FLOOR = 2.0
WALL_END = 1.6        # front / rear walls
WALL_SIDE = 2.0
LID_T = 1.6
SPOILER = 1.4         # rear lip height above the lid
CH_V = 2.5            # vertical edge chamfer
CH_H = 1.2            # top edge chamfer
CH_B = 2.5            # bottom edge chamfer: bottom face ~ roof width
WEDGE_BACK = 1.9      # front-bottom wedge: bottom edge sits this far ahead of the board
WEDGE_TOP = 8.35      # ...and the wedge reaches this height above the roof

# Screws: M2 x 5 self-tapping, from inside the top cover up into the pod floor.
PILOT = 1.6
CLEAR = 2.4
PAD_D = 3.8
PAD_H = 4.5           # pad thickness incl. floor; M2x5 (3.7 mm past the 1.27 roof) leaves 0.8 mm skin
USB_WALL = 1.0        # rear wall thickness left around the USB opening
SCREW_DZ = 7.0       # |dz| <= 7: the cover's inner roof is flat only at C-10.3..C+10.6

# ---------------------------------------------------------------- derived
X1 = X_REAR
X_B1 = X1 - WALL_END              # board rear edge / rear wall inner face
X_B0 = X_B1 - S3_LEN              # board front edge
X_F = X_B0 - FRONT_ZONE           # front wall inner face
X0 = X_F - WALL_END               # pod front face (top)
X_BOT = X_B0 - WEDGE_BACK         # pod front-bottom edge (face wedge, keeps the OLED visible)

IZ = S3_W / 2                     # interior half width
Z0, Z1 = C - IZ - WALL_SIDE, C + IZ + WALL_SIDE

Y_FLOOR = ROOF_Y + FLOOR
Y_BB = Y_FLOOR + UNDER_BOARD      # board bottom
Y_BT = Y_BB + S3_T                # board top
Y_LB = Y_BT + OVER_BOARD          # lid bottom
Y_LT = Y_LB + LID_T               # lid top = pod top
LIP_X0 = X_B1 - 2.0               # rear lip overhang start

# lower bay, front -> rear: speaker | fence | screw crossbar | MAX98357A
X_SPK0 = X_B0 + 0.3
X_SPK1 = X_SPK0 + SPK_X
X_BAR = X_SPK1 + 1.1 + PAD_D / 2  # crossbar screw row (not tangent to the fence)
X_MAX1 = X_B1 - 0.3
X_MAX0 = X_MAX1 - MAX_X
# crossbar pair + a diagonal pair under the amp (the amp sits on its 4 pads)
SCREWS = [(X_BAR, C - SCREW_DZ), (X_BAR, C + SCREW_DZ),
          (X_MAX0 + 4.0, C - SCREW_DZ), (X_MAX1 - 4.0, C + SCREW_DZ)]
AMP_REST = [(X_MAX0 + 4.0, C + SCREW_DZ), (X_MAX1 - 4.0, C - SCREW_DZ)]  # pads, no screw
WIRE_SLOT = (X_BAR - 1.4, X_BAR + 1.4, C - 3.0, C + 3.0)   # x0,x1,z0,z1
SPK_GRILLE_X1 = ROOF_X[0] - 0.6   # floor grille only where there is air below

# Speaker acoustics. The 4020 box speaker fires down onto a foam gasket ring, so
# its front wave goes into a sealed front chamber and leaves the pod through
# the floor grille (under the visor) and side ports (grooves under the floor),
# never into the pod where the microphone is. Guides: grille 1-2 mm from the
# diaphragm, open area >= 20 % of the speaker (40-60 % for the grille itself).
SPK_FOAM = 1.0        # foam gasket under the speaker rim
SPK_RIM = 1.5         # gasket seat width around the front chamber
SPK_CAV = 1.0         # front chamber depth below the floor top (gap = SPK_CAV + SPK_FOAM)
GRILLE_W, GRILLE_P = 1.4, 2.6       # grille slots (along X) and pitch: 54 % open
PORT_W, PORT_P, PORT_H = 2.5, 4.0, 1.4   # side port grooves in the floor bottom (0.6 mm ceiling)
SPK_CH = (X_SPK0 + SPK_RIM, X_SPK1 - SPK_RIM, C - SPK_Z / 2 + SPK_RIM, C + SPK_Z / 2 - SPK_RIM)

# Microphone acoustics (bottom-port INMP441 sealed to the lid with a foam ring).
# Port depth : diameter < 2 : 1 and a dust mesh over the port (Espressif guide).
MIC_PORT = 2.0        # through hole in the lid (0.8 mm long after the recess)
MESH_D, MESH_T = 7.0, 0.3   # pocket for an acoustic dust-mesh disc above the gasket

MIC_X = X_B0 + 26.2 + MIC_W / 2   # behind the WROOM module, ahead of the button
BUTTON_X = X_B0 + 46.6
WINDOW = (X_B1 - 12.0, LIP_X0)    # BOOT / RST / LED window (Z: C +- 10)
BTN_POCKET = 6.1                  # 6x6 tact switch body
CLIP = (11.0, 4.0, 1.2)           # button clip plate: X, Z, thickness
LID_SCREW_X = (X_F + X_B0) / 2
LID_SCREW_DZ = IZ - 2.65
CLIP_SCREW_DX = 4.2


# ---------------------------------------------------------------- helpers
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
    lo = m3.Manifold.batch_hull([lo, box(x0 + cv, x1 - cv, y0, ym0 + 0.01, z0 + cb, z1 - cb)])
    hi = box(x0 + cv + ct, x1 - cv - ct, ym1 - 0.01, y1, z0 + cv + ct, z1 - cv - ct)
    return m3.Manifold.batch_hull([a, b, lo, hi])


def union(parts):
    return m3.Manifold.batch_boolean(parts, m3.OpType.Add)


def to_trimesh(man):
    mesh = man.to_mesh()
    return trimesh.Trimesh(vertices=np.asarray(mesh.vert_properties)[:, :3],
                           faces=np.asarray(mesh.tri_verts), process=True)


def from_trimesh(tm):
    mesh = m3.Mesh(vert_properties=np.asarray(tm.vertices, dtype=np.float32),
                   tri_verts=np.asarray(tm.faces, dtype=np.uint32))
    man = m3.Manifold(mesh)
    if man.status() != m3.Error.NoError:
        raise RuntimeError(f"mesh is not manifold: {man.status()}")
    return man


# ---------------------------------------------------------------- base
def build_base():
    body = chamfer_box(X0, X1, ROOF_Y, Y_LT, Z0, Z1)
    spoiler = chamfer_box(X0, X1, Y_LT - 1.0, Y_LT + SPOILER, Z0, Z1, cb=0.0, ct=0.8)
    spoiler = spoiler ^ box(LIP_X0 - 0.5, X1 + 1, Y_LT - 2, Y_LT + SPOILER + 1, Z0 - 1, Z1 + 1)
    body = body + spoiler
    wedge = front_wedge()
    body -= wedge

    # main cavity (open top) and the slot under the rear lip
    cav = box(X_F, LIP_X0, Y_FLOOR, Y_LT + SPOILER + 1, C - IZ, C + IZ)
    cav += box(LIP_X0 - 0.1, X_B1, Y_FLOOR, Y_LT + 0.3, C - IZ, C + IZ)
    cav -= front_wedge(offset=WALL_END)
    body -= cav

    solids = []
    # front corner blocks: lid screw bosses (upper part only, the wedge is below)
    for zs in (-1, 1):
        za, zb = sorted((C + zs * (IZ - 5.3), C + zs * IZ))
        solids.append(box(X_F - 0.1, X_B0, Y_BB - 6.0, Y_LB, za, zb))
    # front shelf (full width ahead of the board) + ledges front and rear
    # under the board between the header rows only (|dz| < 9)
    solids.append(box(X_F - 0.1, X_B0, Y_BB - 1.2, Y_BB, C - IZ, C + IZ))
    solids.append(box(X_B0 - 0.1, X_B0 + 1.5, Y_BB - 0.8, Y_BB, C - 8.5, C + 8.5))
    solids.append(box(X_B1 - 1.5, X_B1 + 0.1, Y_BB - 0.8, Y_BB, C - 8.5, C + 8.5))
    # lid ledges on the side walls (above the header pin stubs)
    for zs in (-1, 1):
        za, zb = sorted((C + zs * (IZ - 0.8), C + zs * (IZ + 0.1)))
        solids.append(box(X_B0, LIP_X0, Y_LB - 1.2, Y_LB, za, zb))
    fence_h = 2.5
    # speaker pocket: side fences + rear fence
    sz = SPK_Z / 2
    for zs in (-1, 1):
        za, zb = sorted((C + zs * sz, C + zs * (sz + 1.0)))
        solids.append(box(X_SPK0, X_SPK1, Y_FLOOR, Y_FLOOR + fence_h, za, zb))
    solids.append(box(X_SPK1, X_SPK1 + 1.0, Y_FLOOR, Y_FLOOR + fence_h, C - sz - 1, C + sz + 1))
    # screw crossbar between speaker and amp
    solids.append(box(X_SPK1 + 1.0, X_MAX0, Y_FLOOR, Y_FLOOR + 1.0, C - IZ, C + IZ))
    # amp pocket: side fences
    mz = MAX_Z / 2
    for zs in (-1, 1):
        za, zb = sorted((C + zs * mz, C + zs * (mz + 1.0)))
        solids.append(box(X_MAX0, X_MAX1, Y_FLOOR, Y_FLOOR + fence_h, za, zb))
    # screw pads
    for (x, z) in SCREWS + AMP_REST:
        solids.append(cyl_y(x, z, ROOF_Y, ROOF_Y + PAD_H, PAD_D))
    body = body + union(solids)

    body = body - wedge   # keep the blocks/shelf inside the wedge line

    cuts = []
    # USB opening in the rear wall (dual USB-C or micro-USB). A plug needs its
    # receptacle within ~2 mm of the outer face, and most overmolds are taller
    # than the opening, so the wall around it is thinned to USB_WALL from outside.
    cuts.append(box(X_B1 - 0.1, X1 + 1, Y_BT - 1.3, Y_BT + 4.6, C - 12.0, C + 12.0))
    cuts.append(box(X_B1 + USB_WALL, X1 + 1, Y_BT - 2.6, Y_LB - 0.2, C - 13.2, C + 13.2))
    # lid screw pilots
    for zs in (-1, 1):
        cuts.append(cyl_y(LID_SCREW_X, C + zs * LID_SCREW_DZ, Y_LB - 6, Y_LB + 0.1, PILOT))
    # pod-to-cover screw pilots (blind, from below)
    for (x, z) in SCREWS:
        cuts.append(cyl_y(x, z, ROOF_Y - 1, ROOF_Y + PAD_H - 0.3, PILOT))
    # power wire slot
    x0, x1, z0, z1 = WIRE_SLOT
    cuts.append(box(x0, x1, ROOF_Y - 1, Y_FLOOR + 1.1, z0, z1))
    # speaker front chamber: recess in the floor inside the gasket seat
    cx0, cx1, cz0, cz1 = SPK_CH
    cuts.append(box(cx0, cx1, Y_FLOOR - SPK_CAV, Y_FLOOR + 0.1, cz0, cz1))
    # floor grille over the visor (open air below), slots along X
    for z in np.arange(cz0 + 0.4, cz1 - GRILLE_W - 0.39, GRILLE_P):
        cuts.append(box(cx0 + 0.4, SPK_GRILLE_X1, ROOF_Y - 1, Y_FLOOR, z, z + GRILLE_W))
    # side ports: grooves in the floor bottom from the chamber out to both sides,
    # where the speaker sits over the roof (the roof closes them from below)
    for x in np.arange(ROOF_X[0] + 1.5, cx1 - PORT_W, PORT_P):
        cuts.append(box(x, x + PORT_W, ROOF_Y - 1, ROOF_Y + PORT_H, Z0 - 1, Z1 + 1))
    # ventilation slots in the side walls (S3 / amplifier heat)
    for x in np.arange(X_SPK0 + 3.0, X_SPK1 - 2.0, 4.0):
        cuts.append(box(x, x + 1.6, Y_FLOOR + 2.0, Y_FLOOR + 8.0, Z0 - 1, Z1 + 1))
    return body - union(cuts)


def front_wedge(offset=0.0):
    """Prism removing the front-bottom corner (lets you see the OLED face from
    above). offset > 0 returns the same prism moved inwards (for the cavity)."""
    p0 = np.array([X_BOT, ROOF_Y])
    p1 = np.array([X0, ROOF_Y + WEDGE_TOP])
    d = p1 - p0
    n = np.array([-d[1], d[0]]) / np.linalg.norm(d)   # points out (front/down)
    a, b = p0 - 2 * d, p1 + 2 * d
    far = n * 40.0
    poly = np.array([a - n * offset, b - n * offset, b + far, a + far], dtype=np.float64)
    x, y = poly[:, 0], poly[:, 1]
    if np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)) < 0:   # make it CCW
        poly = poly[::-1].copy()
    cs = m3.CrossSection([poly])
    return m3.Manifold.extrude(cs, Z1 - Z0 + 4).translate([0, 0, Z0 - 2])


# ---------------------------------------------------------------- lid
def ears():
    """The Enclosed-v117 ears (incl. colour inlays), cut off at the roof."""
    src = from_trimesh(trimesh.load(EARS_SRC))
    e = src ^ box(-6.0, 8.0, ROOF_Y - 0.02, 70.0, -20.0, 25.0)
    # sit them on the lid, behind the lid screws, same Z as on the original
    return e.translate([X_B0 + 3.0 - (-4.3), Y_LT - ROOF_Y, 0.0])


def build_lid():
    g = 0.2  # fit clearance
    lid = box(X_F + g, X_B1 - g, Y_LB, Y_LT, C - IZ + g, C + IZ - g)
    lid += ears()
    boss_top = Y_LB + 3.5 + 1.0   # switch body (clip hangs below the lid) + top skin
    lid += m3.Manifold.batch_hull([
        box(BUTTON_X - 6.5, BUTTON_X + 6.5, Y_LT - 0.01, boss_top - 1.0, C - 6.5, C + 6.5),
        box(BUTTON_X - 5.5, BUTTON_X + 5.5, boss_top - 0.01, boss_top, C - 5.5, C + 5.5)])

    cuts = []
    # tact switch pocket from below and actuator hole
    h = BTN_POCKET / 2
    cuts.append(box(BUTTON_X - h, BUTTON_X + h, Y_LB - 1, boss_top - 1.0, C - h, C + h))
    cuts.append(cyl_y(BUTTON_X, C, boss_top - 1.5, boss_top + 1, 4.0))
    # two M2 pilots for the clip plate that holds the switch in from below
    for dx in (-CLIP_SCREW_DX, CLIP_SCREW_DX):
        cuts.append(cyl_y(BUTTON_X + dx, C, Y_LB - 1, Y_LB + 4.0, PILOT))
    # INMP441: locating recess (foam gasket ring goes here) + sound port
    m = MIC_W / 2
    cuts.append(box(MIC_X - m, MIC_X + m, Y_LB - 1, Y_LB + 0.8, C - m, C + m))
    cuts.append(cyl_y(MIC_X, C, Y_LB + 0.7, Y_LB + 0.8 + MESH_T, MESH_D))   # dust mesh disc
    cuts.append(cyl_y(MIC_X, C, Y_LB, Y_LT + 1, MIC_PORT))
    cuts.append(cone_y(MIC_X, C, Y_LT - 0.4, Y_LT + 0.01, MIC_PORT, MIC_PORT + 0.8))
    # BOOT / RST / LED window
    cuts.append(box(WINDOW[0], WINDOW[1], Y_LB - 2, Y_LT + 1, C - 10.0, C + 10.0))
    # lid screws (countersunk)
    for zs in (-1, 1):
        z = C + zs * LID_SCREW_DZ
        cuts.append(cyl_y(LID_SCREW_X, z, Y_LB - 1, Y_LT + 6, CLEAR))
        cuts.append(cone_y(LID_SCREW_X, z, Y_LT - 1.2, Y_LT + 0.01, CLEAR, 4.2))
    return lid - union(cuts)


def build_button_clip():
    """Plate screwed under the switch; the switch legs exit on the +-Z sides."""
    cx, cz, ct = CLIP
    plate = box(BUTTON_X - cx / 2, BUTTON_X + cx / 2, Y_LB - ct, Y_LB, C - cz / 2, C + cz / 2)
    for dx in (-CLIP_SCREW_DX, CLIP_SCREW_DX):
        plate -= cyl_y(BUTTON_X + dx, C, Y_LB - ct - 1, Y_LB + 1, CLEAR)
    return plate


# ---------------------------------------------------------------- cover
def build_cover():
    cover = from_trimesh(trimesh.load(COVER_SRC))
    cuts = [cyl_y(x, z, ROOF_Y - 6, ROOF_Y + 1, CLEAR) for (x, z) in SCREWS]
    x0, x1, z0, z1 = WIRE_SLOT
    cuts.append(box(x0, x1, ROOF_Y - 6, ROOF_Y + 1, z0, z1))
    return cover - union(cuts)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        REPO, "hardware", "printing", "stl", "voice-pod")
    os.makedirs(out, exist_ok=True)
    parts = {
        "Voice-Pod-Base.stl": build_base(),
        "Voice-Pod-Lid.stl": build_lid(),
        "Voice-Pod-Button-Clip.stl": build_button_clip(),
        "Top-Cover-Voice.stl": build_cover(),
    }
    for name, man in parts.items():
        tm = to_trimesh(man)
        tm.export(os.path.join(out, name))
        print(f"{name:24s} watertight={tm.is_watertight} vol={tm.volume:8.0f} mm3 "
              f"bounds={np.round(tm.bounds, 1).tolist()}")
    print(f"pod   X {X0:.1f}..{X1:.1f}  Z {Z0:.2f}..{Z1:.2f}  Y {ROOF_Y}..{Y_LT + SPOILER:.1f}")
    print(f"board X {X_B0:.1f}..{X_B1:.1f}  Y {Y_BB:.1f}..{Y_BT:.1f}  lid Y {Y_LB:.1f}..{Y_LT:.1f}")
    print(f"screws {[(round(x, 1), round(z, 2)) for x, z in SCREWS]}")


if __name__ == "__main__":
    main()
