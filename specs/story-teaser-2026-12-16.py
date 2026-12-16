import sys; sys.path.insert(0,'/tmp/mera-media-/tools')
import mera_media as mm
from PIL import Image, ImageDraw
S=sys.argv[1]; W,H=1080,1920
im=Image.new('RGBA',(W,H),mm.BG+(255,))
src=Image.open(S+'/full4.png').convert('RGBA')
obj=src.crop((150,600,960,1500))  # object region in 1080x1920 frame
obj=obj.resize((int(obj.width*0.92),int(obj.height*0.92)))
from PIL import ImageFilter
m=Image.new('L',obj.size,0); ImageDraw.Draw(m).rectangle([50,30,obj.width-50,obj.height-30],fill=255)
m=m.filter(ImageFilter.GaussianBlur(28)); obj.putalpha(m)
im.alpha_composite(obj,((W-obj.width)//2,700))
im.alpha_composite(mm.logo(360),(84,120))
d=ImageDraw.Draw(im); x=84
d.rounded_rectangle([x,330,x+440,392],radius=10,fill=mm.GROEN)
d.text((x+22,343),"VANAVOND OM 18:13",font=mm.f(34,800),fill=mm.WIT)
d.text((x,430),"Nieuwe ramen:",font=mm.f(78,800),fill=mm.WIT)
d.text((x,520),"wat gebeurt er binnen?",font=mm.f(72,800),fill=mm.LICHTGROEN)
d.text((x,620),"WAT ZIT ERIN?  ·  02  ·  nieuw in onze feed",font=mm.f(30,600),fill=mm.GRIJS)
mm.voet(d,W,1545,x=84)
im.convert('RGB').save(sys.argv[2],quality=92)
