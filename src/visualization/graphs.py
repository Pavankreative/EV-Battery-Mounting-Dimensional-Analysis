"""Read the issued workbooks, CAD extractions and simulation registers. No synthetic draws."""
from pathlib import Path
import csv
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[2]
INK, TEAL, BLUE, RED, GOLD = "#163551","#007b77","#43688e","#bb461e","#c68618"
LIGHT = "#f4f7fa"
plt.rcParams.update({"font.size":12,"text.color":INK,"axes.labelcolor":INK,"xtick.color":INK,
                     "ytick.color":INK,"axes.spines.top":False,"axes.spines.right":False,
                     "axes.spines.left":False,"axes.edgecolor":"#c2d0dc","axes.labelpad":9,
                     "axes.titlecolor":INK,"axes.titleweight":"bold","axes.titlepad":12,
                     "axes.axisbelow":True,"ytick.major.size":0,"xtick.major.size":0})


def rows(path):
    with (ROOT/path).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def frame(num,source,title,description):
    fig=plt.figure(figsize=(12,6.5),facecolor=LIGHT)
    fig.text(.054,.922,f"FIG. {num:02}     /     {source}",weight="bold",color=TEAL,fontsize=11)
    fig.text(.054,.827,title,weight="bold",fontsize=21)
    fig.text(.054,.058,description,fontsize=11)
    return fig


def save(fig,path):
    f=ROOT/"visualizations"/(path+".png")
    f.parent.mkdir(parents=True,exist_ok=True)
    fig.savefig(f,dpi=180)
    plt.close(fig)


def sensitivity():
    src=next((ROOT/"registers/tolerance").glob("WS04*.xlsx"))
    book=load_workbook(src,read_only=True,data_only=True)
    terms=[r for r in book["Sensitivity Coefficients"].values if len(r)>7 and r[3]=="Effective heights" and r[4] in ("b1","b2","b3")]
    assert len(terms)==12
    table=[["term","station","input","coefficient_mm_per_mm"]]+[[r[0],r[2],r[4],r[7]] for r in terms]
    out=ROOT/"analysis/tolerance-stack-up/flush_weights.csv"
    out.parent.mkdir(parents=True,exist_ok=True)
    with out.open("w",newline="") as f:
        csv.writer(f,lineterminator="\n").writerows(table)
    st=["RL","RR","FL","FR"]
    data=np.array([[next(r[7] for r in terms if r[2]=="FLUSH-"+k and r[4]==b) for k in st]
                   for b in ("b1","b2","b3")])
    assert np.allclose(data.sum(axis=0),1)
    fig=frame(7,"WS-04     •     LINEARIZED SEAT PLANE","A support error can reverse sign at a flush probe",
              "Calculated at the centred pose. Each column sums to 1. Negative weights reflect extrapolation beyond the seats.")
    ax=fig.add_axes([.118,.27,.837,.45],facecolor=LIGHT)
    ax.imshow(data,cmap="BrBG",vmin=-1.5,vmax=1.5,aspect="auto")
    for i,row in enumerate(data):
        for j,z in enumerate(row):
            ax.text(j,i,f"{z:+.5f}",color="white" if abs(z)>.86 else "#0b263a",va="center",ha="center",fontsize=15,weight="bold")
    ax.set_xticks(range(4),["Rear left","Rear right","Front left","Front right"])
    ax.set_yticks(range(3),["S1","S2","S3"])
    ax.set_xlabel("Probe station   •   signed flush response per effective support rise (mm/mm)")
    ax.set_ylabel("Support")
    save(fig,"tolerance-stack-up/weights")


def population():
    data=rows("analysis/monte-carlo/WS08/summary.csv")
    fig=frame(8,"WS-07 → WS-08     •     STS-01     /     SEED 20261203","The same 10,000 assemblies after continuous-yaw refinement",
              "Synthetic classifications. Of 2,505 open cases, 2,289 passed, 106 failed and 110 remain unresolved.")
    ax=fig.add_axes([.112,.27,.827,.405],facecolor=LIGHT)
    x=np.zeros(2)
    for key,title,c in [("P","Pass",TEAL),("F","Fail",RED),("U","Unresolved",GOLD)]:
        counts=np.array([int(r[key]) for r in data])
        ax.barh([1,0],counts,left=x,height=.34,color=c,label=title)
        x+=counts
    for y,r in zip([1,0],data):
        ax.text(175,y,"    /    ".join([f"{int(r[k]):,} {label}" for k,label in zip("PFU",["pass","fail","open"])]),
                color="white",va="center",weight="bold",fontsize=12)
    ax.set(yticks=[1,0],yticklabels=["WS-07","WS-08"],xlim=(0,10000),ylim=(-.45,1.45))
    ax.set_xlabel("Assemblies (count)")
    ax.legend(loc="lower left",bbox_to_anchor=(-.01,1),ncols=3,frameon=False)
    save(fig,"statistical-analysis/classification")


