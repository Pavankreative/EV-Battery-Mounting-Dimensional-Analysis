"""Orthographic engineering views and five explanatory sequences from the offline display mesh."""
import csv
import json
import math
from pathlib import Path
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont, ImageFilter
from matplotlib import font_manager

ROOT = Path(__file__).resolve().parents[2]
VIZ = ROOT / "visualizations"
INK, MUTED, TEAL, ROSE = "#102c46", "#465e74", "#006c69", "#b14318"
BG, RULE = "#f5f8fa", "#b4c6d3"
BOLTS = ["B-1", "B-2", "B-3"]
FRAME = ["C-XM-R", "C-XM-F", "C-RL", "C-RR", "C-P1", "C-P2"]
TRAY = dict(hidden=BOLTS + FRAME, center=[160,0,8], span=24, az=0, el=90)
STATIONS = json.loads((ROOT / "verification/reproducibility/reconciliation.json").read_text())["stations"]
PARAMS = json.loads((ROOT / "cad/cad-documentation/parameters.json").read_text())
with (ROOT / "analysis/design-improvement/reachable_x_case.csv").open() as handle:
    CASES = {r["option"]: r for r in csv.DictReader(handle)}
FONT = [font_manager.findfont(font_manager.FontProperties(family="DejaVu Sans", weight=w))
        for w in ("normal", "bold")]


def mesh(w, h, options):
    request = dict(width=w, height=h, options=options)
    proc.stdin.write((json.dumps(request) + "\n").encode())
    proc.stdin.flush()
    return Image.frombytes("RGBA", (w,h), proc.stdout.read(w*h*4))


class Plate:
    def __init__(self, number, title, right, footer, scale=2):
        self.k = scale
        self.im = Image.new("RGB",(1200*scale,720*scale),BG)
        self.d = ImageDraw.Draw(self.im)
        self.line([(40,106),(1160,106)],RULE)
        self.line([(40,653),(1160,653)],RULE)
        self.text(40,30,"EV BATTERY TRAY    /    WS-13      •      "+number,15,TEAL,1)
        self.text(40,72,title,31,INK,1)
        self.text(1160,70,right,18,TEAL,1,"rm")
        self.text(40,685,footer,17,MUTED)
        self.text(1160,685,"G    /    mm",16,TEAL,1,"rm")

    def text(self,x,y,t,size=17,colour=INK,bold=0,align="lm"):
        self.d.text((round(x*self.k),round(y*self.k)),t,fill=colour,
                    font=ImageFont.truetype(FONT[bold],size*self.k),anchor=align)

    def line(self,p,colour=INK,width=1):
        self.d.line([(round(x*self.k),round(y*self.k)) for x,y in p],fill=colour,
                    width=max(1,round(width*self.k)),joint="curve")

    def ring(self,x,y,r,c=ROSE,filled=False):
        self.d.ellipse(tuple(round(v*self.k) for v in (x-r,y-r,x+r,y+r)),
                       outline=c,fill=c if filled else None,width=2*self.k)

    def model(self,opts,shadow=False):
        self.opts = dict(az=33,el=32,span=680,center=[0,0,0])
        self.opts.update(opts)
        obj=mesh(1200*self.k,720*self.k,self.opts)
        if shadow:
            mask=obj.getchannel("A").filter(ImageFilter.GaussianBlur(11*self.k)).point(lambda x:x*.18)
            self.im.paste(INK,(0,14*self.k,*[v+o*self.k for v,o in zip(self.im.size,(0,14))]),mask)
        self.im.paste(obj,(0,0),obj)

    def project(self,p):
        a,b=map(math.radians,[self.opts['az'],self.opts['el']])
        x,y,z=[i-j for i,j in zip(tuple(p)+(0,),self.opts['center'])]
        scale=1200/self.opts['span']
        return (600+scale*(x*math.cos(a)+y*math.sin(a)),
                360-scale*(math.sin(b)*(-math.sin(a)*x+math.cos(a)*y)+math.cos(b)*z))

    def label(self,p,x,y,t,c=INK):
        u,v=self.project(p)
        side=1 if x>u else -1
        self.line([(u,v),(x-side*20,y),(x-side*7,y)],c,1.6)
        self.ring(u,v,4,"white",True)
        self.ring(u,v,2.6,c,True)
        self.text(x,y,t,17,c,1,"lm" if side>0 else "rm")

    def measure(self,p,q,y,t):
        x0,y0=self.project(p)
        x1,y1=self.project(q)
        for x,v,sign in [(x0,y0,1),(x1,y1,-1)]:
            self.line([(x,v),(x,y+(-7 if y<v else 7))],MUTED)
            self.line([(x+sign*10,y-4),(x,y),(x+sign*10,y+4)],TEAL,2)
        self.line([(x0,y),(x1,y)],TEAL,1.5)
        self.text((x0+x1)/2,y-15 if y<y0 else y+17,t,16,TEAL,1,"mm")

    def save(self,name):
        f=VIZ/(name+".png")
        f.parent.mkdir(parents=True,exist_ok=True)
        self.im.save(f,optimize=True)
        print(name,flush=True)


