// Read one camera specification per line and stream RGBA pixels to the figure builder.
const fs = require("node:fs");
const path = require("node:path");
const readline = require("node:readline");
const {scene,render} = require("./renderer.js");
const viewer = path.resolve(__dirname, "../../visualizations/interactive/assembly.html");
const text = fs.readFileSync(viewer,"utf8");
const meshes = JSON.parse(text.split('type="application/json">')[1].split("</script>")[0]);
const input = readline.createInterface({input:process.stdin});
input.on("line",line=>{
  const {width,height,options}=JSON.parse(line);
  const image=render(meshes,width,height,{...scene(),...options});
  process.stdout.write(Buffer.from(image.rgba.buffer));
});