def witness():
    cases={r['option']:r for r in rows("analysis/design-improvement/reachable_x_case.csv")}
    row=cases['Legacy']
    delta=abs(float(row["relative_x"]))
    shift=float(row["p1_shift_x"])
    a=json.loads((ROOT/"cad/cad-documentation/parameters.json").read_text())
    reserve=(a["bolts"]["bore_d"]-a["bolts"]["envelope_d"])/2
    minimum=a["requirements"]["bolt_min"]
    fig=frame(9,"WS-05 + WS-13     •     REACHABLE X WITNESS","The same 0.360 mm offset consumes less clearance in E",
              "Calculated X section. All other deviations are zero. The final row is one pose of E, separate from its global bound.")
    ax=fig.add_axes([.235,.264,.69,.45],facecolor=LIGHT)
    for y,d,h in [(3,0,0),(2,delta,0),(1,delta+shift,0),(0,delta+shift,float(cases["E"]["half_run"]))]:
        used=max(d-h,0)
        left=reserve-used
        ax.barh(y,used,height=.48,color="#bdcddb")
        ax.barh(y,left,height=.48,left=used,color=TEAL if left>=minimum else RED)
        ax.text(used+left/2,y,f"{left:.3f}",va="center",ha="center",color="white",weight="bold")
        if used:ax.text(used/2,y,f"{used:.3f}",va="center",ha="center",color=INK)
    ax.axvline(reserve-minimum,color=INK,lw=1.6,ls="--")
    ax.text(reserve-minimum,3.53,"0.200 remaining",ha="center",color=INK,fontsize=11)
    ax.set(xlim=(0,.5),yticks=[3,2,1,0],yticklabels=["Centred round","With X mismatch","After +0.090 shift","Same shift in E"])
    ax.set_xlabel("Radial margin (mm)     /     grey consumed     •     colour remaining")
    save(fig,"root-cause/b3")


def options():
    data=rows("analysis/design-improvement/decision.csv")
    fig=frame(10,"WS-09 + WS-13     •     ALL REACHABLE SEATED POSES","E shifts the limiting clearance from B3 to B2",
              "Conditional calculation. Transfer allowance 7 µm. D requires matched parts. A, B, C2 and D use the round tray.")
    ax=fig.add_axes([.1,.26,.81,.405],facecolor=LIGHT)
    for y,r in enumerate(reversed(data)):
        value=float(r["b3_floor"])
        ax.plot([.2,value],[y,y],lw=5,color="#c7d7df")
        ax.plot(value,y,'o',ms=12,color=TEAL,label="B3 lower bound" if y==0 else None)
        ax.text(value+.0013,y,f"{value:.6f}",va="center",weight="bold",size=11)
    b2=float(data[-1]["bolt_set_floor"])
    ax.scatter([b2],[0],marker="D",s=75,color=BLUE,label="B2 lower bound in E",zorder=4)
    ax.text(b2,.31,f"{b2:.6f}",color=BLUE,ha="center",weight="bold",size=11)
    ax.axvline(.2,c=RED,ls="--",lw=1.8,label="Study minimum")
    ax.set(yticks=range(5),yticklabels=[r["option"] for r in reversed(data)],xlim=(.198,.266),ylim=(-.49,4.45))
    ax.set_xlabel("Minimum radial clearance bound (mm)")
    ax.legend(loc="lower left",bbox_to_anchor=(-.01,1.01),ncols=3,frameon=False)
    save(fig,"design-comparison/floors")


def gapflush():
    data=rows("analysis/gap-flush/extractions.csv")
    fig=frame(11,"WS-12     •     ISSUED STEP     /     THREE CAD METHODS","All four nominal sections give the same gap and flush",
              "CAD-derived separations in G. Overlaid symbols mark coincident A, B and C outputs. Bands show study limits.")
    for j,(key,title,limits) in enumerate([('GAP','Side gap  /  Y projection',(1,3)),('FLUSH','Land offset  /  Z projection',(-.5,.5))]):
        ax=fig.add_axes([.11+.486*j,.253,.36,.425],facecolor=LIGHT)
        ax.axhspan(*limits,color="#e1ecee")
        for m,marker,size,col in [('A','s',185,BLUE),('B','o',83,TEAL),('C','+',47,RED)]:
            pts=[r for r in data if r['Run']==m and r['ID'].startswith(key)]
            assert len(pts)==4
            ax.scatter([r['ID'][-2:] for r in pts],[float(r['signed_mm']) for r in pts],s=size,
                       marker=marker,facecolor="none" if m!="C" else col,edgecolors=col if m!="C" else None,linewidth=1.8)
        ax.set_title(title,fontsize=14)
        ax.set_ylabel("Signed distance (mm)")
        ax.set_xlabel("Station")
        ax.set_xlim(-.42,3.42)
        ax.text(1.5,np.mean(limits)+.19*(limits[1]-limits[0]),f"{np.mean(limits):.6f} mm",ha="center",weight="bold")
    save(fig,"gap-flush/nominals")


if __name__=="__main__":
    for method in (sensitivity,population,witness,options,gapflush):
        method()
        print("PASS",method.__name__)