def stills():
    p=Plate("FIG. 01","Tray and cradle at nominal seating","E    /    10 SOLIDS",
            "Teal tray    •    Navy rails    •    Slate crossmembers    •    Amber pins    •    Orange B3 fastener")
    p.model(dict(az=31,el=30,span=664,center=[0,0,-8]),True)
    p.label([-160,90,12],235,145,"B2")
    p.label([-160,-90,12],94,292,"B1")
    p.label([160,0,12],1070,409,"B3  /  E",ROSE)
    p.label([-150,-55,6],213,458,"P1  round")
    p.label([150,-55,6],885,600,"P2  slot")
    p.label([45,120,8],949,172,"Tray flange")
    p.label([-32,-138,7],396,591,"Right rail")
    p.save("assembly/isometric")

    p=Plate("FIG. 02","Component separation","E    /    EXPLODED",
            "Display offsets separate the parts. Bolt heads and receiver cylinders are geometric proxies.")
    p.model(dict(spread=1,span=840,el=23,az=30,center=[0,0,60]))
    p.label([-160,-90,161],245,153,"B1")
    p.label([160,0,161],951,222,"B3",ROSE)
    p.label([-150,-55,31],190,364,"P1")
    p.label([104,120,90],945,308,"Tray")
    p.label([-160,0,-34],178,412,"Rear beam")
    p.label([160,60,-33],972,521,"Front beam")
    p.label([0,-176,0],397,586,"Right rail")
    p.save("assembly/exploded")

    p=Plate("FIG. 03","Gap and flush stations","TOP    /    +Z VIEW",
            "Probe sections at X = ±180. Each ring marks a gap and a flush station. +Y points to vehicle left.")
    p.model(dict(az=0,el=90,span=734))
    for name,r in STATIONS.items():
        x,y=p.project((r['x'],131*r['side'],8))
        p.ring(x,y,11)
        p.text(x+(-75 if x<600 else 75),y,name,19,ROSE,1,"rm" if x<600 else "lm")
    p.text(600,315,"+Y   /   LEFT",18,MUTED,1,"mm")
    p.text(600,394,"+X   /   FRONT   →",18,MUTED,1,"mm")
    p.save("gap-flush/top")

    p=Plate("FIG. 04","Elevation from vehicle right","SIDE    /    −Y VIEW",
            "Exterior rail obscures the seating plane. The lower view hides both rails and B1.")
    p.model(dict(az=0,el=0,span=520,center=[0,0,-62]))
    p.measure((-210,0,8),(210,0,8),145,"420 overall")
    p.text(116,286,"Exterior   ·   Z = −16 to +12",17,INK,1)
    obj=mesh(2400,1440,dict(az=0,el=0,span=520,hidden=["C-RR","B-1","C-RL"],center=[0,0,52]))
    p.im.paste(obj,(0,0),obj)
    p.text(116,393,"Both rails hidden   ·   seats at Z = 0",17,INK,1)
    p.opts["center"]=[0,0,52]
    p.label([-160,0,-9],254,569,"Rear beam")
    p.label([160,0,-9],1032,569,"Front beam")
    p.label([0,0,4],657,565,"8 mm flange")
    p.save("assembly/side")

    p=Plate("FIG. 05","Support triangle and locating line","CRADLE    /    +Z VIEW",
            "S1–S3 set height and tilt. P1 limits translation. P2 limits yaw while allowing longitudinal travel.")
    p.model(dict(az=0,el=90,span=735,hidden=BOLTS+["T-TR"]))
    seat=[p.project(PARAMS["seats"][k]) for k in ("S1","S2","S3")]
    p.line(seat+[seat[0]],ROSE,2.4)
    for (x,y),name in zip(seat,["S1","S2","S3"]):
        p.ring(x,y,21)
        p.text(x-53 if x<600 else x+53,y,name,18,ROSE,1,"mm")
    p.label([-150,-55,6],222,414,"P1  /  round")
    p.label([150,-55,6],975,474,"P2  /  slot")
    p.text(546,360,"28,800 mm²",23,INK,1,"mm")
    p.save("datum-architecture/features")

    p=Plate("FIG. 06","Tray features in the assembly frame","TRAY ONLY    /    +Z VIEW",
            "Coordinate dimensions for review. B3 is centred at (160, 0). Nominal flange thickness is 8.")
    p.model(dict(az=0,el=90,span=774,hidden=BOLTS+FRAME))
    p.measure((-200,130,0),(200,130,0),138,"400")
    p.measure((-150,-55,8),(150,-55,8),602,"300 pin pitch")
    p.line([(288,158),(244,158),(244,562),(288,562)],TEAL,1.5)
    p.text(232,360,"260",17,TEAL,1,"rm")
    p.label([-160,90,8],198,207,"B2  Ø9")
    p.label([-160,-90,8],198,505,"B1  Ø9")
    p.label([160,0,8],983,316,"B3  9.54 × 9",ROSE)
    p.label([150,-55,8],982,468,"P2  14 × 10.2")
    p.label([-150,-55,8],485,402,"P1  Ø10.2")
    p.save("assembly/dimensions")


