"""R8 servo carriers. Assembly coordinates mm. L is +Z, pins face +X."""

import numpy as np
import trimesh as t
from voice_pod import C, box, union, cyl_x, from_trimesh

import csv

PITCH = 2.54
Y = 26.68
T = 22.07
X = 1.25
Z = 2.35
# From centre toward outer edge. S0..7 follow the active S2 firmware map.
CHANNELS = {
    "L": [(1, 2, 4), (2, 3, 6), (3, 6, 13), (4, 7, 14)],
    "R": [(1, 0, 1), (2, 1, 2), (3, 5, 10), (4, 4, 8)],
}


def carrier():
    # Shared flat bonding shoe under both perfboards. Tabs locate the blank columns.
    a = [box(-1.75, 2.32, T, T + 0.8, C - 8.89, C + 8.89)]
    for s in [-5.08, 0, 5.08]:
        a.append(box(-0.45, 0.93, T + 0.35, T + 2.0, C + s - 0.5, C + s + 0.5))
    return union(a)


def belly():
    shell=union([box(.5,50.5,-13.2,-1.2,C-12.8,C+19.5),box(-6,4,-13.2,-1.2,C-1.55,C+19.5),box(20.92,30.28,-13.2,-1.2,C+17,C+27.78)])
    return (shell-box(2.5,48.5,-11.8,0,C-10.8,C+18.3)
            -box(-4.6,4,-11.8,0,C-.3,C+18.3)
            -box(22.15,29.42,-11.8,0,C+17,C+26.95)
            -box(20.9,21.92,-5.8,0,C+19.5,C+29)
            +box(21.92,22.72,-6.85,-1.2,C+19.42,C+27.78)
            +box(20.92,22.12,-6.85,-5.8,C+19.48,C+27.78)
            +box(5,18,-12,-1.2,C+8.18,C+9.78)
            +box(36,48,-12,-1.2,C+11.65,C+13.45)-box(20,22.79,-3.2,0,C+23.2,C+29))

def risers():
    return box(-4.75,.65,-2,22.4,C+14.27,C+18.65)+box(-4.75,-.8,16.5,22.4,C+10.4,C+18.6)+box(22.72,29.42,-2,22.4,C+22.1,C+26.95)

def frame():
    import voice_pod as v

    m = t.load(v.REPO + "/hardware/printing/stl/Internal-Frame-v121.stl")
    return (
        from_trimesh(m) - risers()
        - box(-0.12, 50.62, 5, 10.2, C - 14.4, C + 14.4)
        - box(-5.3, -2.4, 5, 23, C - 7.65, C - 2.35)
        - box(49.9, 53.35, 5, 12.2, C - 8, C + 6)
    )


def door():
    import voice_pod as v

    m = t.load(v.REPO + "/hardware/printing/stl/Bottom-Cover-v121.stl")
    return (
        from_trimesh(m) - risers()
        - box(35, 53.35, -2, 6.6, C - 8, C + 6)
        - box(-5.3, 11, -2, 6.6, C - 7.65, C - 2.35)
    )


def tube(path, d, normal=(0, 1, 0)):
    p = np.array(path, dtype=float)
    u = np.diff(p, axis=0)
    u /= np.linalg.norm(u, axis=1)[:, None]
    tangent = np.vstack((u[0], u[1:] + u[:-1], u[-1]))
    tangent /= np.linalg.norm(tangent, axis=1)[:, None]
    n=np.empty_like(tangent)
    n[0]=normal if abs(np.dot(tangent[0],normal))<.98 else [1,0,0]
    for r in range(1,len(n)):
        w=n[r-1]-np.dot(n[r-1],tangent[r])*tangent[r]
        n[r]=w/np.linalg.norm(w)
    v = np.cross(tangent, n)
    v /= np.linalg.norm(v, axis=1)[:, None]
    n = np.cross(v, tangent)
    ang = np.arange(16) * np.pi / 8
    verts = (
        p[:, None, :]
        + 0.5
        * d
        * (
            np.cos(ang)[None, :, None] * n[:, None, :]
            + np.sin(ang)[None, :, None] * v[:, None, :]
        )
    ).reshape(-1, 3)
    faces = []
    for i in range(len(p) - 1):
        for j in range(16):
            a = 16 * i + j
            b = 16 * i + (j + 1) % 16
            faces.extend([(a, b, b + 16), (a, b + 16, a + 16)])
    k = len(verts) - 16
    for i in range(1, 15):
        faces.extend([(0, i + 1, i), (k, k + i, k + i + 1)])
    mesh = t.Trimesh(verts, faces)
    if mesh.volume < 0:
        mesh.invert()
    assert mesh.is_volume
    return from_trimesh(mesh)


