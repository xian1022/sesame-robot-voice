from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
import sys
W=Path(__file__).parent
D=Path('docs/assembly-r8')
ink='#142F48';sub='#486378';line='#BBCEDA';accent='#006C76';orange='#BF571D';bg='#F6F9FB'
names=['Assembly','Exploded','Voice','Chassis','Legs','Solder','Carrier','Battery','Wiring','Motion','Actions','Fit']
def txt(x,y,s,size=32,color=ink,anchor='lm',bold=False):
 font=ImageFont.truetype('C:/Windows/Fonts/'+('msjhbd.ttc' if bold else 'msjh.ttc'),round(size*2))
 box=c.textbbox((round(x*2),round(y*2)),s,font=font,anchor=anchor)
 if box[0]<0 or box[2]>3360:print('overflow',s,box)
 c.text((round(x*2),round(y*2)),s,font=font,fill=color,anchor=anchor)
def ln(points,col=line,width=2):
 c.line([(int(x*2),int(y*2)) for x,y in points],fill=col,width=round(2*width))
def dot(x,y,r=6,col=orange):
 c.ellipse(((x-r)*2,(y-r)*2,(x+r)*2,(y+r)*2),fill=col,outline='white',width=3)
def pic(f,x,y,w):
 m=Image.open(W/(f+'.png'));a=round(2*w);b=round(m.height*a/m.width)
 m=m.resize((a,b),Image.Resampling.LANCZOS)
 im.paste(m,(round(x*2),round(y*2)),m)
def start(i,title,en,brief):
 global im,c,num
 num=i
 im=Image.new('RGB',(3360,4752),bg);c=ImageDraw.Draw(im)
 txt(80,70,'SESAME    /    VOICE    R8',31,accent,bold=True)
 txt(1600,70,en+'      /      '+str(i).zfill(2),26,sub,'rm',True)
 ln([(80,113),(1600,113)],ink,3)
 txt(80,187,title,65,ink,bold=True)
 txt(80,267,brief,30,sub)
 ln([(80,2262),(1600,2262)])
 txt(80,2310,'R8    /    數位裝配參考圖     •     尺寸單位 mm     •     示意配色，請勿按圖量取尺寸',24,sub)
 txt(1600,2310,f'{i}    /    12',26,accent,'rm',True)
def save():
 im.save(D/f'{num:02d}-{names[num-1]}.png',dpi=(287,287))
 im.resize((630,891),Image.Resampling.LANCZOS).save(W/f'p{num}.png')
def label(side,y,title,detail,pt,edge=475):
 x=80 if side==0 else 1600
 a='lm' if not side else 'rm'
 end=edge if not side else 1680-edge
 txt(x,y-32,title,31,ink,a,True)
 txt(x,y+32,detail,24,sub,a)
 ln([(x,y),(end,y),pt],accent,1.8);dot(*pt)
def strip(y,title,info):
 ln([(80,y),(1600,y)])
 txt(80,y+49,title,31,accent,bold=True)
 txt(80,y+102,info,27,sub)
def specs(y,items):
 for i,(title,d) in enumerate(items):
    x=80+i*510
    txt(x,y,title,29,accent,bold=True)
    txt(x,y+53,d,27,ink)
start(1,'整機組裝圖','ASSEMBLY','站立姿態，機頭朝左前方。上方為語音盒，正面為 OLED，電源開關位於機身後斜面。')
pic('hero',135,355,1410)
ln([(80,1430),(1600,1430)])
for i,(f,name) in enumerate([('front','正視圖'),('side','左視圖'),('back','後視圖')]):
 pic(f,93+i*510,1500,462)
 txt(324+i*510,1960,name,32,ink,'mm',True)
ln([(80,2020),(1600,2020)])
specs(2090,[('站姿外形約 135 × 131 × 120','前後長度 × 左右寬度 × 全高'),('16 種列印件，共 17 件','機身含座 6、語音盒 3、腿部 8'),('動力配置','每腿各有髖、膝舵機 1 顆')])
txt(80,2208,'表情使用韌體內的待機圖樣。外形尺寸含腿部與按鍵，會隨姿態改變。',26,sub)
save()
start(2,'整機爆炸圖','EXPLODED VIEW','零件沿裝配層分開顯示。數字對應列印檔，四腿以機器人本身的左右側命名。')
pic('exp',80,326,1520)
def ep(x,y):return (80+x*1520/680,326+y*1520/680)
for s,y,ttl,d,x,h in [(0,400,'05   語音盒蓋板','上方四顆螺絲固定',290,53),(1,430,'06   停止鍵壓條','位於蓋板內側',350,98),(0,590,'ESP32-S3','天線朝前，USB 朝後',287,142),(1,620,'喇叭與功放','下層前喇叭、後功放',389,180),(0,773,'04   語音盒底座','出音溝朝下',294,238),(1,813,'03   機身上蓋','從內側鎖入底座',368,322),(0,930,'OLED 顯示器','對準前方臉窗',232,326)]:
 label(s,y,ttl,d,ep(x,h),500)
