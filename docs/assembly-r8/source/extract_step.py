import sys, os, re
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TDocStd import TDocStd_Document
from OCP.TCollection import TCollection_ExtendedString
from OCP.XCAFDoc import XCAFDoc_DocumentTool
from OCP.TDF import TDF_Label, TDF_ChildIterator
from OCP.TDataStd import TDataStd_Name
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.StlAPI import StlAPI_Writer
from OCP.TopLoc import TopLoc_Location
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib

step, outdir = sys.argv[1], sys.argv[2]
os.makedirs(outdir, exist_ok=True)
doc = TDocStd_Document(TCollection_ExtendedString("doc"))
r = STEPCAFControl_Reader()
r.SetNameMode(True)
r.ReadFile(step)
r.Transfer(doc)
st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())


def name(l):
    a = TDataStd_Name()
    if l.FindAttribute(TDataStd_Name.GetID_s(), a):
        return a.Get().ToExtString()
    return "?"


def kids(l):
    it = TDF_ChildIterator(l, False)
    out = []
    while it.More():
        out.append(it.Value())
        it.Next()
    return out


roots = [l for l in kids(st.Label()) if st.IsFree_s(l) and st.IsShape_s(l)]
print("roots", [name(r) for r in roots])
rows = []


def walk(label, loc, path, depth):
    if st.IsReference_s(label):
        ref = TDF_Label()
        st.GetReferredShape_s(label, ref)
        loc2 = loc.Multiplied(st.GetLocation_s(label))
        walk(ref, loc2, path + [name(label)], depth)
        return
    if st.IsAssembly_s(label):
        for c in kids(label):
            if st.IsComponent_s(c):
                walk(c, loc, path, depth + 1)
        return
    shp = st.GetShape_s(label).Moved(loc)
    b = Bnd_Box()
    BRepBndLib.Add_s(shp, b)
    if b.IsVoid():
        return
    mn = b.CornerMin()
    mx = b.CornerMax()
    x0, y0, z0, x1, y1, z1 = mn.X(), mn.Y(), mn.Z(), mx.X(), mx.Y(), mx.Z()
    rows.append(("/".join(path), (x0, y0, z0, x1, y1, z1), shp))


for r0 in roots:
    walk(r0, TopLoc_Location(), [name(r0)], 0)
print(len(rows))
w = StlAPI_Writer()
import collections

# group by top-level component (path[1]) for STL export
groups = collections.defaultdict(list)
for p, b, s in rows:
    parts = p.split("/")
    key = parts[1] if len(parts) > 1 else parts[0]
    groups[key].append((p, b, s))
from OCP.TopoDS import TopoDS_Compound
from OCP.BRep import BRep_Builder

with open(os.path.join(outdir, "index.txt"), "w") as f:
    for k, lst in groups.items():
        comp = TopoDS_Compound()
        bb = BRep_Builder()
        bb.MakeCompound(comp)
        B = [1e9, 1e9, 1e9, -1e9, -1e9, -1e9]
        for p, b, s in lst:
            bb.Add(comp, s)
            B = [min(B[i], b[i]) for i in range(3)] + [
                max(B[i + 3], b[i + 3]) for i in range(3)
            ]
        fn = re.sub(r"[^A-Za-z0-9_.-]+", "_", k) + ".stl"
        BRepMesh_IncrementalMesh(comp, 0.1, False, 0.3, True)
        w.Write(comp, os.path.join(outdir, fn))
        f.write(f"{fn}\t{len(lst)}\t" + " ".join(f"{v:.2f}" for v in B) + "\n")
