import numpy as np
import trimesh as t
from pathlib import Path
import sys

p = Path(sys.argv[1])
cover = t.util.concatenate([t.load(f) for f in p.glob("*.stl")])
theta = np.deg2rad(20)
u = np.array([np.sin(theta), np.cos(theta), 0])
n = np.array([-np.cos(theta), np.sin(theta), 0])
center = np.array([-6.61, 41.82, 2.36])
z, y = np.meshgrid((np.arange(128) - 63.5) * 0.17, (31.5 - np.arange(64)) * 0.17)
origin = center + y.reshape(-1, 1) * u + z.reshape(-1, 1) * [0, 0, 1]
for deg in [45, 60, 65, 70]:
    v = np.array([-np.cos(np.deg2rad(deg)), np.sin(np.deg2rad(deg)), 0])
    print(
        deg, cover.ray.intersects_any(origin, np.tile(v, (len(origin), 1))).mean() * 100
    )
