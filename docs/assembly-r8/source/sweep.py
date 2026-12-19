from pathlib import Path
import sys
import trimesh, numpy as np

A = str(Path(sys.argv[1]) / "asm") + "/"


def ld(f):
    return trimesh.load(f, force="mesh")


SG = "SG90_-_Micro_Servo_9g_-_Tower_Pro"

LEGS = {
    "FL": dict(
        hipn="L1",
        footn="L3",
        hax=(1.52, 27.78),
        fem="femur-joint-L1_1.stl",
        fs=SG + ".1_Pe_a_Mirror_1_1.stl",
        foot="foot-joint-L3_1.stl",
        fp=(-21.14, 15.4, 57.21),
        fa=45,
        dphi=lambda a: 45 - a,
        hs=45,
        fst=0,
    ),
    "FR": dict(
        hipn="R1",
        footn="R3",
        hax=(1.53, -24.53),
        fem="femur-joint-R1_1.stl",
        fs=SG + ".1_Pe_a_Mirror_1_2.stl",
        foot="foot-joint-R3_1.stl",
        fp=(-21.18, 15.41, -52.38),
        fa=-45,
        dphi=lambda a: 135 - a,
        hs=135,
        fst=180,
    ),
    "RL": dict(
        hipn="L2",
        footn="L4",
        hax=(49.91, 29.29),
        fem="femur-joint-L2_2.stl",
        fs=SG + "_v4_7.stl",
        foot="foot-joint-L4_2.stl",
        fp=(72.43, 15.23, 57.37),
        fa=135,
        dphi=lambda a: 135 - a,
        hs=135,
        fst=180,
    ),
    "RR": dict(
        hipn="R2",
        footn="R4",
        hax=(49.93, -23.01),
        fem="femurjoint-R2_2.stl",
        fs=SG + "_v4_6.stl",
        foot="foot-joint-R4_2.stl",
        fp=(72.44, 15.23, -52.59),
        fa=-135,
        dphi=lambda a: 45 - a,
        hs=45,
        fst=0,
    ),
}


def roty(
    phi_deg, c
):  # rotate in xz plane by phi (atan2(z,x) increases), about vertical axis through c=(x,z)
    p = np.radians(phi_deg)
    R = np.array([[np.cos(p), 0, -np.sin(p)], [0, 1, 0], [np.sin(p), 0, np.cos(p)]])
    o = np.array([c[0], 0, c[1]])
    return R, o


def rod(axis, ang):
    k = axis / np.linalg.norm(axis)
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + np.sin(ang) * K + (1 - np.cos(ang)) * K @ K


def samp(m):
    return m.convex_hull.vertices


for k, L in LEGS.items():
    L["fem_pts"] = np.vstack([samp(ld(A + L["fem"])), samp(ld(A + L["fs"]))])
    L["foot_pts"] = samp(ld(A + L["foot"]))
    # foot rotation sign: +90 should move lowest point radially outward
    fp = np.array(L["fp"])
    t = np.radians(L["fa"])
    d = np.array([np.cos(t), 0, np.sin(t)])
    low = L["foot_pts"][L["foot_pts"][:, 1].argmin()]
    h = np.array([L["hax"][0], 0, L["hax"][1]])

    def rr(s):
        q = (rod(d, s * np.pi / 2) @ (low - fp)) + fp
        return np.linalg.norm((q - h)[[0, 2]])

    L["fsign"] = 1 if rr(1) > rr(-1) else -1
    L["d"] = d


def pose(L, hip, foot):
    R, o = roty(L["dphi"](hip), L["hax"])
    fem = (L["fem_pts"] - o) @ R.T + o
    df = abs(foot - L["fst"])
    Rf = rod(L["d"], L["fsign"] * np.radians(df))
    fp = np.array(L["fp"])
    ft = (L["foot_pts"] - fp) @ Rf.T + fp
    ft = (ft - o) @ R.T + o
    return fem, ft


pod = np.array([ld(f).bounds for f in (Path(sys.argv[1]) / "new").glob("Voice*.stl")])
lo = pod[:, 0].min(0)
hi = pod[:, 1].max(0)
for k, L in LEGS.items():
    best = np.inf
    traygap = np.inf
    hit = []
    R = np.stack([roty(L["dphi"](hip), L["hax"])[0] for hip in range(181)])
    o = np.array([L["hax"][0], 0, L["hax"][1]])
    for foot in range(181):
        fem, ft = pose(L, L["hs"], foot)
        assert fem[:, 1].max() < lo[1]
        pts = (ft - o) @ R.transpose(0, 2, 1) + o
        gaps = np.maximum(np.maximum(lo - pts.max(1), pts.min(1) - hi), 0)
        dist = np.linalg.norm(gaps, axis=1)
        for index, moving in enumerate((pts, (fem - o) @ R.transpose(0, 2, 1) + o)):
            sep = np.maximum(
                np.maximum(
                    [-6, -13.2, -10.45] - moving.max(1),
                    moving.min(1) - [50.5,-1.2,30.55],
                ),
                0,
            )
            traygap = min(traygap, np.linalg.norm(sep, axis=1).min())
            if index and foot:
                continue
            for hip in np.where((sep == 0).all(1))[0]:
                points = moving[hip]
                # Additional separating axes in the horizontal plane.
                ang = np.arange(0, 180, 5) * np.pi / 180
                axes = np.stack([np.cos(ang), np.sin(ang)], axis=1)
                radius = np.abs(axes) @ [28.25,20.5]
                proj = (points[:, [0, 2]] - [22.25,10.05]) @ axes.T
                if np.any((proj.min(0) > radius) | (proj.max(0) < -radius)):
                    continue
                hit.append((index, int(hip), foot))
        if dist.min() < best:
            best = dist.min()
            angles = (int(dist.argmin()), foot)
    import carrier
    from voice_pod import from_trimesh

    tray = carrier.belly()
    touch = []
    ftbody=from_trimesh(ld(A+L["foot"]))
    actual=[]
    for index,hip,foot in hit:
        if index:continue
        fp=np.array(L["fp"])
        mat=rod(L["d"],L["fsign"]*np.radians(abs(foot-L["fst"])))
        rot=R[hip]
        m=ftbody.transform(np.column_stack((rot@mat, rot@(fp-mat@fp-o)+o)))
        if (m^tray).volume()>.001:actual.append((hip,foot))
    print("foot broad / confirmed",len([1 for i,h,f in hit if not i]),len(actual),actual[:2])
    servo = from_trimesh(ld(A + L["fs"]).convex_hull)
    assert L["fem_pts"][:, 1].min() > -10 and ld(A + L["fem"]).bounds[0, 1] > 0
    frame, door = carrier.frame(), carrier.door()
    limits = []
    for hip in range(181):
        arm = servo.translate(-o).rotate([0, -L["dphi"](hip), 0]).translate(o)
        if (arm ^ tray).volume() > 0.001:
            touch.append(hip)
        if (arm ^ frame).volume() > 0.001 or (arm ^ door).volume() > 0.001:
            limits.append(hip)
    print("tray motor warnings",touch[:1],touch[-1:])
    print(
        k,
        "tray candidates",
        len(hit),
        "servo vs frame/door hip warning",
        (min(limits), max(limits)) if limits else None,
    )
    assert best > 0
    print("tray motor warnings",touch[:1],touch[-1:])
    print(
        k,
        "minimum foot bounding-box gap",
        round(best, 3),
        angles,
        "upper leg vertical gap",
        round(lo[1] - fem[:, 1].max(), 3),
    )
