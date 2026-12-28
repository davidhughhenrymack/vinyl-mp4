"""Build beat-synced type animation and composite the DSNK vertical edits."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from functools import lru_cache
import argparse
import math
import subprocess
import sys

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("release", type=int, choices=(1, 2))
parser.add_argument("--audio", help="Original MP3 (defaults to the full render's audio)")
parser.add_argument("--video", help="Full 1080p DSNK render")
parser.add_argument("--proof", action="store_true")
args = parser.parse_args()
N = args.release
bpm, start, source, gif, color, second, cards = {
    1: (138,73.088,'Fuck-Me-Im-Horny-DSNK-Phrase-Sync.mp4',13,'#38ffe6','#ff53bc',[
        ('one drink','then home'),('me','2 hours later'),('FUCK ME','I’M HORNY'),('138 BPM','of bad decisions'),('vocals by','Sartana'),('FUCK ME','I’M HORNY')]),
    2: (144,43.378,'Yes-Im-a-Kunt/DSNK-Yes-Im-a-Kunt.mp4',22,'#ffa0f9','#78efff',[
        ('they said','tone it down'),('so i turned','it up'),('YES I’M','A KUNT'),('144 BPM','from Truckee'),('vocals by','Kuntress'),('YES I’M','A KUNT')]),
}[N]
source = args.video or source
mp3 = args.audio or source
Path("promo").mkdir(exist_ok=True)
beat=60/bpm
dur=32*beat
ink='#10091d'
starts=[0,4,8,16,20,24,32]
@lru_cache(None)
def font(size,face='BlackItalic'):
    return ImageFont.truetype(str(Path.home()/f'Library/Fonts/Montserrat-{face}.ttf'),size)
def star(draw,x,y,r,c):
    pts=[(x+math.cos(i*math.pi/4)*r*(.23 if i%2 else .76),
          y+math.sin(i*math.pi/4)*r*(.23 if i%2 else 1)) for i in range(8)]
    draw.polygon(pts,fill=c,outline=ink,width=3)
def label(d,x,y,text,size,fill,edge,face='BlackItalic'):
    f=font(size,face)
    l,t,r,b=f.getbbox(text)
    pt=(round(x-(l+r)/2),round(y-(b+t)/2))
    d.text((pt[0]+4,pt[1]+8),text,font=f,fill=ink,stroke_width=edge+2,stroke_fill=ink)
    d.text(pt,text,font=f,fill=fill,stroke_width=edge,stroke_fill=ink)
def poster(b):
    im=Image.new('RGBA',(1080,1920))
    d=ImageDraw.Draw(im)
    j=max(i for i,v in enumerate(starts[:-1]) if b>=v)
    age=b-starts[j]
    title=j in (2,5)
    step=2 if not title else 4
    selected=int(age>=step)
    pop=max(0,1-(age%step)*1.8)**2
    for k,line in enumerate(cards[j]):
        active=k==selected
        size=min(144 if title else 111,int(80000/font(100).getlength(line)))
        if active: size=round(size*(1.02+.085*pop))
        else: size=round(size*.92)
        label(d,509,266+k*146+(0 if title else 13),line,size,
              (second if j==5 else color) if active else 'white',10)
    for x,y,r in [(100,188,42),(934,487,30),(897,527,18)]:
        star(d,x,y,r*(1+.23*math.sin(b*3.14+x)), 'white' if r==42 else second)
    # A chrome portable player with a live progress bar.
    x,y=122,1374
    d.rounded_rectangle((x+4,y+11,x+788,y+206),49,fill=ink)
    d.rounded_rectangle((x,y,x+784,y+195),48,fill='#8e84bf',outline=ink,width=8)
    d.rounded_rectangle((x+9,y+8,x+775,y+176),40,fill='#ede8ff',outline='white',width=6)
    d.rounded_rectangle((x+22,y+20,x+762,y+165),31,fill='#18112e',outline='#686099',width=5)
    d.rounded_rectangle((x+37,y+32,x+145,y+148),23,fill=color,outline='white',width=3)
    d.polygon([(x+72,y+59),(x+72,y+120),(x+120,y+90)],ink)
    d.text((x+170,y+68),'@its_dsnk',font=font(63),fill='white',anchor='lm')
    d.text((x+173,y+128),'SoundCloud  /  YouTube',font=font(33,'Bold'),fill=color,anchor='lm')
    for h in range(8):
        top=91-abs(math.sin(h*4+b*1.7))*37-23*(1-b%1)
        d.rectangle((x+592+h*18,y+top,x+602+h*18,y+98),fill=second if h>4 else color)
    d.line((x+64,y+179,x+720,y+179),ink,8)
    tip=x+64+656*b/32
    d.line((x+64,y+179,tip,y+179),second,6)
    d.ellipse((tip-11,y+168,tip+11,y+190),fill='white',outline=ink,width=4)
    return im

# Keep both the spindle and captions clear of the sticker.
sticker='scale=390:-2' if N==1 else 'scale=375:375,colorkey=0x000000:0.055:0.04'
graph=rf"""[0:v]crop=450:800:0:140,scale=1080:1920,setsar=1[noise];
[1:v]crop=1080:1080:0:420,scale=962:962,format=yuva420p,geq=lum=lum(X\,Y):cb=cb(X\,Y):cr=cr(X\,Y):a=clip(480-hypot(X-481\,Y-481)\,0\,1)*255[disc];
[noise][disc]overlay=59:461[scene];
[2:v]format=rgba,{sticker}[gif];
[scene][gif]overlay=x='75+12*sin(4*t)':y='{1090 if N==1 else 1040}+15*cos(2*PI*t/{beat})':enable='between(t,{8*beat},{16*beat})+gte(t,{24*beat})'[mix];
[mix][3:v]overlay=0:0:shortest=1[out]"""
cmd=['ffmpeg','-y','-v','error','-ss',str(start),'-i',source,'-i',f'promo/DSNK00{N}-Vertical.mp4',
     '-ignore_loop','0','-stream_loop','-1','-i',f'src/vinyl_mp4/gifs/y2k_{gif}.gif',
     '-f','rawvideo','-pix_fmt','rgba','-s','1080x1920','-r','30','-i','pipe:0',
     '-ss',str(start),'-i',mp3,'-filter_complex',graph,'-map','[out]','-map','4:a','-t',str(dur),
     '-c:v','libx264','-preset','veryfast','-crf','17','-pix_fmt','yuv420p','-c:a','aac','-b:a','256k',
     '-movflags','+faststart',f'promo/DSNK00{N}-Reel.mp4']
if args.proof:
    for i,b in enumerate([1,6.3,9,14,18,22,30]):
        poster(b).save(f'promo/reel{N}-{i}.png')
else:
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        for i in range(math.ceil(30*dur)):
            proc.stdin.write(poster(i/30/beat).tobytes())
    sys.exit(proc.returncode)
