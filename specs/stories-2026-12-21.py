import sys, random; sys.path.insert(0,'/tmp/mera-media-/tools')
import mera_media as mm
from PIL import Image, ImageDraw, ImageFilter
W,H=1080,1920; x=84
# teaser Wat zit erin 06
im=Image.new('RGBA',(W,H),mm.BG+(255,))
src=Image.open('/tmp/w/full4.png').convert('RGBA')
obj=src.crop((460,640,1020,1380))
m=Image.new('L',obj.size,0); ImageDraw.Draw(m).rectangle([40,30,obj.width-40,obj.height-30],fill=255)
m=m.filter(ImageFilter.GaussianBlur(26)); obj.putalpha(m)
im.alpha_composite(obj,((W-obj.width)//2,700))
im.alpha_composite(mm.logo(360),(84,120))
d=ImageDraw.Draw(im)
d.rounded_rectangle([x,330,x+460,392],radius=10,fill=mm.GROEN)
d.text((x+22,343),"NIEUW IN ONZE FEED",font=mm.f(34,800),fill=mm.WIT)
d.text((x,430),"Wat zit er in een",font=mm.f(78,800),fill=mm.WIT)
d.text((x,520),"garagepoort?",font=mm.f(78,800),fill=mm.LICHTGROEN)
d.text((x,630),"WAT ZIT ERIN?  ·  06",font=mm.f(30,600),fill=mm.GRIJS)
mm.voet(d,W,1545,x=84)
im.convert('RGB').save('/tmp/w/story-wzi06.jpg',quality=92)
# quiz condens
im=Image.new('RGB',(W,H),mm.BG); d=ImageDraw.Draw(im)
lg=mm.logo(360); im.paste(lg,(84,120),lg)
d.rounded_rectangle([x,330,x+200,392],radius=10,fill=mm.GROEN)
d.text((x+22,343),"QUIZ",font=mm.f(34,800),fill=mm.WIT)
d.text((x,430),"Condens tússen",font=mm.f(78,800),fill=mm.WIT)
d.text((x,520),"de glasbladen?",font=mm.f(78,800),fill=mm.LICHTGROEN)
d.text((x,630),"Wat betekent dat volgens u?",font=mm.f(40,600),fill=mm.GRIJS)
cx,cy=W//2,880; g=(150,198,190); kl=(26,27,26)
d.rectangle([cx-110,cy-170,cx-84,cy+170],fill=g); d.rectangle([cx+84,cy-170,cx+110,cy+170],fill=g)
d.rectangle([cx-84,cy-170,cx+84,cy-146],fill=kl); d.rectangle([cx-84,cy+146,cx+84,cy+170],fill=kl)
random.seed(3)
for i in range(22):
    px=random.uniform(cx-72,cx+72); py=random.uniform(cy-40,cy+136); r=random.uniform(4,8)
    d.ellipse([px-r,py-r*1.2,px+r,py+r*1.2],fill=(170,214,222))
d.text((cx-200,cy+190),"BINNEN",font=mm.f(24,700),fill=mm.LICHTGROEN); d.text((cx+110,cy+190),"BUITEN",font=mm.f(24,700),fill=mm.LICHTGROEN)
opts=[("A","U verlucht te weinig"),("B","De afdichting is niet meer dicht")]
y=1150
for l,t in opts:
    d.rounded_rectangle([x,y,W-x,y+110],radius=18,outline=(52,58,55),width=3,fill=(22,25,23))
    d.ellipse([x+24,y+25,x+84,y+85],fill=mm.GROEN); d.text((x+42,y+32),l,font=mm.f(38,800),fill=mm.WIT)
    d.text((x+110,y+34),t,font=mm.f(36,600),fill=mm.WIT); y+=140
d.text((x,1440),"Antwoord via DM",font=mm.f(44,800),fill=mm.LICHTGROEN)
mm.voet(d,W,1545,x=84)
im.save('/tmp/w/story-quiz-condens.jpg',quality=92)
