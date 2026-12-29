// Open exported files in a real viewer (three.js in a headless browser), say what each mesh became, and save a picture beside the file.
// For what a file check cannot see, such as whether an outline shows as a line and follows a shape key. tests/test_viewers.py runs it
// in the suite; it also works by hand.
//
//   npm install --no-save --prefix tests gltf-validator@2.0.0-dev.3.10 three@0.188.0 playwright@1.63.0
//       (name every package in one command: --no-save removes the ones left out. Playwright also needs its Chromium:
//        npx --prefix tests playwright install chromium)
//   node tests/view_gltf.js scene.glb            the first clip is set to its start
//   node tests/view_gltf.js scene.glb 1          ... to its end (any number from 0 to 1)
//
// For each file it prints one line of JSON: whether it loaded, and for every mesh its material, the three.js material type
// (MeshBasicMaterial is unlit), which sides are drawn (0 front only, 2 both), and the shape-key weights after the clip was applied.
// No Draco or meshopt decoder is set unless asked, on purpose: a file that requires one is refused, as a plain viewer would refuse it.
//   node tests/view_gltf.js --decoders scene.glb          with three.js's own Draco and meshopt decoders set
const http = require('http'), fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
const HERE = __dirname, decoders = process.argv.includes('--decoders'), files = process.argv.slice(2).filter((a) => isNaN(a) && a !== '--decoders'), time = parseFloat(process.argv.slice(2).find((a) => !isNaN(a)) || '0');
const PAGE = `<!doctype html><body style="margin:0;background:#fff">
<script type="importmap">{"imports": {"three": "/three/build/three.module.js", "three/addons/": "/three/examples/jsm/"}}</script>
<script type="module">
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
const q = new URLSearchParams(location.search), time = parseFloat(q.get('t'));
const renderer = new THREE.WebGLRenderer({antialias: true, preserveDrawingBuffer: true}); renderer.setSize(900, 600); document.body.appendChild(renderer.domElement);
const scene = new THREE.Scene(); scene.background = new THREE.Color(0xffffff);
scene.add(new THREE.DirectionalLight(0xffffff, 3).translateX(3).translateY(5).translateZ(4)); scene.add(new THREE.AmbientLight(0xffffff, 0.3));
window.result = null;
const loader = new GLTFLoader();
if (q.get('decoders') === '1') {
  const { DRACOLoader } = await import('three/addons/loaders/DRACOLoader.js'), { MeshoptDecoder } = await import('three/addons/libs/meshopt_decoder.module.js');
  loader.setDRACOLoader(new DRACOLoader().setDecoderPath('/three/examples/jsm/libs/draco/gltf/')); loader.setMeshoptDecoder(MeshoptDecoder);
}
loader.load('/file', (gltf) => {
  scene.add(gltf.scene);
  if (gltf.animations.length) { const mixer = new THREE.AnimationMixer(gltf.scene); mixer.clipAction(gltf.animations[0]).play(); mixer.setTime(time * gltf.animations[0].duration * 0.999); }
  const box = new THREE.Box3().setFromObject(gltf.scene), size = box.getSize(new THREE.Vector3()).length() || 1, mid = box.getCenter(new THREE.Vector3());
  const cam = new THREE.PerspectiveCamera(30, 1.5, size / 100, size * 100); cam.position.copy(mid).add(new THREE.Vector3(0.3, 0.25, 1).multiplyScalar(size * 1.6)); cam.lookAt(mid);
  const meshes = []; gltf.scene.traverse((o) => { if (o.isMesh) meshes.push({name: o.name, material: o.material.name, type: o.material.type, sides: o.material.side, points: o.geometry.attributes.position.count, skinned: !!o.isSkinnedMesh,
    colour: o.material.color ? '#' + o.material.color.getHexString() : null, glow: o.material.emissive ? '#' + o.material.emissive.getHexString() : null,
    shape_keys: o.morphTargetInfluences ? o.morphTargetInfluences.map((x) => +x.toFixed(3)) : []}); });
  // set the first shape key of the first mesh by hand, as game code would: does any other mesh follow?
  let follows = null; const keyed = []; gltf.scene.traverse((o) => { if (o.isMesh && o.morphTargetInfluences && o.morphTargetInfluences.length) keyed.push(o); });
  if (keyed.length > 1) { const was = keyed.map((o) => o.morphTargetInfluences[0]); keyed[0].morphTargetInfluences[0] = 0.25; follows = keyed.slice(1).some((o) => o.morphTargetInfluences[0] === 0.25); keyed.forEach((o, i) => { o.morphTargetInfluences[0] = was[i]; }); }
  renderer.render(scene, cam);
  window.result = {loaded: true, meshes, set_by_hand_follows: follows, clips: gltf.animations.map((a) => ({name: a.name, tracks: a.tracks.map((t) => t.name)}))};
}, undefined, (e) => { window.result = {loaded: false, error: String(e && e.message || e)}; });
</script></body>`;

(async () => {
  let current = null;
  const server = http.createServer((req, res) => {
    const url = req.url.split('?')[0];
    const file = url === '/file' ? current : url.startsWith('/three/') ? path.join(HERE, 'node_modules', url) : null;
    if (url === '/') { res.writeHead(200, {'Content-Type': 'text/html'}); return res.end(PAGE); }
    if (!file || !fs.existsSync(file)) { res.writeHead(404); return res.end(); }
    res.writeHead(200, {'Content-Type': file.endsWith('.js') ? 'text/javascript' : file.endsWith('.wasm') ? 'application/wasm' : 'application/octet-stream'}); fs.createReadStream(file).pipe(res);
  });
  await new Promise((done) => server.listen(0, '127.0.0.1', done));
  const port = server.address().port;
  const browser = await chromium.launch({args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']});
  const page = await browser.newPage({viewport: {width: 900, height: 600}});
  for (const f of files) {
    current = path.resolve(f);
    await page.goto(`http://127.0.0.1:${port}/?t=${time}&decoders=${decoders ? 1 : 0}`);
    await page.waitForFunction(() => window.result !== null, null, {timeout: 120000});
    const r = await page.evaluate(() => window.result); r.file = f;
    if (r.loaded) { r.picture = current.replace(/\.(glb|gltf)$/i, '') + `_three_${time}.png`; await page.screenshot({path: r.picture}); }
    console.log(JSON.stringify(r));
  }
  await browser.close(); server.close();
})();
