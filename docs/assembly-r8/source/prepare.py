"""Orient new parts only. Render the exact release meshes and CAD assembly."""

from pathlib import Path
import sys
import numpy as np
import trimesh as t
from PIL import Image, ImageDraw, ImageFont

w = Path(sys.argv[1])
pkg = w / "pkg"
files = sorted((pkg / "stl").glob("*.stl"))
for f in files[:6] + files[14:]:
    m = t.load(w / "new" / f.name[3:])
    m.apply_transform(
        t.transformations.rotation_matrix(
            (-1 if f.name.startswith("01") else 1) * np.pi / 2, [1, 0, 0]
        )
    )
    m.apply_translation(
        [-m.bounds[:, 0].mean(), -m.bounds[:, 1].mean(), -m.bounds[0, 2]]
    )
    m.export(f)


def draw(image, meshes, view, rect, up=(0, 1, 0)):
    look = t.unitize(view)
    right = t.unitize(np.cross(up, look))
    basis = np.array([right, np.cross(right, look), look]).T
    tri = []
    color = []
    for m, c in meshes:
        n = m.face_normals @ basis
        keep = n[:, 2] > 0.001
        tri.append(m.triangles[keep] @ basis)
        brightness = np.clip(0.5 + n[keep] @ [-0.32, -0.49, 0.53], 0.38, 1.19)
        color.append(
            np.clip(brightness[:, None] * np.array(c[:3]), 0, 255).astype("uint8")
        )
    q = np.concatenate(tri)
    col = np.concatenate(color)
    # Limit depth-sort artifacts on large planar faces.
    for _ in range(15):
        sides = np.linalg.norm(q - np.roll(q, -1, 1), axis=2)
        bad = sides.max(1) > 4
        if not bad.any():
            break
        u = q[bad]
        j = sides[bad].argmax(1)
        i = np.arange(len(j))
        a, b, c = u[i, j], u[i, (j + 1) % 3], u[i, (j + 2) % 3]
        mid = (a + b) * 0.5
        q = np.concatenate(
            (q[~bad], np.stack([a, mid, c], 1), np.stack([mid, b, c], 1))
        )
        col = np.concatenate((col[~bad], col[bad], col[bad]))
    xy = q[:, :, :2]
    low = xy.min((0, 1))
    high = xy.max((0, 1))
    x, y, b, h = rect
    pixels = (xy - (low + high) / 2) * min(b / (high - low)[0], h / (high - low)[1]) + [
        x + b / 2,
        y + h / 2,
    ]
    canvas = ImageDraw.Draw(image)
    for i in q[:, :, 2].mean(1).argsort():
        canvas.polygon(pixels[i].reshape(-1).tolist(), fill=tuple(col[i]))

    return (
        basis,
        (low + high) / 2,
        min(b / (high - low)[0], h / (high - low)[1]),
        np.array([x + b / 2, y + h / 2]),
    )


def label(im, x, y, txt, size=44):
    font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", size)
    ImageDraw.Draw(im).text((x, y), txt, fill="#173850", font=font)