def tag(title,pt,b,anchor='mm'):
 x,y=b
 ln([pt,b],accent,2);dot(*pt)
 f=ImageFont.truetype('C:/Windows/Fonts/msjhbd.ttc',53)
 box=c.textbbox((x*2,y*2),title,font=f,anchor=anchor)
 c.rounded_rectangle((box[0]-17,box[1]-10,box[2]+17,box[3]+13),radius=12,fill=ink)
 c.text((x*2,y*2),title,anchor=anchor,fill='white',font=f)
for lab,x,y,bx,by in [('07   R1',191,398,354,1072),('09   R3',19,529,170,1710),('08   R2',463,348,1195,945),('10   R4',588,437,1480,1080),('11   L1',208,536,426,1624),('13   L3',88,694,411,1947),('12   L2',482,463,1310,1435),('14   L4',659,619,1420,1936),('01   內框',365,474,1120,1550),('02   底蓋',364,586,1010,1640),('16   接頭盒',340,650,1050,1872),('控制與供電',342,406,995,1207),('電池',363,540,1110,1702)]:
 tag(lab,ep(x,y),(bx,by))
strip(2066,'裝配順序    /    先完成子組件，再合併機身','先試配舵盤並校正舵機，再裝四腿和內框。完成電源及語音盒乾裝、測試開關與走線後，再鎖上、下蓋。')
txt(80,2220,'圖中銅色件為緊固件或墊材。爆炸間距僅用來分辨零件，請依第 3–8 頁確認細節。',24,sub)
save()
start(3,'語音盒分解圖','VOICE POD','機頭在左、USB 在右。先安裝下層喇叭及功放，再放入開發板，最後裝上蓋板。')
pic('pod',452.5,326,775)
def pp(x,y):return (452.5+x*775/401,326+y*775/401)
for s,y,ttl,d,x,h in [(0,408,'05   蓋板與耳朵','外側朝上，前端有兩耳',79,119),(1,380,'蓋板螺絲 × 4','M2 × 5，從上往下鎖',352,55),(0,610,'防塵網與密封圈','Ø7 網槽，泡棉圈厚 1',116,217),(1,612,'停止鍵','6 × 6 × 7，按帽朝上',225,196),(0,817,'麥克風模組','PCB 聲孔朝上對準 Ø2 孔',112,277),(1,820,'06   按鍵壓條','跨過按鍵底面，避開四腳',230,274),(0,1040,'定位泡棉','壓住金屬罩，避開天線',107,354),(1,1010,'壓條螺絲 × 2','M2 × 5，從下往上鎖',232,336),(0,1260,'ESP32-S3','後端貼牆，垂直放入',115,471),(1,1230,'USB 接頭','插頭外殼須另試配',340,466),(0,1465,'4020 腔體喇叭','40 × 20 × 9.5 以內，朝下',92,612),(1,1430,'MAX98357A 功放','不裝排針或端子台',308,580),(0,1640,'喇叭密封圈','連續一圈，厚 1',91,664),(1,1615,'功放薄膠','預留厚 0.4',323,620),(1,1800,'04   底座','下方出音溝保持通暢',343,744)]:
 label(s,y,ttl,d,pp(x,h),429)
