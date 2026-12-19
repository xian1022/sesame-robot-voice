from pathlib import Path
import json,csv,numpy as np
s=Path('docs/assembly-r8/source');w=s.parent;v=s/'draw';audit=w/'audit'
def edit(p,*pairs):
 a=p.read_text(encoding='utf-8-sig')
 for x,y in pairs:a=a.replace(x,y)
 p.write_text(a,encoding='utf8')
import shutil,zipfile
pkg=s/'pkg'
for n in ('side-visibility.png','face-visibility.png'):shutil.copy(s/n,pkg/'images')
for p in w.glob('*.png'):
 if p.name[:2].isdigit() and int(p.name[:2])>=6:shutil.copy(p,pkg/'images')
shutil.copy(w/'lengths.csv',pkg)
p=pkg/'README.md'
if '語音版 R8' not in p.read_text(encoding='utf8'):edit(p,('R7','R8'),('R6 升級僅重印 01、02、16，洞洞板須依新版重排。','R7 升級重印 01、02、16。焊接順序沿用 R7，重新整理線束及固定位置。'),('試擺只限中位附近 ±15°，模型角度與韌體命令須另校正。','19 項動作按原命令掃描，先斷電逐步試擺，按實物校正。'),('固定端最近 0.15，最緊靜態訊號彎約 0.73。','前後線束最近約 0.45，同束活動芯線最近約 0.27，板端 PWM 最緊彎約 1.01。'),('## R8 的視角','''7. 下板四列線束中心距 1.60，芯距 1.45。01 與 02 中槽為 6.70 × 4.85。出槽後往機頭側讓約 0.4 避開螺絲。髖線落在活動線固定點下方，左低約 3.7，右低約 1.7。兩端固定，中間三芯分開成扇，避免活動彎被整段束緊。若為黏合排線，先確認能否採用此佈線，勿割傷絕緣。
8. 預先確認 24 條舵機芯線可順利就位。R7 原有插頭及固定座可沿用。實物轉軸、出線方向及膠厚不符時，勿強壓合蓋。右後髖在指向動作達 100°，先查上蓋周圍。線材的實際允許半徑須以供應商數據為準。

[內建動作表](images/11-Actions.png) ｜ [中槽截面與試裝](images/12-Fit.png)

## R8 的視角'''))
shutil.copy(pkg/'R6-Perfboard-A4.pdf',w)
for p in (pkg/'images').glob('*'):
 if not p.name[:2].isdigit():shutil.copy(p,w)
(w/'Build.md').write_text((pkg/'README.md').read_text(encoding='utf8').replace('](images/',']('),encoding='utf8')
with zipfile.ZipFile(pkg/'sesame-voice-print-package.zip','w',zipfile.ZIP_DEFLATED) as z:
 for p in pkg.rglob('*'):
    if p.is_file() and p.suffix!='.zip':z.write(p,p.relative_to(pkg).as_posix())
with zipfile.ZipFile('docs/assembly-r7/Sesame-R7-Print.zip') as z:
 print([p.name for p in (pkg/'stl').glob('*') if z.read('stl/'+p.name)!=p.read_bytes()])

