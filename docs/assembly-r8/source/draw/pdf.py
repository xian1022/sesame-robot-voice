from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A3
import pymupdf
d=Path("docs/assembly-r8")
pdf=d/'Sesame-R8-Assembly.pdf'
c=canvas.Canvas(str(pdf),pagesize=A3,pageCompression=1)
c.setTitle('Sesame R8 | Assembly & Exploded Views')
for i,p in enumerate(sorted(d.glob('[0-9][0-9]-*.png'))):
 c.bookmarkPage(str(i));c.addOutlineEntry(p.stem,str(i))
 c.drawImage(str(p),0,0,*A3)
 c.showPage()
c.save()
doc=pymupdf.open(pdf)
assert len(doc)==12 and all(len(p.get_images())==1 for p in doc)
print(pdf.stat().st_size)
