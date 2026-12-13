const byId = id=>document.getElementById(id);
const meshes=JSON.parse(byId("mesh").textContent);
const canvas=document.querySelector("canvas"), ctx=canvas.getContext("2d");
let s=scene(), buffer, drag=null, pending=false, closeup=false;
const switches={};
for(const key of keys) {
  const label=document.createElement("label"), input=document.createElement("input");
  const swatch=document.createElement("i");
  swatch.style.background=parts[key][1];
  input.type="checkbox"; input.checked=true; switches[key]=input;
  input.onchange=()=>{
    s.hidden=keys.filter(k=>!switches[k].checked);
    if(s.hidden.includes(s.highlight)) s.highlight="";
    update();
  };
  label.append(input,swatch,parts[key][0]," · "+key);
  byId("list").append(label);
}
function draw() {
  pending=false;
  const ratio=Math.min(2,window.devicePixelRatio+0.5,2000/Math.max(1,canvas.clientWidth));
  const w=canvas.width=Math.max(1,Math.round(canvas.clientWidth*ratio));
  const h=canvas.height=Math.max(1,Math.round(canvas.clientHeight*ratio));
  buffer=render(meshes,w,h,s);
  ctx.putImageData(new ImageData(buffer.rgba,w,h),0,0);
  ctx.font="600 "+Math.round(13*ratio)+"px system-ui";
  function tag(key,point,text,dx,dy) {
    if(s.hidden.includes(key)) return;
    const move=displacement(key,s);
    const [x,y]=buffer.screen(...point.map((v,i)=>v+move[i]));
    if(x<0||x>w||y<0||y>h) return;
    const len=ctx.measureText(text).width+16*ratio;
    const u=Math.min(w-len/2,Math.max(len/2,x+dx*ratio));
    const v=Math.min(h-14*ratio,Math.max(14*ratio,y+dy*ratio));
    ctx.strokeStyle="#204359";ctx.lineWidth=ratio;
    ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(u,v);ctx.stroke();
    ctx.fillStyle="#173950";ctx.fillRect(u-len/2,v-12*ratio,len,24*ratio);
    ctx.fillStyle="white";ctx.textAlign="center";ctx.fillText(text,u,v+4*ratio);
  }
  if(byId("tags").checked) {
    if(closeup) {
      tag("T-TR",[160+(s.variant==="E"?4.77:4.5),0,8],s.variant==="E"?"9.54 along X":"Ø9.00",52,-45);
      tag("T-TR",[160,-4.5,8],"9.00 across Y",-10,40);
    } else if(Math.abs(s.el)>12) {
      tag("T-TR",[-150,-55,8],"P1 · round",-34,49);
      tag("T-TR",[150,-55,8],"P2 · slot",34,49);
      tag("T-TR",[160,0,8],"B3 · "+s.variant,65,-42);
    }
  }
}
function update() {
  for(const key of keys) switches[key].checked=!s.hidden.includes(key);
  byId("option").value=s.variant;
  byId("amount").textContent=Math.round(s.spread*100)+"%";
  byId("spread").value=Math.round(s.spread*100);
  byId("count").textContent=(10-s.hidden.length)+" / 10";
  byId("selection").textContent=s.highlight?s.highlight+" · "+parts[s.highlight][0]:"Select a component";
  byId("readout").textContent=closeup?"Isolated tray · X = 160, Y = 0 mm":(s.variant==="E"?"E · X half-run 0.270 mm":"Round · A, B, C2 and D");
  if(!pending){ pending=true; requestAnimationFrame(draw); }
}
function view(mods={}) {
  s={...scene(),variant:s.variant,...mods};
  closeup=mods.span===24;
  update();
}
byId("reset").onclick=()=>view();
byId("top").onclick=()=>view({az:0,el:90,span:570});
byId("side").onclick=()=>view({az:0,el:0,span:490});
byId("detail").onclick=()=>view({az:0,el:82,center:[160,0,8],span:24,hidden:keys.filter(k=>k!=="T-TR")});
byId("explode").onclick=()=>view({spread:1,el:23,span:805,center:[0,0,60]});
byId("spread").oninput=()=>{
  const spread=Number(byId("spread").value)/100;
  if(closeup) view();
  s.spread=spread; s.center=[0,0,60*spread]; s.el=32-9*spread; s.span=680+125*spread;
  update();
};
byId("tags").onchange=update;
byId("option").onchange=()=>{s.variant=byId("option").value;update();};
function zoom(factor){s.span=Math.max(5,Math.min(2000,s.span*factor));update();}
byId("plus").onclick=()=>zoom(.8);
byId("minus").onclick=()=>zoom(1.25);
canvas.onwheel=e=>{e.preventDefault();zoom(Math.exp(e.deltaY*.001));};
canvas.oncontextmenu=e=>e.preventDefault();
canvas.onpointerdown=e=>{
  canvas.setPointerCapture(e.pointerId);
  drag={x:e.clientX,y:e.clientY,pan:e.shiftKey||e.button>0,moved:false};
};
function move(dx,dy,pan) {
  if(pan){s.pan[0]+=dx/canvas.clientWidth;s.pan[1]+=dy/canvas.clientHeight;}
  else{s.az-=dx*.35;s.el=Math.min(90,Math.max(-90,s.el+dy*.35));}
  update();
}
canvas.onpointermove=e=>{
  if(!drag) return;
  const dx=e.clientX-drag.x, dy=e.clientY-drag.y;
  if(!drag.moved && Math.abs(dx)+Math.abs(dy)<3) return;
  drag.moved=true; drag.x=e.clientX; drag.y=e.clientY;
  move(dx,dy,drag.pan);
};
canvas.onpointerup=e=>{
  if(drag && !drag.moved && buffer) {
    const x=Math.floor(e.offsetX*canvas.width/canvas.clientWidth);
    const y=Math.floor(e.offsetY*canvas.height/canvas.clientHeight);
    const key=keys[buffer.id[y*canvas.width+x]-1]||"";
    s.highlight=s.highlight===key?"":key;
    update();
  }
  drag=null;
};
canvas.onpointercancel=()=>{drag=null;};
canvas.onkeydown=e=>{
  const dirs={ArrowLeft:[-22,0],ArrowRight:[22,0],ArrowUp:[0,-22],ArrowDown:[0,22]};
  if(dirs[e.key]){e.preventDefault();move(...dirs[e.key],e.shiftKey);}
};
window.addEventListener("resize",update);
update();
