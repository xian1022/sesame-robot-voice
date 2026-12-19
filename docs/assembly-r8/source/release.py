"""Run from any folder with the voice_pod dependencies, scipy and matplotlib."""

from pathlib import Path
import sys, zipfile, itertools, hashlib, csv
import numpy as np
import trimesh as t
import manifold3d as m

out = Path(__file__).resolve().parent
root = out.parents[2]
sys.path.insert(0,str(out))
import voice_pod as v

work = Path(sys.argv[1]) if len(sys.argv) > 1 else None
pkg = work / "pkg" if work else root / "print-package"
out = work or out
source = root / "hardware/printing/stl"
parts = {}
rows = []
with zipfile.ZipFile(next(pkg.glob("*.zip"))) as z:
    assert z.testzip() is None
    assert set(z.namelist()) == {
        f.relative_to(pkg).as_posix()
        for f in pkg.rglob("*")
        if f.is_file() and f.suffix != ".zip"
    }
    assert all(z.read(n) == (pkg / n).read_bytes() for n in z.namelist())
    print("ZIP OK", len(z.namelist()))
    for i, f in enumerate(sorted((pkg / "stl").glob("*.stl")), 1):
        a = t.load(f)
        sub = (
            (work / "new" if work else source / "voice-pod")
            if 1 <= i <= 6 or i in (15, 16)
            else source
        )
        b = t.load(sub / f.name[3:])
        if 1 <= i <= 6 or i in (15, 16):
            c = b.copy()
            c.apply_transform(
                t.transformations.rotation_matrix(
                    (-1 if i == 1 else 1) * np.pi / 2, [1, 0, 0]
                )
            )
            c.apply_translation(
                [-c.bounds[:, 0].mean(), -c.bounds[:, 1].mean(), -c.bounds[0, 2]]
            )
            assert np.array_equal(
                c.triangles.astype("float32"), a.triangles.astype("float32")
            )
        parts[i] = v.from_trimesh(b)
        s = v.from_trimesh(a)
        h = 0.16 if 4 <= i <= 6 or i == 15 else 0.2
        prev = s.slice(0.001)
        islands = []
        for y in np.arange(h / 2, a.bounds[1, 2], h):
            now = s.slice(y)
            for c in now.decompose():
                if c.area() > 0.02 and (c ^ prev).area() < 1e-6:
                    islands.append((round(float(y), 2), round(c.area(), 3)))
            prev = now
        rows.append(
            [
                f.name,
                *a.extents.round(3),
                round(a.bounds[0, 2], 5),
                a.is_volume,
                len(s.decompose()),
                round(a.volume, 2),
                round(a.volume - b.volume, 4),
                round(s.slice(0.001).area(), 2),
                islands,
                hashlib.sha256(f.read_bytes()).hexdigest(),
            ]
        )
        print(i, rows[-1][7], islands)
        assert (
            a.is_volume
            and len(s.decompose()) == 1
            and abs(a.bounds[0, 2]) < 0.001
            and abs(a.volume - b.volume) < 0.01
        )
        assert not islands or i == 3
assert len(rows) == 16
with (out / "mesh.csv").open("w", newline="") as f:
    csv.writer(f).writerows(
        [
            [
                "file",
                "x",
                "y",
                "height",
                "minZ",
                "volume_ok",
                "bodies",
                "mm3",
                "delta_source_mm3",
                "bed_mm2",
                "islands_height_area",
                "sha256",
            ],
            *rows,
        ]
    )
print("cm3", sum(r[7] for r in rows) / 1000)
for i, j in itertools.combinations([*range(1, 7), 15, 16], 2):
    print(i, j, round((parts[i] ^ parts[j]).volume(), 5))

    assert (parts[i] ^ parts[j]).volume() < 0.001
for i, fn in enumerate(
    [v.build_cover, v.build_base, v.build_lid, v.build_button_clip], 3
):
    rebuilt = v.from_trimesh(v.to_trimesh(fn()))
    diff = (rebuilt - parts[i]).volume() + (parts[i] - rebuilt).volume()
    print("symmetric difference", i, diff)
    assert abs(diff) < 0.01
import carrier

assert (carrier.carrier() - parts[15]).volume() + (
    parts[15] - carrier.carrier()
).volume() < 0.01
for i, f in [(1, carrier.frame), (2, carrier.door), (16, carrier.belly)]:
    assert (f() - parts[i]).volume() + (parts[i] - f()).volume() < 0.01
print("PASS")
