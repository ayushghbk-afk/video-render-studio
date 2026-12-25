# run 2026-12-25T08:11:04.126Z
import random, math, subprocess
from PIL import Image, ImageDraw, ImageFont
random.seed(7)
W,H,F,S = 720,1280,24,30
bg = Image.new('RGB',(W,H)); d = ImageDraw.Draw(bg)
for y in range(H):
    d.line([(0,y),(W,y)], fill=(14+30*y//H, 24+50*y//H, 48+60*y//H))
d.ellipse([500,170,590,260], fill=(220,225,210))
for base,amp,col in [(720,200,(38,60,86)),(850,150,(24,43,62)),(980,100,(13,27,38))]:
    pts = [(x, base-amp*abs(math.sin(x/170+base))-random.random()*14) for x in range(0,W+20,20)]
    d.polygon(pts+[(W,H),(0,H)], fill=col)
for x in range(0,W,26):
    h = random.randint(60,170); y = 1130+random.randint(-25,25)
    d.polygon([(x,y-h),(x-28,y),(x+28,y)], fill=(6,15,20))
d.rectangle([0,1125,W,H], fill=(6,15,20))
d.polygon([(280,1070),(360,1010),(440,1070)], fill=(20,14,14))
d.rectangle([300,1070,420,1140], fill=(34,24,22))
d.rectangle([340,1088,376,1118], fill=(255,190,90))
drops = [(random.random()*W, random.random()*H, random.choice([1,2,2,3])) for _ in range(450)]
cmd = ['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(F),'-i','-',
       '-f','lavfi','-i',f'anoisesrc=color=pink:amplitude=0.5:duration={S}',
       '-af','highpass=f=400,lowpass=f=6000,afade=t=in:d=1,afade=t=out:st=29:d=1',
       '-c:v','libx264','-crf','23','-pix_fmt','yuv420p','-c:a','aac','-shortest','video.mp4']
p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
font = ImageFont.load_default(size=54)
for i in range(F*S):
    im = bg.copy(); d = ImageDraw.Draw(im)
    for x,y,s in drops:
        yy = (y+i*H*s*12/(F*S)) % H
        d.line([(x,yy),(x-3*s,yy+12*s)], fill=(110+20*s,130+20*s,165+20*s))
    if i >= F*24:
        for k,t in enumerate(['Enjoyed the rain?','LIKE & SHARE','SUBSCRIBE']):
            d.text((360,400+k*90), t, font=font, fill='white', anchor='mm', stroke_width=3, stroke_fill='black')
    p.stdin.write(im.tobytes())
p.stdin.close()
if p.wait() != 0:
    raise SystemExit('ffmpeg failed')
