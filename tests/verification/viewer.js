// Execute the actual embedded script with a minimal DOM adapter and inspect rendered pixel buffers.
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const {createHash} = require("node:crypto");
const root=path.resolve(__dirname,"../..");
const file=fs.readFileSync(path.join(root,"visualizations/interactive/assembly.html"),"utf8");
assert(!/src=["']https?:/i.test(file));
const mesh=file.split('type="application/json">')[1].split("</script>")[0];
const models=JSON.parse(mesh);
assert.equal(Object.keys(models).length,11);
for(const [key,m] of Object.entries(models)){
  const name=key==="Round"?"Round/T-TR":"E/"+key;
  const source=fs.readFileSync(path.join(root,"cad/components/"+name+".step"));
  assert.equal(m.source,createHash("sha256").update(source).digest("hex"));
  assert(m.xyz.every(Number.isFinite));
  assert([...m.edges,...m.indices].every(i=>Number.isInteger(i)&&i>=0&&i<m.xyz.length/3));
}
const elements={};
for(const tag of file.matchAll(/ id="([\w-]+)"/g)) elements[tag[1]]={append(){},style:{}};
elements.mesh.textContent=mesh;
elements.tags.checked=true;
let image,labels=0;
const context={
  putImageData(data){image=data;}, measureText(text){return {width:7*text.length};},
  beginPath(){}, moveTo(){}, lineTo(){}, stroke(){}, fillRect(){}, fillText(){labels++;}
};
const canvas={clientWidth:850,clientHeight:540,getContext(){return context;},setPointerCapture(){}};
const api=vm.createContext({
  document:{getElementById:k=>elements[k],querySelector:()=>canvas,createElement:()=>({style:{},append(){}})},
  window:{devicePixelRatio:1,addEventListener(){}},requestAnimationFrame:callback=>callback(),
  ImageData:class {constructor(bytes){this.data=bytes;}}
});
const run=statement=>vm.runInContext(statement,api);
run(file.split("<script>")[1].split("</script>")[0]);
const pixels=()=>createHash("sha256").update(image.data).digest("hex");
const initial=pixels();
assert(labels>=3);
assert(run('buffer.id.some(i=>i>0)'));
function change(action) {
  const old=pixels();
  action();
  assert.notEqual(old,pixels());
}
change(()=>elements.explode.onclick());
assert.equal(run("s.spread"),1);
change(()=>elements.top.onclick());
change(()=>elements.side.onclick());
change(()=>elements.reset.onclick());
assert.equal(initial,pixels());
change(()=>canvas.onkeydown({key:"ArrowLeft",preventDefault(){}}));
change(()=>canvas.onkeydown({key:"ArrowUp",shiftKey:true,preventDefault(){}}));
change(()=>elements.plus.onclick());
change(()=>run('switches["T-TR"].checked=false; switches["T-TR"].onchange()'));
assert.equal(elements.count.textContent,"9 / 10");
change(()=>elements.detail.onclick());
assert.equal(elements.count.textContent,"1 / 10");
change(()=>{elements.option.value="Round";elements.option.onchange();});
const hit=run("buffer.id.findIndex(i=>i>0)");
assert(hit>=0);
canvas.onpointerdown({clientX:1,clientY:1});
canvas.onpointerup({offsetX:(hit%canvas.width+.25)/1.5,offsetY:(Math.floor(hit/canvas.width)+.25)/1.5});
assert.equal(run("s.highlight"),"T-TR");
change(()=>{elements.spread.value=40;elements.spread.oninput();});
assert.equal(run("s.spread"),.4);
assert.equal(elements.count.textContent,"10 / 10");
console.log("PASS | 11 mesh digests, depth rendering, variants, labels, selection, views, pan, rotate, zoom, visibility and explosion (Node DOM adapter)");