ln([(80,1940),(1600,1940)])
pic('under',83,1970,546);pic('well',847,1970,546)
txt(645,2025,'蓋板底面',28,accent,bold=True);txt(645,2080,'壓條居中',24,sub);txt(645,2121,'收音孔對心',24,sub)
txt(1400,2025,'底座俯視',28,accent,bold=True);txt(1400,2080,'左側為前',24,sub);txt(1400,2121,'右側為後',24,sub)
save()
start(4,'機身與電源分解圖','CHASSIS','左為機頭，右為機尾。從機身上蓋內側鎖入四顆 M2 × 5，將 03 固定到 04。')
pic('body',410,330,860)
def bp(x,y):return (410+x*860/441,330+y*860/441)
for s,y,ttl,d,x,h in [(0,396,'03   機身上蓋','前側為外擴臉窗',186,88),(1,405,'KCD1 船型開關','從後斜面裝入，試壓彈片',384,43),(0,574,'OLED 顯示器','貼合前側斜面，先對正像素區',31,87),(1,618,'底座螺絲 × 4','M2 × 5，頭部位於上蓋內側',274,176),(0,732,'SS34 × 2 及 PH 接頭','接頭留在機身，拆蓋時可拔開',172,181),(0,894,'電解電容 × 2','橫放，含公差 Ø8.5 × 17.5',157,222),(1,820,'MP1584EN','控制及語音模組降壓板',243,226),(0,1041,'LM2596','舵機供電用降壓板',154,325),(1,1070,'分壓電阻 × 2','依實際電池監測配置安裝',231,371),(0,1204,'15   右板與固定座','焊接與裝配見第 6、7 頁',133,436),(1,1219,'LOLIN S2 Mini','USB 端朝機尾',313,419),(0,1414,'01   機身內框','確認線束避開舵機轉軸',100,540),(1,1585,'2S 電池組','14500，詳見第 8 頁',247,636),(0,1826,'02   底蓋','下方另裝 16 號接頭盒',132,739),(1,1830,"16   接頭盒","開口向上，詳見第 8 頁",238,782)]:
 label(s,y,ttl,d,bp(x,h),390)
ln([(80,1947),(1600,1947)])
pic('frame',64,1967,536);pic('roof',870,1970,509)
txt(555,2018,'內框俯視',28,accent,bold=True);txt(555,2074,'上層為右板',24,sub);txt(555,2116,'右為 S2',24,sub)
txt(1395,2017,'上蓋內側',28,accent,bold=True);txt(1395,2070,'中間穿線槽',24,sub);txt(1395,2112,'四點鎖附',24,sub)
save()
start(5,'四腿位置與關節分解圖','LEGS','俯視圖的機頭朝上。依機器人自身方向分左右，請勿將列印檔再次鏡像。')
pic('plan',414,393,852)
txt(840,343,'▲   機頭方向',29,accent,'mm',True)
for s,y,title,info,target in [(0,525,'左前腿','11   L1 上肢     /     13   L3 腳部',(628,615)),(1,525,'右前腿','07   R1 上肢     /     09   R3 腳部',(1052,615)),(0,1046,'左後腿','12   L2 上肢     /     14   L4 腳部',(614,992)),(1,1046,'右後腿','08   R2 上肢     /     10   R4 腳部',(1066,992))]:
 label(s,y,title,info,target,411)
ln([(80,1271),(1600,1271)])
txt(80,1335,'左前腿分解示例',38,ink,bold=True)
txt(1600,1335,'髖部 → 上肢 → 膝部 → 腳部',29,sub,'rm')
pic('leg',179,1430,1322)
for x,lab in [(233,'髖部舵機'),(585,'11   L1 上肢'),(1010,'膝部舵機'),(1405,'13   L3 腳部')]:
 txt(x,1413,lab,27,accent,'mm',True)
for x1,x2,y in [(80,130,1610),(337,410,1610),(809,878,1795),(1166,1330,1814)]:
 for xx in range(x1,x2-10,17):ln([(xx,y),(xx+9,y)],sub,2)
txt(83,1959,'裝配前先將舵機回中，再試配舵盤。',29,ink,bold=True)
txt(83,2015,'確認 L1、L3 字樣及走線方向，',27,sub)
txt(83,2061,'其餘三腿依上方編號配對。',27,sub)
ln([(80,2154),(1600,2154)])
txt(80,2205,'舵機外形沿用原廠 SG90 模型。安裝 MG90S 前請核對耳座、軸高與出線口。螺絲數量以實物及 BOM 為準。',25,sub)
save()


