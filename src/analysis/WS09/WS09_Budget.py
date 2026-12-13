"""Uniform B3 functional budget over the accepted DTE-01 geometry, in mm."""
from math import atan, floor, hypot, sqrt
import numpy as np

RESERVE = .20
FLOAT_GUARD = 1e-8
YAW = .000821
TILT = .000640
LEGACY_R = hypot(.135, .006)

def uniform(geometry, overrides=None, bands=256, slabs=96):
    """Enclose the P1 disk/P2 strip for every nuisance vector and every reachable yaw."""
    from WS08_Interval_Bounds import Interval as I, down, up
    lim={key:float(row['upper']) for key,row in geometry.SCHEDULE.items()}
    for key,value in (overrides or {}).items():
        if key not in lim or not 0<=value<=lim[key]:
            raise ValueError('Variations must be subsets of the accepted nuisance envelope')
        lim[key]=value
    def m(key): return I(lim[key])
    def lo(v): return float(v.lo)
    def hi(v): return float(v.hi)
    cert=geometry.certificates()
    if cert['yaw']>YAW or hypot(cert['nx'],cert['ny'])>TILT or cert['nx']>.000313 or cert['ny']>.000557:
        raise ArithmeticError('Accepted attitude exceeds uniform proof constants')
    def slope(part,j):
        return (m(part+'-'+j+'-SX').sq()+m(part+'-'+j+'-SY').sq()).sqrt()
    t=I(TILT); nz=(1-t.sq()).sqrt()
    def projected(j):
        p=slope('C',j)
        return (p+t)/(nz-p*t)
    def k(j):
        return 4*t.sq()+projected(j)*t
    h=m('C-SEAT-Z0')+m('T-SEAT-Z0')+m('C-S1-Z')+m('T-S1-Z')+I(.000313)*(10+m('T-SET-X')+m('T-S1-X'))+I(.000557)*(35+m('T-SET-Y')+m('T-S1-Y'))
    p1=slope('C','P1'); p2=slope('C','P2'); p3=slope('C','B3')
    hwe=(m('H-B3-X').sq()+m('H-B3-Y').sq()).sqrt()
    arm=((14+m('T-P2-L'))-(I(10.2)-m('T-P2-W')))/2
    pattern=(m('C-PITCH-X').sq()+m('C-PITCH-Y').sq()).sqrt()
    E1=k('P1')*(h*p1+.85); E2=k('P2')*(300+pattern+h*p2+.85)
    length=(I(310).sq()+I(55).sq()).sqrt()
    e3=k('B3')*(length+I(.136)+hwe+h*p3+.85)
    r1=((I(10.2)+m('T-P1-D'))/2+m('T-P1-F'))*(1+slope('T','P1').sq()).sqrt()-((10-m('C-P1-D'))/2-m('C-P1-F'))+E1
    r2=((I(10.2)+m('T-P2-W'))/2+m('T-P2-FORM'))*(1+slope('T','P2').sq()).sqrt()-((10-m('C-P2-D'))/2-m('C-P2-F'))+arm*m('T-P2-AZ')*(1+m('T-P2-SY').sq()).sqrt()+E2
    limits=I(YAW)*I(np.arange(-bands,bands+1,2))/bands
    yaw=I(limits.lo[:-1],limits.hi[1:])
    sy=yaw+I(-2e-10,2e-10); cy=1-yaw.sq()/2+I(-5e-14,5e-14)
    def sym(v): return I(-hi(v),hi(v))
    centre=-sy*(300+sym(m('C-PITCH-X')))+cy*sym(m('C-PITCH-Y'))+sym(m('T-PITCH-Y'))+sym(h*(p1+p2))
    ygrid=I(hi(r1))*I(np.arange(-slabs,slabs+1,2))/slabs
    yl=np.maximum((centre-r2).lo[:,None],ygrid.lo[:-1]); yh=np.minimum((centre+r2).hi[:,None],ygrid.hi[1:])
    active=yl<=yh; nearest=np.maximum(0.,np.maximum(yl,-yh))
    xlim=I(0,up(np.sqrt(np.maximum(0,up(up(hi(r1)**2)-np.maximum(0,down(nearest**2)))))))
    bx=(cy-1)*310+sy*55; by=-sy*310+(cy-1)*55
    ux=I(0,bx.abs().hi[:,None])+xlim
    uy=I(by.lo[:,None],by.hi[:,None])-I(yl,yh)
    radial=float(np.max((ux.sq()+uy.sq()).sqrt().hi[active]))
    H=8+m('T-FLG-F')
    pr=projected('B3'); kmax=(1+pr.sq()).sqrt()
    bore=(9-m('T-B3-D'))/2-m('T-B3-F')
    height=h*(p1+p3)
    depth_R=H*pr; depth_T=H*slope('T','B3')
    available=bore-(4+RESERVE)*kmax-I(radial)-height-depth_R-depth_T-e3-hwe-FLOAT_GUARD
    # Each ideal component clock is measured over its own actual P1-to-P2 pitch.
    # atan(u) <= u and chord <= angle; allow an additional definition/transfer term separately.
    clocks=[(length+I(.136))*m(v+'-PITCH-Y')/(300-m(v+'-PITCH-X')) for v in 'CT']
    return dict(available=lo(available),guide_motion=radial,P1_radius=hi(r1),P2_strip=hi(r2),
                receiver_depth=hi(depth_R),bore_depth=hi(depth_T),registration_height=hi(height),
                tilt_block=hi(e3),hardware=hi(hwe),bore_size=hi(m('T-B3-D')/2),bore_form=hi(m('T-B3-F')),
                shank_projection=hi((4+RESERVE)*(kmax-1)),clock_C=hi(clocks[0]),clock_T=hi(clocks[1]),
                kmax=hi(kmax),bore_radius=lo(bore),Hmax=hi(H),active_tiles=int(active.sum()),
                yaw_bands=bands,lateral_slabs=slabs,FLOAT_GUARD=FLOAT_GUARD)

def down_grid(x,grid=.001):
    return floor(x/grid)*grid

def allocations(b):
    """10% bridge and 5% headroom are explicit study policies in radial mm."""
    clock=b['clock_C']+b['clock_T']
    bridge=down_grid(.10*(b['available']-clock))
    span=b['available']-clock-bridge
    head=.05*span
    pool=span-head
    rows=[]
    for opt,label,rc,rt,match in (
        ('A','Balanced independent',down_grid(pool/2),down_grid(pool/2),None),
        ('B','Receiver tighter',down_grid(pool/3),down_grid(2*pool/3),None),
        ('C','Legacy receiver retained',LEGACY_R,down_grid(pool/3),None),
        ('C2','Tray tighter, receiver rebalanced',down_grid(2*pool/3),down_grid(pool/3),None),
        ('D','Serialized relative-location control',LEGACY_R,LEGACY_R,down_grid(pool-YAW*.136))):
        term=rc+rt if match is None else match+YAW*.136
        lower=RESERVE+(b['available']-clock-bridge-term)/b['kmax']
        rows.append(dict(option=opt,label=label,receiver_radius_mm=rc,tray_radius_mm=rt,
            receiver_zone_diam_mm=2*rc,tray_zone_diam_mm=2*rt,matched_vector_max_mm=match,
            location_consumption_mm=term,clock_allowance_mm=clock,bridge_allowance_mm=bridge,
            reserve_policy_mm=head,location_pool_mm=pool,uniform_lower_mm=lower,
            uniform_proof='CERTIFIED' if lower>=RESERVE else 'UNPROVEN'))
    return rows
