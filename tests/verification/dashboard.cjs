// Exercise the embedded application with real raster canvases and a minimal DOM.
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {createCanvas} = require('@napi-rs/canvas');

const page = fs.readFileSync(path.join(__dirname, '../../visualizations/interactive/WS15_Dashboard.html'), 'utf8');
assert(!/src=["']https?:/i.test(page));
const elements = {};
for (const [, id] of page.matchAll(/id="([^"]+)"/g)) {
    elements[id] = {
        value: id === 'explode' ? 45 : '',
        options: [],
        add(option) { this.options.push(option.value); },
        insertAdjacentHTML(_, html) { this.content = (this.content || '') + html; }
    };
}
for (const name of ['cad', 'hist']) {
    elements[name] = Object.assign(createCanvas(640, 360), {
        clientWidth: 640, clientHeight: 360, setPointerCapture() {}
    });
}
const api = {
    document: {getElementById: id => elements[id]},
    window: {devicePixelRatio: 1},
    Option: function (label, value) { this.value = value; }
};
const {cad, hist, explode, channel, reset} = elements;
function pixels(canvas) {
    const bytes = canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height).data;
    assert(bytes.some(v => v > 0), 'empty image');
    return createHash('sha256').update(bytes).digest('hex');
}
vm.runInNewContext(page.split('<script>')[1].split('</script>')[0], api, {timeout: 10000});
assert.equal(channel.options.length, 13);
const plots = new Set();
for (const key of channel.options) {
    channel.value = key;
    channel.onchange();
    assert(!/NaN|undefined/.test(elements.kpi.innerHTML + elements.distribution.textContent));
    plots.add(pixels(hist));
}
assert.equal(plots.size, 13);
const initial = pixels(cad);
explode.value = 0;
explode.oninput();
const assembled = pixels(cad);
assert.notEqual(initial, assembled);
cad.onpointerdown({clientX: 0, clientY: 0, pointerId: 1});
cad.onpointermove({clientX: 20, clientY: 10});
cad.onpointerup();
assert.notEqual(assembled, pixels(cad));
reset.onclick();
assert.equal(initial, pixels(cad));
api.window.devicePixelRatio = 2;
api.window.onresize();
assert.equal(cad.width, 1280);
assert.equal(hist.height, 720);
console.log('PASS | 13 distinct histograms, assembly, explode, rotate, exact pixel reset, resize. Skia + DOM adapter.');