from csv import DictReader
pins={r['joint']:r for r in DictReader(open(W.parent/'routing.csv'))}
start(6,'3 × 7 cm 洞洞板裁切與焊接','SERVO DISTRIBUTION','從機尾看插頭面，再從機頭看焊錫面。翻板時保持訊號排朝上，L 裝下層，R 裝上層。')
for rev in (0,1):
 y=370+713*rev
 txt(80,y,['A    插頭面   /   朝機尾','B    焊錫面   /   朝機頭'][rev],39,accent,bold=True)
 txt(1600,y,['第 1、3、5、7 欄插針，其餘三欄留空','兩條匯流線跨過空欄，訊號腳各自焊線'][rev],27,sub,'rm')
 for pos,side in enumerate(('RL' if rev else 'LR')):
    x=80+780*pos
    seq=[side+str((2,4,3,1)[i//2]) if i%2==0 else 'IN' for i in range(7)]
    if (side=='L')!=bool(rev):seq.reverse()
    txt(x,y+80,('左板  L   /   腹盒' if side=='L' else '右板  R   /   內框')+'      ↑  上緣',30,ink,bold=True)
    c.rounded_rectangle((2*x,2*(y+135),2*(x+735),2*(y+545)),radius=32,fill='#D9EDE9',outline=accent,width=3)
    for j,(s,col) in enumerate([('PWM',orange),('+5 V','#BE3441'),('GND',ink)]):
        yy=y+293+j*100
        txt(x+18,yy,s,27,col,bold=True)
        if j and rev:ln([(x+141,yy),(x+675,yy)],col,13)
        for n,k in enumerate(seq):
            xx=x+141+89*n
            if not j:
                txt(xx,y+181,k if k!='IN' else '空',29,ink,'mm',True)
                txt(xx,y+226,('' if k=='IN' else pins[k]['servo']),22,sub,'mm')
            if k=='IN':
                dot(xx,yy,13,'#859C9B');continue
            dot(xx,yy,30,col)
            txt(xx,yy,('NC' if k=='IN' and not j else ['G'+pins.get(k,{}).get('GPIO',''),'+','-'][j]),22,'white','mm',True)
strip(1692,'01    備板與定位','原板取兩片 7 欄 × 3 排，約 17.78 × 7.62 × 1.60。孔距 2.54，隔欄插針後中心距 5.08。灰點不插針。')
strip(1831,'02    焊接順序','電源在 L2、R1 欄的針尾接入，中排紅線為正，下排為地。G 代表 GPIO，S 代表韌體通道。R3 接 G10，R4 接 G8。')
strip(1970,'03    電源分配','兩板分別接舵機降壓板 A 的 5 V 與 GND，與控制器共地。勿並接兩路降壓正端，勿從 USB 或 S2 取舵機電源。')
strip(2109,'04    斷電驗收','拔除模組與舵機。逐一量通 8 條訊號線及兩板各自的電源排，確認訊號彼此隔離、電源正負無短路，再核對插頭極性。')
save()
start(7,'固定座與線束安裝','CARRIER & HARNESS','15 號固定座印兩件。先穿線再插接，走線見第 9 頁。線端為預留路徑，焊盤位置依實物核對。')
txt(80,370,'A    上層 R 板    /    固定座分解，插頭朝機尾',33,accent,bold=True)
pic('cards',183,405,1314)
txt(80,1068,'B    下層 L 板    /    腹盒俯視，機頭朝左，上方是機器人右側',33,accent,bold=True)
pic('wire',365,1100,950)
strip(1720,'01    修整焊腳','焊腳露出板背 1.20，焊錫包絡 Ø1.85 × 1.00，匯流線 Ø0.72。訊號線外徑 0.45，最緊彎約 1.01，須試配。')
strip(1846,'02    插頭與出線','插頭寬 2.50、高 7.56、長 14，舵機單線 Ø1.15，先退殼穿線。電源主線 Ø1.30，SM 段 Ø1.60。')
strip(1972,'03    落座與固定','上層座底用 0.10 薄膠，下層用 0.20。定位凸點對齊空欄，沿底邊點絕緣膠。先試配，機外插好再裝。')
strip(2098,'04    最後放入降壓板','相鄰插頭淨距 2.58，上層底部 0.93，頂部 0.89。先量降壓板背焊腳與插頭尺寸。若壓線或翹起，請勿強行合蓋。')
save()

start(8,'電池與接頭盒','BATTERY & CONNECTORS','機頭在左。電池由下方裝入 01，線材穿過 02。深色為 SM 兩芯對插包絡，白色為另一路三芯插頭。')
pic('cell',90,340,960)
txt(1070,435,'電池組    /    14500',34,accent,bold=True)
txt(1070,502,'2S   7.4 V     50 × 28 × 14',30,ink)
txt(1070,561,'出線端朝機尾，先試裝等尺寸樣塊。',25,sub)
txt(1070,703,'02    穿線底蓋',34,accent,bold=True)
txt(1070,766,'大孔穿入電池插頭，小孔留給轉接線。',25,sub)
txt(1070,825,'收線後檢查孔緣，避免割傷絕緣。',25,sub)
txt(1070,961,'16    接頭收納盒',34,accent,bold=True)
txt(1070,1024,'開口朝上，右壁與內側兩肋貼膠。',25,sub)
ln([(80,1126),(1600,1126)])
pic('bay',80,1180,830)
txt(965,1230,'接頭盒斜視    /    機頭在左',33,accent,bold=True)
txt(965,1320,'SM 兩芯對插預留 28 × 9 × 8',29,ink)
txt(965,1390,'白色三芯預留 12 × 10 × 6',29,ink)
txt(965,1470,'分開收納，另核對卡扣及線長。',27,sub)
txt(965,1536,'線束按假設建模，餘線須實量。',27,sub)
strip(1660,'01    先確認商品','選項為 1600 mAh，主圖標示 1000 mAh 與 20C。以收到的電池規格書為準，不依圖片推算續航或放電電流。')
strip(1806,'02    機械驗收','用可拆薄膠沿右壁和兩肋固定，壓合後厚 0.20。檢查線束不受夾、接頭不鬆脫、電池不晃動，再低速確認腿部及離地間隙。')
strip(1952,'03    接線前斷電','先確認 SM 對插極性、保護板與電流額定。白色三芯用途須由賣家確認，未確認前保持絕緣，不接機器人。')
strip(2098,'04    充電與維護','拆下接頭盒後斷開電池。只用電池供應商確認相容的充電器，不靠插頭外觀判斷。若包膜受損或異常發熱，立即停用。')
save()

start(9,'腹盒穿線與上層分流','CABLE ROUTING','拆去外殼和電池看線路。左板有兩組上行線束，分別走電池旁的前槽及髖舵機間的中槽。')
pic('routes',80,330,1520)
ln([(80,1100),(1600,1100)])
pic('rise',80,1150,865)
txt(996,1200,'L 板    /    機頭朝左',32,accent,bold=True)
for j,s in enumerate(['前槽    4 條訊號與 2 條供電線','穿過底蓋與內框，接控制及降壓板。','中槽    4 組三芯舵機線','上行後沿機內分向左前及左後腿。','R 板位於上層，直接分到右側。','髖部活動彎在殼外，見下一頁。']):txt(996,1280+65*j,s,27,ink if j in [0,2] else sub)
strip(1740,'01    斷電並標記','每組三芯先拍照標記訊號、正極、地及卡扣方向。孔道寬度有限，整顆 3P 插頭無法穿過，先退端子並分別保護。')
strip(1900,'02    由舵機端往腹盒穿','修掉孔緣毛邊，逐芯下穿中槽。確認卡舌回扣與極性才插上 L 板，前槽由下往上穿。若端子過不去，請勿硬拉。')
strip(2060,'03    確認線長再固定','固定座先乾裝。避免線跨接縫、壓住電池或伸入腿根。多餘原廠線尚未計入，實量並規劃收納後才合蓋。')
save()
start(10,'髖部活動彎與試裝角度','MOTION CHECK','每腿分開掃描髖與膝各 0–180°，間隔 1°。角度為模型座標，不能直接當作舵機指令。')
pic('loop',80,330,920)
txt(1020,413,'膝舵機的三芯線',36,accent,bold=True)
for j,s in enumerate(['固定端貼在上蓋側邊，活動端','固定於上肢，沿外側落到膝部。','兩點之間每芯留 29.5 mm。','讓線彎自然張開，避開轉軸，','不要把束帶綁在彎曲區。','裝配後確認螺絲仍可拆卸。']):txt(1020,520+j*68,s,29,sub)
ln([(80,1080),(1600,1080)])

txt(80,1170,'韌體髖角範圍    /    含站姿及過渡',39,ink,bold=True)
for j,(lab,l,h) in enumerate([('左前 L1',0,90),('右後 R2',0,100),('右前 R1、左後 L2',90,180)]):
 y=1260+106*j
 txt(80,y,lab,30,sub)
 ln([(400,y),(1480,y)],line,12)
 ln([(400+6*l,y),(400+6*h,y)],accent,16)
 for z in sorted({0,l,h,180}):txt(400+6*z,y+40,str(z)+'°',24,ink,'mm')
strip(1590,'01    19 項動作的估算結果','最長端距比活動段短 5.46。最小中心彎曲半徑約 3.22，對腳件最小間隙約 1.16。線長差無法換算實際拉力。')
strip(1750,'02    前後線束與同束芯線','前後兩束線最近約 0.45。三芯分開走弧，最小芯線淨距約 0.27。不要將活動段整段捆緊，避免扭曲或拉扯。')
strip(1910,'03    右後腿需特別檢查','指向動作時右後髖達 100°，線對上蓋估計僅餘 0.78。先斷電試擺，實測出線位置與角度，再分段試動。')
strip(2070,'04    保留原韌體角度','只檢查內建動作涉及的範圍。任意角度、微調及裝反舵盤均可能超出範圍。實物夾磨、折線或卡頓就停止。')
save()
start(11,'19 項原廠動作逐一複核','FIRMWARE REPLAY','單位為度。表內為韌體命令範圍，含起始與回程。最右欄為活動彎三芯間的最小估計淨距，單位 mm。')
actions=list(DictReader(open(D/'audit/actions.csv',encoding='utf-8-sig')))
labels='前進 後退 左轉 右轉 休息 站立 揮手 跳舞 游泳 指向 伏地挺身 鞠躬 賣萌 搞怪 蠕動 搖擺 聳肩 裝死 螃蟹'.split()
columns=['L1','L2','R1','R2','L3','L4','R3','R4']
for i,label in enumerate(['動作']+labels):
 y=390+76*i
 if i%2==0:c.rectangle((154,(y-35)*2,3200,(y+35)*2),fill='#E3EFF1')
 txt(98,y,label,27,ink,bold=True)
 if i:row=actions[i-1]
 for j,key in enumerate(columns):
    t=row[key].split('-') if i else [key]
    txt(364+139*j,y,'–'.join(dict.fromkeys(t)),25,accent if j<4 else ink,'mm',not i)
 txt(1526,y,('芯距' if not i else '%.3f'%float(row['strand_gap'])),25,accent,'mm',True)
strip(1920,'01    讀表','左、右各 1 和 2 為前後髖，3 和 4 為前後膝。站立由休息起算，其他動作由站姿起算。行走與轉向各取兩循環。')
strip(2070,'02    判讀','673 次寫入，逐度檢查 31,347 個姿態，另用三種假設速度模擬同步過渡。未測得實體角度，勿當作任意行程許可。')
save()
start(12,'穿線尺寸與試裝順序','FIT CHECK','下圖由上往下看左側中槽的直線段，機頭朝左。圓圈為線皮外徑，依實際線色和腳位核對極性。')
scale=152
x0=330;y0=462
c.rectangle((x0*2,y0*2,(x0+6.7*scale)*2,(y0+4.85*scale)*2),outline=ink,width=8)
for j,n in enumerate(['L1','L3','L4','L2']):
 x=x0+(.95+j*1.60)*scale
 txt(x,385,n,32,accent,'mm',True)
 for i,(lab,col) in enumerate([('PWM','#AD5A10'),('5V','#BA3245'),('GND','#203C57')]):
    y=y0+(.999999+i*1.45)*scale
    dot(x,y,.575*scale,col)
    txt(x,y,lab,30,'white','mm',True)
txt(839,1280,'內框與底蓋通道 6.70 × 4.85    /    單芯外徑 1.15    /    非等比例裁線圖',30,accent,'mm',True)
strip(1360,'01    穿線前','中槽前後列距 1.60，三芯中心距 1.45。先用同線徑樣線確認端子可逐一通過。插頭退殼前需記錄各芯位置。')
strip(1520,'02    左側避開螺絲','線束出槽後向機頭側微移約 0.4，再回到髖旁固定點。勿將線皮壓在螺絲或上下蓋接縫內。')
strip(1680,'03    固定髖線','由機身上方看，髖舵機固定線彎頂低於活動彎起點，左側約低 3.7、右側約低 1.7。實際端點以舵機出線口為準。')
strip(1840,'04    活動彎','先量兩固定點間的線段，站姿三芯自然分開成扇形，中段最寬。勿以束帶箍死，先確認線材可獨立撓曲。')
strip(2000,'05    確認再合蓋','逐腿確認站姿、休息、步態兩端與指向。依序核對螺絲、腳件、關節和插頭。試擺無碰擦後再檢查電源和實際轉角。')
save()
