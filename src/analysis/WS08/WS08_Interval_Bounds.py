"""Outward interval certificate for the full continuous-yaw, common-pair B3 minimum."""
import numpy as np

def down(x):
    return np.nextafter(x, -np.inf)
def up(x):
    return np.nextafter(x, np.inf)

class Interval:
    """Closed binary64 enclosure. Array components may broadcast across yaw bands."""
    __array_priority__ = 1000
    def __init__(self, lo, hi=None):
        self.lo = np.asarray(lo, dtype=np.float64)
        self.hi = self.lo if hi is None else np.asarray(hi, dtype=np.float64)
    def __add__(a,b):
        b = as_interval(b)
        return Interval(down(a.lo+b.lo), up(a.hi+b.hi))
    __radd__ = __add__
    def __neg__(a):
        return Interval(-a.hi,-a.lo)
    def __sub__(a,b):
        return a+(-as_interval(b))
    def __rsub__(a,b):
        return as_interval(b)+(-a)
    def __mul__(a,b):
        b=as_interval(b)
        terms=(a.lo*b.lo,a.lo*b.hi,a.hi*b.lo,a.hi*b.hi)
        low=np.minimum(np.minimum(terms[0],terms[1]),np.minimum(terms[2],terms[3]))
        high=np.maximum(np.maximum(terms[0],terms[1]),np.maximum(terms[2],terms[3]))
        return Interval(down(low),up(high))
    __rmul__=__mul__
    def __truediv__(a,b):
        b=as_interval(b)
        if np.any((b.lo<=0)&(b.hi>=0)):
            raise ArithmeticError("Denominator interval contains zero")
        return a*Interval(down(1/b.hi),up(1/b.lo))
    def __rtruediv__(a,b):
        return as_interval(b)/a
    def abs(a):
        return Interval(np.maximum(0,np.maximum(a.lo,-a.hi)),np.maximum(abs(a.lo),abs(a.hi)))
    def sq(a):
        b=a.abs()
        return Interval(np.maximum(0,down(b.lo*b.lo)),up(b.hi*b.hi))
    def sqrt(a):
        if np.any(a.hi<0):
            raise ArithmeticError("Square root outside admissible domain")
        return Interval(np.maximum(0,down(np.sqrt(np.maximum(0,a.lo)))),up(np.sqrt(np.maximum(0,a.hi))))
def as_interval(x):
    return x if isinstance(x,Interval) else Interval(x)
def norm(x,y):
    return (x.sq()+y.sq()).sqrt()
def contact(theta):
    def d(k): return Interval(theta.get(k,0.))
    base=((-160.,-90.),(-160.,90.),(160.,0.))
    def seat(p,i):
        k=p+'-S'+str(i+1)+'-'
        return (d(k+'X')+base[i][0],d(k+'Y')+base[i][1],d(k+'Z')+d(p+'-SEAT-Z0'))
    T=[seat('T',i) for i in range(3)]
    C=[seat('C',i) for i in range(3)]
    ux,uy=[T[1][i]-T[0][i] for i in (0,1)]
    vx,vy=[T[2][i]-T[0][i] for i in (0,1)]
    det=ux*vy-uy*vx
    def slopes(S):
        a=S[1][2]-S[0][2];b=S[2][2]-S[0][2]
        return (a*vy-uy*b)/det,(ux*b-a*vx)/det
    ax,ay=slopes(C);bx,by=slopes(T)
    aa=1+bx.sq()+by.sq();ab=ax*bx+ay*by;cc=ax.sq()+ay.sq()-1
    nz=(ab+(ab.sq()-aa*cc).sqrt())/aa
    nx,ny=ax-bx*nz,ay-by*nz
    w=C[0][2]-(nx*T[0][0]+ny*T[0][1]+nz*T[0][2])
    return nx,ny,nz,w

