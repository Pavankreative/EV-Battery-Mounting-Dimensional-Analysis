"""Independent support evaluation and station residual checks on selected trials.
Samples use the accepted WS06 generator. No WS13 numerical solver is imported."""
import csv
import hashlib
import math
import sys
from pathlib import Path
from collections import Counter
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.optimize import brentq

root=Path(__file__).resolve().parents[1]
source=root/"baseline/sources"
sys.path.insert(0,str(source/"06"))
import WS06_Statistical_Model as ws6

def require(test,why):
    if not test:
        raise ArithmeticError(why)

def read(path):
    with path.open(encoding="utf-8",newline="") as f:
        return list(csv.DictReader(f))

def independent_pose(t,p):
    # Solve the third row of the seating rotation from three point contacts
    # followed by the unit length constraint. The positive root is the seated orientation.
    xy=np.array([[-160.,-90.],[-160.,90.],[160.,0.]])
    xy+=np.array([[t[f"T-S{i}-{axis}"] for axis in "XY"] for i in (1,2,3)])
    heights={k:np.array([t[f"{k}-S{i}-Z"]+t[k+"-SEAT-Z0"] for i in (1,2,3)]) for k in "CT"}
    M=np.column_stack([xy,np.ones(3)])
    def solve(z):
        return np.linalg.solve(M,heights["C"]-z*heights["T"])
    nz=brentq(lambda z: np.linalg.norm([*solve(z)[:2],z])-1,.998,1.001,xtol=1.e-15)
    nx,ny,w=solve(nz)
    R=Rotation.from_euler("xyz",[math.atan2(ny,nz),-math.asin(nx),float(p["yaw_rad"])]).as_matrix()
    guide=lambda k: np.array([-150.+t[k+"-SET-X"],-55.+t[k+"-SET-Y"]])
    xy=guide("C")-R[:2,:2]@guide("T")+np.array([float(p["du_mm"]),float(p["dv_mm"])])
    return R,np.array([*xy,w])

def station_error(t,r,R,a,prefix):
    discrepancies=[]
    for st in ("RL","RR","FL","FR"):
        side=st[1]
        s=1 if side=="L" else -1
        X=180 if st.startswith("F") else -180
        def surface(k,x,other,land):
            base=k+("-LAND-" if land else "-SIDE-")
            intercept=8+t[k+"-LAND-Z"] if land else t[k+"-MID"]+s*((264 if k=="C" else 260)+t[k+"-WIDTH"])/2
            return (intercept+x*t[base+side+"-SX"]+other*t[base+side+("-SY" if land else "-SZ")]
                   +t[base+st]*min(1.,(abs(x)-20.)/160.))
        edge=surface("C",X,4,False)-s*float(r[prefix+"_G_"+st])
        land=surface("C",X,s*136,True)+float(r[prefix+"_F_"+st])
        u=R.T@(np.array([X,edge,4])-a)
        v=R.T@(np.array([X,126*s,land])-a)
        discrepancies.extend([abs(u[1]-surface("T",u[0],u[2],False)),abs(v[2]-surface("T",v[0],v[1],True))])
    return max(discrepancies)

def support(t,R,a):
    # Direct radial limit at 32,768 unit normals, including the segment kinks.
    phi=np.arange(32768)*math.tau/32768
    normals=np.stack([np.cos(phi),np.sin(phi)])
    bc=np.array([160+t["C-SET-X"]+t["C-B3-X"]+t["H-B3-X"],
                 t["C-SET-Y"]+t["C-B3-Y"]+t["H-B3-Y"],0.])
    axis=R.T@np.array([t["C-B3-SX"],t["C-B3-SY"],1])
    q=axis[:2]/axis[2]
    shank_scale=np.sqrt(1+(q[0]*normals[0]+q[1]*normals[1])**2)
    tray=np.array([160+t["T-SET-X"]+t["T-B3-X"],t["T-SET-Y"]+t["T-B3-Y"]])
    ts=np.array([t["T-B3-SX"],t["T-B3-SY"]])
    axis=np.array([*ts,1])
    axis/=np.linalg.norm(axis)
    # Project two orthogonal normal-section axes into z slices.
    ortho=np.cross(axis,[1.,0.,0.])
    ortho/=np.linalg.norm(ortho)
    uv=np.array([np.cross(ortho,axis),ortho])
    proj=uv[:,:2]-np.outer(uv[:,2],ts)
    rad=(9+t["T-B3-D"])/2
    S=np.diag([rad+t["T-B3-F"],rad-t["T-B3-F"]])@proj
    h=np.linalg.norm(S@normals,axis=0)+.27*abs(normals[0])
    v=R.T@(bc-a)
    minimum=1.
    for z in (0,8+t["T-FLG-F"]):
        e=v[:2]+q*(z-v[2])-tray-ts*z
        minimum=min(minimum,float(np.min((h-e[0]*normals[0]-e[1]*normals[1])/shank_scale))-4)
    return minimum

def run(folder):
    trials=read(folder/"trials.csv")
    pairs=read(source/"08/results/classification_transitions.csv")
    poses=read(source/"09/pose_projection.csv")
    require(len(trials)==len(pairs)==len(poses)==10000,"row count")
    require(Counter(r["state"] for r in trials)=={"PASS":9701,"FAIL":189,"UNRESOLVED":110},"classification")
    for i,r in enumerate(trials):
        require(int(r["trial"])==i+1 and r["state"]==pairs[i]["WS08_state"],"join")
        for k in ("A","B","C2","D","E"):
            lo,hi=map(float,(r[k+"_pose_lo"],r[k+"_pose_hi"]))
            require(.2<=float(r[k+"_L"])<=lo<=hi<lo+.0000021,"limits")
    for rec in read(folder/"stations.csv"):
        key=rec["pose"]+"_"+rec["characteristic"]
        v=np.array([float(t[key]) for t in trials])
        require(float(rec["analytical_low"])<=v.min()<=v.max()<=float(rec["analytical_high"]),"station envelope")
        for name,number in (("mean",v.mean()),("minimum",v.min()),("maximum",v.max()),("sd",v.std(ddof=1))):
            require(abs(float(rec[name])-number)<1.e-12,key)
    indexes={0,1,9999}
    for state in ("PASS","FAIL","UNRESOLVED"):
        group=[i for i,t in enumerate(trials) if t["state"]==state]
        indexes.update([group[0],group[-1],min(group,key=lambda i:float(trials[i]["E_pose_lo"]))])
    mod=ws6.StatisticalModel(ws6.Inputs(source/"06/source"))
    errors=[]
    for i in sorted(indexes):
        r=trials[i]
        identity=[pairs[i][key] for key in ("campaign","cradle_setup","cradle_serial","tray_setup","tray_serial","hardware_lot","hardware_set")]
        t=mod.sample_pair(20261203,identity)
        R,a=independent_pose(t,poses[i])
        errors.append(station_error(t,r,R,a,"pose"))
        errors.append(station_error(t,r,*independent_pose(t,dict(du_mm=0,dv_mm=0,yaw_rad=0)),"anchor"))
        guide=support(t,R,a)
        require(float(r["E_pose_lo"])-1e-9<=guide<=float(r["E_pose_hi"])+2e-8,"directional check")
    require(max(errors)<1.e-9,"Probe residual")
    return dict(trials=10000,brackets=50000,station_values=160000,
        spot_ids=[i+1 for i in sorted(indexes)],normals=32768,station_residual_mm=max(errors))

if __name__=="__main__":
    print(run(root/"simulations"))

