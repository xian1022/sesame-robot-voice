from pathlib import Path
from carrier import frame,door,belly
from voice_pod import to_trimesh
for name,fn in [('Battery-Frame',frame),('Battery-Door',door),('Connector-Tray',belly)]:
    to_trimesh(fn()).export(Path(__file__).parent/'new'/(name+'.stl'))
