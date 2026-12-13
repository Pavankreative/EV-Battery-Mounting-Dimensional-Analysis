// Shared orthographic mesh renderer for the offline viewer and the figure exports.
// Projection is in millimetres, with a software depth buffer and per-pixel part IDs.
const parts = {
  "C-RL": ["Left rail", "#446080"], "C-RR": ["Right rail", "#446080"],
  "C-XM-R": ["Rear beam · S1 / S2", "#748ba4"], "C-XM-F": ["Front beam · S3", "#748ba4"],
  "C-P1": ["Round locator", "#efa541"], "C-P2": ["Slot locator", "#efa541"],
  "T-TR": ["Removable tray", "#27aca6"], "B-1": ["Bolt 1", "#c6d0dc"],
  "B-2": ["Bolt 2", "#c6d0dc"], "B-3": ["Bolt 3", "#f57840"]
};
const keys = Object.keys(parts);
const offset = {"T-TR":[0,0,82], "C-RL":[0,38,0], "C-RR":[0,-38,0],
                "C-XM-F":[0,0,-26], "C-XM-R":[0,0,-26], "C-P1":[0,0,25], "C-P2":[0,0,25]};
function scene() {
  return {az:33, el:32, center:[0,0,0], span:680, pan:[0,0], spread:0,
          hidden:[], variant:"E", lift:0, highlight:""};
}
function camera(w,h,s) {
  const x=s.az*Math.PI/180, y=s.el*Math.PI/180;
  const ca=Math.cos(x), sa=Math.sin(x), ce=Math.cos(y), se=Math.sin(y);
  const scale=Math.min(w,1.75*h)/s.span;
  return (a,b,c)=>{
    a-=s.center[0]; b-=s.center[1]; c-=s.center[2];
    const along=-sa*a+ca*b;
    return [w*(.5+s.pan[0])+scale*(ca*a+sa*b),
            h*(.5+s.pan[1])-scale*(se*along+ce*c), -ce*along+se*c];
  };
}
function displacement(key,s) {
  const v=offset[key]||[0,0,149];
  return [v[0]*s.spread,v[1]*s.spread,v[2]*s.spread+(key==="T-TR"?s.lift:0)];
}
function render(meshes,w,h,s) {
  const screen = camera(w,h,s);
  const depth=new Float32Array(w*h).fill(-Infinity);
  const id=new Uint8Array(w*h);
  const rgba=new Uint8ClampedArray(w*h*4);
  function paint(i,r,g,b) {
    const q=4*i;
    rgba[q]=r; rgba[q+1]=g; rgba[q+2]=b; rgba[q+3]=255;
  }
  function face(a,b,c,color,part) {
    const dx=b[0]-a[0], dy=b[1]-a[1], ex=c[0]-a[0], ey=c[1]-a[1];
    const det=dx*ey-ex*dy;
    if (Math.abs(det)<1e-7) return;
    const x0=Math.max(0,Math.ceil(Math.min(a[0],b[0],c[0])));
    const x1=Math.min(w-1,Math.floor(Math.max(a[0],b[0],c[0])));
    const y0=Math.max(0,Math.ceil(Math.min(a[1],b[1],c[1])));
    const y1=Math.min(h-1,Math.floor(Math.max(a[1],b[1],c[1])));
    if(x0>x1 || y0>y1) return;
    const dz=b[2]-a[2], fz=c[2]-a[2];
    for(let y=y0;y<=y1;y++) {
      const py=y-a[1];
      for(let x=x0;x<=x1;x++) {
        const px=x-a[0], u=(px*ey-py*ex)/det, v=(py*dx-px*dy)/det;
        if(u < -1e-7 || v < -1e-7 || u+v>1.0000001) continue;
        const z=a[2]+u*dz+v*fz, i=y*w+x;
        if(z>depth[i]) {
          depth[i]=z; id[i]=part;
          paint(i,color[0],color[1],color[2]);
        }
      }
    }
  }
  const edgeList=[];
  keys.forEach((key,index)=>{
    if(s.hidden.includes(key)) return;
    const mesh=meshes[key==="T-TR" && s.variant==="Round"?"Round":key];
    const {xyz,indices,edges}=mesh;
    const points=[], [tx,ty,tz]=displacement(key,s);
    for(let i=0;i<xyz.length;i+=3) points.push(screen(xyz[i]+tx,xyz[i+1]+ty,xyz[i+2]+tz));
    const hex=s.highlight===key?"#ffac3c":parts[key][1];
    const base=[1,3,5].map(k=>parseInt(hex.slice(k,k+2),16));
    for(let i=0;i<indices.length;i+=3) {
      const a=indices[i], b=indices[i+1], c=indices[i+2];
      const dx=xyz[3*b]-xyz[3*a], dy=xyz[3*b+1]-xyz[3*a+1], dz=xyz[3*b+2]-xyz[3*a+2];
      const ex=xyz[3*c]-xyz[3*a], ey=xyz[3*c+1]-xyz[3*a+1], ez=xyz[3*c+2]-xyz[3*a+2];
      const nx=dy*ez-dz*ey, ny=dz*ex-dx*ez, nz=dx*ey-dy*ex;
      const norm=Math.hypot(nx,ny,nz);
      const light=.53+.54*Math.max(0,(-.38*nx-.38*ny+.84*nz)/norm)+.14*Math.max(0,nx/norm);
      const tint=.07;
      const rgb=base.map(value=>light*value+tint*(255-value));
      face(points[a],points[b],points[c],rgb,index+1);
    }
    edgeList.push([points,edges]);
  });
  // Draw trimmed creases only where the frontmost triangle permits them.
  const thickness=Math.max(.55,w/2800);
  const zTolerance=s.span/w*1.65;
  for(const [points,edges] of edgeList) {
    for(let i=0;i<edges.length;i+=2) {
      const a=points[edges[i]], b=points[edges[i+1]];
      const n=Math.ceil(Math.hypot(a[0]-b[0],a[1]-b[1])) || 1;
      for(let j=0;j<=n;j++) {
        const t=j/n, x=a[0]+(b[0]-a[0])*t, y=a[1]+(b[1]-a[1])*t;
        const z=a[2]+(b[2]-a[2])*t;
        for(let v=Math.ceil(y-thickness);v<=y+thickness;v++) {
          for(let u=Math.ceil(x-thickness);u<=x+thickness;u++) {
            const at=v*w+u;
            if(u>=0 && u<w && v>=0 && v<h && depth[at]<=z+zTolerance) paint(at,28,54,75);
          }
        }
      }
    }
  }
  return {rgba,id,screen};
}
if(typeof module!=="undefined") module.exports={scene,render,keys,parts,displacement,camera};
