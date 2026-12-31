import sys; sys.path.insert(0,'/tmp/mera-media-/tools')
import mera_media as mm
from PIL import Image, ImageDraw
W,H=1080,1920; x=84
im=Image.new('RGB',(W,H),mm.BG); d=ImageDraw.Draw(im)
lg=mm.logo(360); im.paste(lg,(84,120),lg)
d.rounded_rectangle([x,330,x+150,392],radius=10,fill=mm.GROEN)
d.text((x+22,343),"POLL",font=mm.f(34,800),fill=mm.WIT)
d.text((x,430),"Uw ramen thuis:",font=mm.f(78,800),fill=mm.WIT)
d.text((x,520),"PVC of aluminium?",font=mm.f(78,800),fill=mm.LICHTGROEN)
d.text((x,630),"Of nog iets anders?",font=mm.f(40,600),fill=mm.GRIJS)
# twee schematische raamprofielen naast elkaar
for i,(lab,kl) in enumerate([("PVC",(232,232,228)),("ALUMINIUM",(120,126,124))]):
    cx=x+230+i*440; cy=900
    d.rectangle([cx-150,cy-170,cx+150,cy+170],fill=kl)
    d.rectangle([cx-118,cy-138,cx+118,cy+138],fill=(150,198,190))
    d.line([cx-118,cy,cx+118,cy],fill=kl,width=6) if False else None
    d.text((cx-d.textlength(lab,font=mm.f(30,700))/2,cy+195),lab,font=mm.f(30,700),fill=mm.LICHTGROEN)
opts=[("A","PVC"),("B","Aluminium"),("C","Hout of iets anders")]
y=1180
for l,t in opts:
    d.rounded_rectangle([x,y,W-x,y+100],radius=18,outline=(52,58,55),width=3,fill=(22,25,23))
    d.ellipse([x+24,y+20,x+84,y+80],fill=mm.GROEN); d.text((x+42,y+27),l,font=mm.f(38,800),fill=mm.WIT)
    d.text((x+110,y+29),t,font=mm.f(36,600),fill=mm.WIT); y+=124
d.text((x,y+10),"Antwoord via DM",font=mm.f(44,800),fill=mm.LICHTGROEN)
mm.voet(d,W,1680,x=84)
im.save(sys.argv[1],quality=92)