def all_pose_bound(theta,yaw_limit,bands=128,slabs=48):
    """Only necessary guide constraints are used. Every reachable pose is enclosed."""
    def d(k): return Interval(theta.get(k,0.))
    if not (0<yaw_limit<.001) or bands<2 or slabs<2:
        raise ValueError("Invalid domain or partition")
    nx,ny,nz,w=contact(theta)
    sb=-nx;cb=(1-nx.sq()).sqrt();sa=ny/cb;ca=nz/cb
    tilt=norm(nx,ny)
    h=w+nx*(-150+d('T-SET-X'))+ny*(-55+d('T-SET-Y'))
    # Closed intervals with a Taylor-remainder allowance on the whole bin.
    nodes=Interval(yaw_limit)*Interval(np.arange(-bands,bands+1,2))/bands
    yaw=Interval(nodes.lo[:-1],nodes.hi[1:])
    if np.max(yaw.abs().hi)>.001: raise ArithmeticError("Yaw Taylor range")
    sg=yaw+Interval(-2e-10,2e-10)
    cg=1-yaw.sq()/2+Interval(-5e-14,5e-14)
    def feature(j):
        sx,sy=d('C-'+j+'-SX'),d('C-'+j+'-SY')
        tx,ty=d('T-'+j+'-SX'),d('T-'+j+'-SY')
        if j=='P1':
            ax,ay,rx,ry=(Interval(0) for _ in range(4))
        elif j=='P2':
            ax,ay=300+d('C-PITCH-X'),d('C-PITCH-Y')
            rx,ry=300+d('T-PITCH-X'),d('T-PITCH-Y')
        else:
            ax,ay=310+d('C-B3-X')+d('H-B3-X'),55+d('C-B3-Y')+d('H-B3-Y')
            rx,ry=310+d('T-B3-X'),55+d('T-B3-Y')
        ax,ay=ax+h*sx,ay+h*sy
        pp=norm(sx,sy)
        slope=(pp+tilt)/(nz-pp*tilt)
        # W is the upper-left 2-by-2 block of the untilted-yaw inverse rotation.
        k=(1-cb).abs()+(1-ca).abs()+(sb*sa).abs()+slope*tilt
        eps=k*(norm(ax,ay)+Interval(.85))  # sqrt(2)*0.60 < 0.85
        x=cg*ax+sg*ay-rx;y=(-sg)*ax+cg*ay-ry
        px=cg*sx+sg*sy;py=(-sg)*sx+cg*sy
        den=sb*ca*px-sa*py+nz
        lx=(cb*px-sb)/den
        ly=(sb*sa*px+ca*py+cb*sa)/den
        return x,y,eps,slope,lx-tx,ly-ty
    def guide_radius(j,eps):
        tx,ty=d('T-'+j+'-SX'),d('T-'+j+'-SY')
        factor=(1+tx.sq()+ty.sq()).sqrt()
        pin=(10+d('C-'+j+'-D'))/2-d('C-'+j+'-F').abs()
        if j=='P1':
            outer=(Interval(10.2)+d('T-P1-D'))/2+d('T-P1-F').abs()
            arm_y=Interval(0)
        else:
            width=Interval(10.2)+d('T-P2-W')
            outer=width/2+d('T-P2-FORM').abs()
            arm=(14+d('T-P2-L')-width)/2
            arm_y=arm.abs()*d('T-P2-AZ').abs()*(1+ty.sq()).sqrt()
        return (outer*factor+arm_y-pin+eps).hi
    x1,y1,e1,*_=feature('P1')
    _,y2,e2,*_=feature('P2')
    x3,y3,e3,s,dx,dy=feature('B3')
    r1=float(guide_radius('P1',e1));r2=float(guide_radius('P2',e2))
    cy=y2-y1
    strip_low=down(cy.lo-r2);strip_hi=up(cy.hi+r2)
    nodes_y=Interval(r1)*Interval(np.arange(-slabs,slabs+1,2))/slabs
    lo=np.maximum(strip_low[:,None],nodes_y.lo[:-1])
    hi=np.minimum(strip_hi[:,None],nodes_y.hi[1:])
    valid=lo<=hi
    if not np.any(valid): raise ArithmeticError("Outer set empty despite F1 certificate")
    near=np.maximum(0.,np.maximum(lo,-hi))
    # Only active slabs enter the maximum. Radius and squares are rounded outward.
    rem=up(up(r1*r1)-np.maximum(0.,down(near*near)))
    xmax=up(np.sqrt(np.maximum(0.,rem)))
    H=8+d('T-FLG-F')
    bound=0.
    for z in (Interval(0.),H):
        wx=x3-x1+z*dx;wy=y3-y1+z*dy
        ax=up(wx.abs().hi[:,None]+xmax)
        ay=up(np.maximum(abs(down(wy.lo[:,None]-hi)),abs(up(wy.hi[:,None]-lo))))
        dist=up(up(np.sqrt(up(up(ax*ax)+up(ay*ay))))+e3.hi)
        bound=max(bound,float(np.max(dist[valid])))
    rmin=(9+d('T-B3-D'))/2-d('T-B3-F').abs()
    kmax=(1+s.sq()).sqrt()
    if rmin.lo<=bound: raise ArithmeticError("Radial conversion lacks positive numerator")
    lower=(rmin-bound)/kmax-4-Interval(1.e-8)
    return dict(certificate_L_mm=float(lower.lo),yaw_bins=bands,lateral_slabs=slabs,
                nonempty_yaw_bins=int(np.sum(np.any(valid,axis=1))),outer_tiles=int(np.sum(valid)),
                P1_outer_radius_mm=r1,P2_strip_halfwidth_mm=r2,centre_offset_upper_mm=bound,
                shank_axis_factor_hi=float(kmax.hi),bore_radius_lo_mm=float(rmin.lo))