def build(add, out):
    table = []
    import json
    traces={}
    def cable(name,path,d,col):
        traces[name]=(d,(np.array(path)+shift).tolist())
        add(name,tube(path,d),col)
    add("Servo-Carrier", carrier(), 5, "STL")
    emit = add
    emit("Carrier-Tape", box(-1.75, 2.32, 21.97, T, C - 8.89, C + 8.89), 3)
    for side, sign in [("L", 1), ("R", -1)]:
        lower = side == "L"
        shift = [0, -33.67, 8.98] if lower else [0, 0, 0]

        def add(name, obj, *args):
            emit(name, obj.translate(shift), *args)

        def z(s):
            return C + sign * s

        def span(l, r):
            return sorted((z(l), z(r)))

        def col(i):
            return (i - 2.5) * 5.08

        pcb = box(X, X + 1.6, Y - 3.81, Y + 3.81, *span(-8.89, 8.89))
        holes = []
        pads = []
        for i in range(7):
            for j in [-1, 0, 1]:
                y = Y + j * PITCH
                holes.append(cyl_x(0.8, 3.1, y, z((i - 3) * PITCH), 1))
                for x0 in [1.21, 2.85]:
                    pads.append(cyl_x(x0, x0 + 0.04, y, z((i - 3) * PITCH), 1.8))
        add(side + "-PCB", pcb - union(holes), 2)
        add(side + "-Pads", union(pads) - union(holes), 3)
        nets = [[], []]
        for i, (num, idx, gpio) in enumerate([CHANNELS[side][n] for n in (1,3,2,0)], 1):
            tag = side + str(num)
            s = col(i)
            header = box(2.89, 5.39, Y - 3.75, Y + 3.75, *span(s - 1.25, s + 1.25))
            plug = box(5.39, 19.39, Y - 3.78, Y + 3.78, *span(s - 1.25, s + 1.25))
            cuts = []
            rad = (3.77 + 1.6*(4-i)) if lower else 3.4 + 1.6 * (4 - i)
            for j in [-1, 0, 1]:
                y = Y + j * PITCH
                pin = box(0.05, 11.39, y - 0.32, y + 0.32, *span(s - 0.32, s + 0.32))
                cuts.append(
                    box(2.86, 11.55, y - 0.36, y + 0.36, *span(s - 0.36, s + 0.36))
                )
                joint = cyl_x(0.21, 1.21, y, z(s), 1.85)
                if j < 1:
                    nets[j + 1].extend([pin, joint])
                else:
                    add(tag + "-SignalPin", pin + joint, 3)
                a = np.linspace(0, np.pi / 2, 21)
                path = (
                    [[19.39, y, z(s)]]
                    + [
                        [19.9 + rad * np.sin(h), y, z(s + rad * (1 - np.cos(h)))]
                        for h in a
                    ]
                )
                lane=24.55-j*1.45
                x=19.9+rad
                bend=2.65 if tag=="L1" and j==1 else 3.0
                path+=[[x,y+bend*(1-np.cos(h)),z(lane-shift[2]*sign-bend+bend*np.sin(h))] for h in a]
                path.append([x,(15 if lower else 35)-shift[1],z(lane-shift[2]*sign)])
                cable(tag+'-Lead-'+['GND','5V','PWM'][j+1],path,1.15,[1,4,3][j+1])
            add(tag + "-Header", header - union(cuts), 1)
            add(tag + "-Plug", plug - union(cuts), 6)
            radius = (1.12+.55*(3-i)) if lower and i<4 else 1.55+.56*(4-i)
            path = (
                [[0.05, Y + PITCH, z(s)]]
                + [
                    [
                        -0.08 - radius * np.sin(h),
                        Y + PITCH,
                        z(s + radius * (1 - np.cos(h))),
                    ]
                    for h in a
                ]
            )
            if lower:
                if i==4:
                    path=[[.05,Y+PITCH,z(s)]]+[[-.1-1.67*np.sin(h),Y+PITCH+1.67*(1-np.cos(h)),z(s)] for h in a]
                else:
                    path+=[[-.08-radius,Y+PITCH+1.6*(1-np.cos(h)),z(15.33-8.98-1.6+1.6*np.sin(h))] for h in a]
                if i==4:
                    path+=[[path[-1][0],11-shift[1]+7*t,z(s-.62*(3*t*t-2*t*t*t))] for t in np.linspace(0,1,16)]
                path.append([path[-1][0],24.0-shift[1],path[-1][2]])
            else:path.append([-.08-radius,Y+PITCH,z(12.5)])
            cable(tag+'-PWM-GPIO'+str(gpio),path,.45,5)
            table.append(
                [
                    side,
                    2 * i - 1,
                    tag,
                    "S" + str(idx),
                    gpio,
                    round(sign * s + shift[2], 3),
                    round(radius, 3),
                    round(rad, 3),
                    round(19.9 + rad + shift[0], 3),
                ]
            )
        for j in [-1, 0]:
            y = Y + j * PITCH
            net = ["GND", "5V"][j + 1]
            bus = tube(
                [[0.68, y + 0.73, z(col(1))], [0.68, y + 0.73, z(col(4))]],
                0.72,
                (1, 0, 0),
            )
            add(
                side + "-" + net + "-Rail",
                union(nets[j + 1] + [bus]),
                1 if j < 0 else 4,
            )
            path = (
                [[0.05, y, z(col(4))]]
                + [
                    [-0.08 - 3 * np.sin(h), y, z(col(4) + 3 * (1 - np.cos(h)))]
                    for h in a
                ]
                + [[-3.08, y, z(13.0)]]
            )
            if lower:
                rad=3.52
                lane=17.15 if j<0 else 15.33
                # Two 90-degree bends on the power input from the L2 end.
                path=[[.05,y,z(col(1))]]+[[-.08-rad*np.sin(h),y,z(col(1)+rad*(1-np.cos(h)))] for h in a]
                path+=[[-.08-rad,y+3*(1-np.cos(h)),z(lane-8.98-3+3*np.sin(h))] for h in a]
                h0=18.55 if j<0 else 16.5
                path+=[[-.08-rad,h0-shift[1]+3*np.sin(h),z(lane-8.98-3*(1-np.cos(h)))] for h in a]
                path.append([-.08-rad,h0-shift[1]+3,z(11.6-8.98)])
            cable(side+"-"+net+"-Feed",path,1.6,1 if j<0 else 4)
    (out/'traces.json').write_text(json.dumps(traces))
    emit("Lower-Shoe", carrier().translate([0, -33.67, 8.98]), 5, "STL")
    emit(
        "Lower-Tape",
        box(-1.75, 2.32, 21.87, T, C - 8.89, C + 8.89).translate([0, -33.67, 8.98]),
        3,
    )
    with (out / "routing.csv").open("w", newline="") as f:
        csv.writer(f).writerows(
            [
                [
                    "board",
                    "column_from_inner",
                    "joint",
                    "servo",
                    "GPIO",
                    "Z_offset",
                    "PWM_R",
                    "lead_R",
                    "exit_X",
                ],
                *table,
            ]
        )


def battery_wires(add):
    for i, z in enumerate((C - 6.4, C - 4.4)):

        def arc(x, y, r, a, b):
            return [
                [x + r * np.cos(h), y + r * np.sin(h), z]
                for h in np.radians(np.linspace(a, b, 21))
            ]

        front = (
            [[10, -6.55, z]]
            + arc(8, -3.55, 3, -90, -180)
            + arc(2, -1.55, 3, 0, 90)
            + arc(-0.85, 4.45, 3, -90, -180)
            + [[-3.85, 23.8, z]]
        )
        rear = (
            [[38, -6.55, z]]
            + arc(40, -3.55, 3, -90, 0)
            + arc(46, -2.55, 3, 180, 90)
            + arc(48.8, 3.45, 3, -90, 0)
            + [[51.8, 10, z]]
        )
        add("SwitchLead" + str(i), tube(front, 1.6, (0, 0, 1)), 4 if i else 1)
        add("PackLead" + str(i), tube(rear, 1.6, (0, 0, 1)), 4 if i else 1)