im = Image.new("RGB", (3200, 2220), "#f6f9fb")
label(
    im, 65, 35, "SESAME    /    VOICE R8       +       PRINT ORIENTATION     (Z UP)", 58
)
for i, f in enumerate(files):
    x = 60 + (i % 4) * 790
    y = 175 + (i // 4) * 505
    label(im, x, y, f.stem.split("-v1")[0].replace("Voice-Pod-", "Pod "), 40)
    draw(
        im,
        [(t.load(f), [89, 150, 180] if i not in (2, 3, 4, 5) else [205, 136, 65])],
        [-0.65, -1, 0.92],
        (x + 25, y + 85, 660, 340),
        (0, 0, 1),
    )
im.resize((1600, 1110), Image.Resampling.LANCZOS).save(
    pkg / "images/print-orientation.png"
)
scene = t.load_scene(Path(__file__).parent / "models/Sesame.glb")
g = scene.geometry
im = Image.new("RGB", (3600, 1750), "#f6f9fb")
label(im, 70, 52, "SESAME     /     VOICE R8", 70)
for i, (title, view, select) in enumerate(
    [
        ("01   ASSEMBLED", [-1, 0.7, 1.2], lambda k: True),
        ("02   REAR", [1, 0.7, -1], lambda k: True),
        (
            "03   POWER + CONTROL",
            [-0.15, 1, 1],
            lambda k: (
                k
                in [
                    "S2",
                    "KCD1",
                    "LM2596",
                    "MP1584",
                    "SS34-0",
                    "SS34-1",
                    "Cap0",
                    "Cap1",
                    "Divider0",
                    "Divider1",
                    "PH2",
                    "PerfBoard",
                    "SM2",
                    "Battery",
                    "OLED",
                ]
                or k.startswith(("Servo-Carrier", "L-", "R-"))
                or k.endswith(("-Header", "-Plug"))
            ),
        ),
        (
            "04   AUDIO + POWER LEADS",
            [0.2, 1, 1],
            lambda k: k.startswith(
                ("Voice-Pod-Base", "Speaker", "Seal", "MAX", "Amp", "Power", "AudioBus")
            ),
        ),
    ]
):
    x = 70 + i % 2 * 1770
    y = 180 + (i // 2) * 780
    label(im, x, y, title, 43)
    draw(
        im,
        [(m, m.visual.face_colors[0]) for k, m in g.items() if select(k)],
        view,
        (x + 20, y + 70, 1580, 660),
    )
im.resize((1800, 875), Image.Resampling.LANCZOS).save(
    pkg / "images/voice-pod-preview.png"
)

# Project the real idle bitmap onto the display plane for a dimensioned head view.
import re
from PIL import ImageFont

src = (Path(__file__).resolve().parents[3] / "firmware/face-bitmaps.h").read_text(
    encoding="utf8"
)
data = re.search(r"epd_bitmap_idle\s*\[\]\s*PROGMEM\s*=\s*\{([^}]+)", src).group(1)
idle = np.unpackbits(
    np.array(
        [int(x, 16) for x in re.findall(r"0x([0-9a-fA-F]+)", data)], dtype=np.uint8
    )
).reshape(64, 128)
im = Image.new("RGB", (3200, 1860), "#f1f6f9")
label(im, 90, 60, "SESAME    /    R8      +      OLED VIEW", 74)
q = np.deg2rad(20)
u = np.array([np.sin(q), np.cos(q), 0])
center = np.array([-6.61, 41.82, 2.36])
head = [
    (g[k], g[k].visual.face_colors[0])
    for k in g
    if k.startswith(("Top-Cover", "Voice-Pod", "OLED", "KCD1", "Stop", "LidBolt", "S3"))
]
for i, (e, wdeg) in enumerate(
    [(20, 0), (45, 0), (60, 0), (20, 30), (45, 30), (60, 30)]
):
    x = 55 + (i % 3) * 1050
    y = 205 + (i // 3) * 820
    label(im, x + 65, y, f"{e} deg    /    yaw {wdeg}", 45)
    el, yaw = np.deg2rad([e, wdeg])
    look = np.array([-np.cos(el) * np.cos(yaw), np.sin(el), np.cos(el) * np.sin(yaw)])
    basis, origin, scale, offset = draw(im, head, look, (x + 25, y + 100, 950, 640))
    canvas = ImageDraw.Draw(im)

    def pixel(h, z):
        pt = center + u * h + [0, 0, z]
        return tuple(((pt @ basis)[:2] - origin) * scale + offset)

    # At these six angles only the dark margins can be hidden.
    for row, col in np.argwhere(idle):
        canvas.polygon(
            [
                pixel((32 - row - r) * 0.17, (col - 64 + c) * 0.17)
                for r, c in [(0, 0), (0, 1), (1, 1), (1, 0)]
            ],
            fill="#f4ffff",
        )
im.resize((1600, 930), Image.Resampling.LANCZOS).save(pkg / "images/face-views.png")
