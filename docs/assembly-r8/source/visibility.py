import numpy as np, trimesh as t, shapely as sh, re, pathlib
from PIL import Image, ImageDraw, ImageFont

folder = pathlib.Path("hardware/printing/stl/voice-pod")
faces = {}
for n, s in re.findall(
    r"epd_bitmap_(\w+)\s*\[\]\s*PROGMEM\s*=\s*\{([^}]+)\}",
    pathlib.Path("firmware/face-bitmaps.h").read_text(encoding="utf8"),
):
    b = np.unpackbits(
        np.array(
            [int(q, 16) for q in re.findall(r"0x([0-9a-fA-F]+)", s)], dtype=np.uint8
        )
    )
    if b.size == 8192 and b.any():
        faces[n] = b.reshape(64, 128).astype(bool)
assert len(faces) == 46
a = np.radians(20)
u = np.array([np.sin(a), np.cos(a), 0])
n = np.array([-np.cos(a), np.sin(a), 0])
center = np.array([-6.61, 41.82, 2.36])
z, y = np.meshgrid((np.arange(128) - 63.5) * 0.17, (31.5 - np.arange(64)) * 0.17)

import sys, csv

out = pathlib.Path(__file__).resolve().parent
if len(sys.argv) > 1:
    folder = pathlib.Path(sys.argv[1])


def models(path):
    result = []
    for f in [
        "Top-Cover-Voice",
        "Voice-Pod-Base",
        "Voice-Pod-Lid",
        "Voice-Pod-Button-Clip",
    ]:
        m = t.load(path / (f + ".stl")).slice_plane(center + n * 0.001, n)
        q = m.triangles - center
        result.append(np.stack((q[:, :, 2], q @ u, q @ n), axis=2))
    return np.concatenate(result)


def mask(q, elevation, yaw, distance):
    e, w = np.deg2rad([elevation, yaw])
    v = np.array([-np.cos(e) * np.cos(w), np.sin(e), np.cos(e) * np.sin(w)])
    depth = v @ n
    plane = np.array([v[2], v @ u]) / depth
    r = q[:, :, :2] - q[:, :, 2:] * plane
    if distance:
        assert depth * distance > q[:, :, 2].max()
        r /= 1 - q[:, :, 2:] / (distance * depth)
    r = r[
        (r[:, :, 1].min(1) < 5.5)
        & (r[:, :, 1].max(1) > -5.5)
        & (r[:, :, 0].min(1) < 11)
        & (r[:, :, 0].max(1) > -11)
    ]
    if len(r) == 0:
        return np.zeros_like(z, dtype=bool)
    return sh.contains_xy(sh.union_all(sh.polygons(r)), z, y)


grid = {}
bits = np.stack(list(faces.values()))
names = list(faces)
rows = []
for rev, path in [("R2", out / "r2/stl"), ("R8", folder)]:
    q = models(path)
    views = [(e, 0, 0) for e in range(91)]
    if rev == "R8":
        views.extend(
            (e, w, d)
            for d in (0, 300, 600)
            for e in range(0, 91, 5)
            for w in (-60, -45, -30, -15, 0, 15, 30, 45, 60)
            if w or d
        )
    for e, w, d in views:
        m = mask(q, e, w, d)
        losses = 100 * (bits & m).sum((1, 2)) / bits.sum((1, 2))
        grid[rev, e, w, d] = m
        rows.append(
            [
                rev,
                e,
                w,
                d,
                round(100 * m.mean(), 3),
                round(losses.max(), 3),
                names[losses.argmax()] if losses.max() else "-",
                *losses.round(3),
            ]
        )
with (out / "views.csv").open("w", newline="") as f:
    csv.writer(f).writerows(
        [
            [
                "revision",
                "elevation_deg",
                "yaw_deg",
                "range_mm_0_parallel",
                "screen_blocked_pct",
                "worst_lit_loss_pct",
                "worst_face",
                *names,
            ],
            *rows,
        ]
    )
for r in rows:
    if r[2] == 0 and r[1] % 5 == 0 and r[3] in (0, 300):
        print(*r[:7])
assert all(not grid["R8", e, 0, 0].any() for e in range(61))
assert all(
    not grid["R8", e, 0, d][bits.any(0)].any() for e in (45, 60) for d in (300, 600)
)


def label(x, y, s, size=24, color="#17364c"):
    draw.text(
        (x, y),
        s,
        font=ImageFont.truetype("C:/Windows/Fonts/msjhbd.ttc", size),
        fill=color,
        anchor="mm",
    )


def panel(cx, cy, m, face):
    rgb = np.zeros((64, 128, 3), dtype=np.uint8)
    rgb[:] = [15, 36, 53]
    rgb[faces[face]] = [233, 255, 247]
    rgb[m] = [150, 165, 180]
    im.paste(
        Image.fromarray(rgb).resize((256, 128), Image.Resampling.NEAREST),
        (cx - 128, cy - 64),
    )


im = Image.new("RGB", (1570, 1070), "#f1f6f9")
draw = ImageDraw.Draw(im)
label(785, 54, "Sesame   /   R8  臉部可視性對照", 37)
for i, (e, w) in enumerate(
    [(0, 0), (30, 0), (45, 0), (60, 0), (65, 0), (70, 0), (75, 0), (80, 0)]
):
    cx = 318 + 340 * (i % 4)
    cy = 211 + 433 * (i // 4)
    label(cx, cy - 110, f"{e}°", 30)
    if i % 4 == 0:
        label(82, cy, "R2", 29)
        label(82, cy + 193, "R8", 29, "#007a69")
    for j, rev in enumerate(("R2", "R8")):
        m = grid[rev, e, w, 0]
        panel(cx, cy + 193 * j, m, "idle")
        label(
            cx,
            cy + 193 * j + 90,
            f"遮擋 {100 * m.mean():.1f}%",
            22,
            "#007a69" if j == 1 else "#4a6477",
        )
label(
    785,
    1015,
    "灰色為被遮住的螢幕。採正前方平行視線，保留原像素比例，不含透視壓縮。",
    24,
)
im.save(out / "face-visibility.png")
im = Image.new("RGB", (1600, 1020), "#f1f6f9")
draw = ImageDraw.Draw(im)
label(800, 50, "R8   /   距螢幕中心 30 cm 的斜向視野", 36)
for i, w in enumerate([-60, -30, 0, 30, 60]):
    x = 260 + i * 295
    label(x, 116, f"{w:+}°" if w else "正面", 25)
    for j, e in enumerate([20, 45, 60, 75]):
        h = 210 + 202 * j
        if not i:
            label(62, h, f"{e}°", 23)
        m = grid["R8", e, w, 300]
        panel(x, h, m, ["idle", "happy", "walk", "confused"][j])
        label(x, h + 92, f"{m.mean() * 100:.1f}%", 23)
label(800, 974, "上方為左右偏角，左側為俯角。百分比代表整片螢幕的遮擋比例。", 22)
im.save(out / "side-visibility.png")