def motion(name,k,t):
    smooth=(1-math.cos(math.pi*t))/2
    if name=="assembly-exploded":
        p=Plate("MOTION 01","Exploded assembly",f"{smooth:.0%}   /   SEPARATION",
                "Illustrative offsets separate the tray, fasteners, pins, beams and rails. Nominal part sizes.")
        p.model(dict(spread=smooth,span=840,el=23,az=30,center=[0,0,60*smooth]))
        p.label([160,0,12+149*smooth],1024,306,"B3",ROSE)
        p.label([-168,-40,8+82*smooth],174,189,"Tray")
        p.label([-10,-138-38*smooth,5],363,572,"Rail")
    elif name=="locator-constraints":
        step=min(2,int(3*t))
        labels=["S1 + S2 + S3    /    Z, Rx, Ry","P1    /    X, Y","P2    /    Rz"]
        info=["Three non-collinear supports establish a seated plane.",
              "The Ø10 pin in the Ø10.20 hole permits 0.10 radial play.",
              "The X slot permits ±2.00 axial travel when centred laterally. Side play is 0.10."]
        p=Plate("MOTION 02","Ideal locating sequence",labels[step],info[step])
        p.model(dict(az=15-15*smooth,el=46+16*smooth,span=714,hidden=BOLTS+["T-TR"]))
        if step==0:
            pts=[p.project(PARAMS['seats'][k]) for k in ('S1','S2','S3')]
            p.line(pts+[pts[0]],ROSE,2.5)
            for (x,y),key in zip(pts,["S1","S2","S3"]):
                p.ring(x,y,23);p.text(x+(-52 if x<600 else 52),y,key,21,ROSE,1,"mm")
        else:
            point=PARAMS["locators"]["P"+str(step)]
            x,y=p.project(point)
            p.ring(x,y,25)
            p.text(x+(-86 if step==1 else 86),y,"P1" if step==1 else "P2",22,ROSE,1,"rm" if step==1 else "lm")
            if step==2:
                p.text(600,360,"←   Slot axis X   →",23,TEAL,1,"mm")
    elif name=="insertion-motion":
        lift=16*(1-smooth)
        p=Plate("MOTION 03","Vertical tray entry",f"LIFT   {lift:05.2f} mm",
                "Nominal CAD sweep from +16 to 0. All bolts suppressed. The near rail is hidden for visibility.")
        p.model(dict(el=9,az=17,span=592,hidden=BOLTS+["C-RR"],lift=lift))
        p.label([-155,-99,8+lift],290,186,"Tray")
        p.label([160,-77,-7],880,560,"Front beam")
        p.text(600,607,"P1 radial  0.10 mm     /     P2 lateral  0.10 mm     /     side gap  2.00 mm",19,TEAL,1,"mm")
    elif name=="tolerance-variation":
        legacy=CASES["Legacy"]
        du=float(legacy["p1_shift_x"])*max(0,2*t-1)
        mismatch=-float(legacy["relative_x"])*min(1,2*t)
        clearance=.5-du-mismatch
        p=Plate("MOTION 04","B3 in the original circular bore",f"CLEARANCE   {clearance:.3f} mm",
                "Calculated local projection, true relative scale. First the X contrast grows, then the tray shifts.")
        obj=mesh(1200*k,720*k,{**TRAY,"span":22})
        p.opts={**TRAY,"span":22}
        p.im.paste(obj.crop((40*k,111*k,1160*k,646*k)),(40*k,111*k),obj.crop((40*k,111*k,1160*k,646*k)))
        x,y=p.project((160-du-mismatch,0,8))
        p.ring(x,y,1200/22*4,"#273f58",True)
        p.text(x,y,"Ø8 envelope",21,"white",1,"mm")
        for i,(label,val) in enumerate([("Part contrast",mismatch),("Tray shift",du),("Axis offset",du+mismatch)]):
            p.text(73,219+85*i,label,21,"white",1)
            p.text(73,251+85*i,f"{val:.3f} mm",21,INK,1)
        p.text(908,304,"Study minimum",20,"white",1)
        p.text(908,344,"0.200 mm",25,INK,1)
        p.text(908,402,"BELOW" if clearance<.2 else "AT OR ABOVE",20,INK,1)
        p.text(600,623,"←   −X",17,INK,1,"mm")
    else:
        p=Plate("MOTION 05","Tray opening at B3","SAME SCALE    /    +X TO RIGHT",
                "Each panel uses its own STEP tray. The two end centres in E are 0.54 mm apart along X.")
        for x,variant,caption in [(48,"Round","Round    /    Ø9.00"),(628,"E","E    /    9.54 × 9.00")]:
            obj=mesh(524*k,432*k,{**TRAY,"variant":variant,"span":13.5,"el":56+34*smooth})
            p.im.paste(obj,(x*k,141*k),obj)
            p.text(x+262,611,caption,22,INK,1,"mm")
    return p.im.resize((900,540),Image.Resampling.LANCZOS)


def animate():
    for name in ["assembly-exploded","locator-constraints","insertion-motion","tolerance-variation","alternative-e"]:
        images=[motion(name,2,i/27) for i in range(28)]
        out=ROOT/"animations"/name/(name+".gif")
        out.parent.mkdir(parents=True,exist_ok=True)
        delay=[105]*len(images)
        delay[0]=820
        delay[-1]=1550
        images[0].save(out,save_all=True,append_images=images[1:],duration=delay,loop=0,disposal=1,optimize=True)
        print(name,out.stat().st_size,flush=True)


if __name__=="__main__":
    with subprocess.Popen(["node",Path(__file__).with_name("frames.js")],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
        try:
            if "--motion" not in sys.argv: stills()
            if "--plates" not in sys.argv: animate()
        finally:
            proc.stdin.close()
