// Draw a .glb as the look file beside it says, in three.js, and save the picture: a reader of the format that is not Blender.
// A shader written from the formula in references/look-file.md; tests/test_viewers.py holds its picture against Blender's render.
//
//   node tests/look_three.js scene.glb scene.look.json out.png '{"position":[0,0,16],"fov":20}'
//
// The camera is the only thing it is told besides the two files (neither is about the shot): it stands at `position` in glTF axes and
// looks down -Z with the vertical field of view `fov`. "antialias": false samples each pixel once, at its centre. Installing: see tests/view_gltf.js.
// It draws the frame the file rests at: a light's `follows` and shape keys are ignored.
const http = require('http'), fs = require('fs'), path = require('path'); const { chromium } = require('playwright');
const [glb, look, png, camera] = process.argv.slice(2);
const PAGE=`<!doctype html><body style="margin:0">
<script type="importmap">{"imports":{"three":"/three/build/three.module.js","three/addons/":"/three/examples/jsm/"}}</script>
<script type="module">
import * as THREE from 'three'; import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
try {
const L=await (await fetch('/look')).json(); const W=L.picture.width,H=L.picture.height;
const C=JSON.parse(new URLSearchParams(location.search).get('camera'));
const R=new THREE.WebGLRenderer({antialias:C.antialias!==false,alpha:true,preserveDrawingBuffer:true}); R.setPixelRatio(1); R.setSize(W,H); R.setClearColor(0,0); document.body.appendChild(R.domElement);
const gltf=await new GLTFLoader().loadAsync('/glb'); const scene=new THREE.Scene(); scene.add(gltf.scene); scene.updateMatrixWorld(true);
const vert=\`uniform float push; varying vec3 vN; varying vec3 vP; varying vec2 vUv;
void main(){ vUv=uv; vec4 w=modelMatrix*vec4(position,1.0); vN=normalize(transpose(inverse(mat3(modelMatrix)))*normal); w.xyz+=vN*push; vP=w.xyz; gl_Position=projectionMatrix*viewMatrix*w; }\`;
const inkFrag=\`uniform vec3 colour; void main(){ gl_FragColor=vec4(colour,1.0); 
#include <colorspace_fragment>
}\`;
const ink=(hex,push,side)=>new THREE.ShaderMaterial({uniforms:{colour:{value:new THREE.Color(hex)},push:{value:push}},vertexShader:vert,fragmentShader:inkFrag,side});
function toon(e,src){
  const t=L.lights[e.light].towards, U={push:{value:0},light:{value:new THREE.Vector3(...t)},at:{value:e.at},soft:{value:e.soft}}; const D=[];
  const col=(k,h)=>U[k]={value:new THREE.Color(h)}, num=(k,v)=>U[k]={value:v};
  if(e.base_picture){D.push('PICTURE'); U.map={value:src.emissiveMap}; U.mul={value:new THREE.Vector3(...e.shade_multiply)};} else {col('base',e.base); col('shadow',e.shadow);}
  if(e.cast){D.push('CAST'); num('castAt',e.cast.at); num('castSoft',e.cast.soft);}
  if(e.lift){D.push('LIFT'); col('liftC',e.lift.colour); num('liftEdge',e.lift.edge); num('liftSoft',e.lift.soft);}
  if(e.deep){D.push('DEEP'); col('deepC',e.deep.colour); num('deepAt',e.deep.at); num('deepSoft',e.deep.soft);}
  if(e.fade){D.push('FADE'); col('fadeC',e.fade.colour); num('from',e.fade.from); num('to',e.fade.to);}
  if(e.highlight){D.push('HIGH'); const h=e.highlight; col('hiC',h.colour); num('hiK',h.strength); num('hiEdge',h.edge); num('hiSoft',h.soft);}
  if(e.rim){D.push('RIM'); const r=e.rim; col('rimC',r.colour); num('rimK',r.strength); num('rimEdge',r.edge); num('rimSoft',r.soft);}
  const decl=Object.entries(U).filter(([k])=>k!=='push').map(([k,u])=>'uniform '+(u.value.isTexture?'sampler2D':u.value.isColor||u.value.isVector3?'vec3':'float')+' '+k+';').join('\\n');
  const frag=D.map(d=>'#define '+d).join('\\n')+'\\n'+decl+\`
  varying vec3 vN; varying vec3 vP; varying vec2 vUv;
  float S(float x,float e,float s){ return smoothstep(e-s*0.5,e+s*0.5,x); }
  void main(){
    vec3 n=normalize(vN); if(!gl_FrontFacing) n=-n; vec3 v=normalize(cameraPosition-vP); vec3 l=light; float lit=dot(n,l);
    float tone=S(lit,at,soft);
  #ifdef CAST
    tone=min(tone,S(lit,castAt,castSoft));
  #endif
  #ifdef PICTURE
    vec3 b=texture2D(map,vUv).rgb; vec3 c=mix(b*mul,b,tone);
  #else
    vec3 c=mix(shadow,base,tone);
  #endif
  #ifdef LIFT
    c=mix(c,liftC,S(dot(n,v),liftEdge,liftSoft)*(1.0-tone));
  #endif
  #ifdef DEEP
    c=mix(deepC,c,S(lit,deepAt,deepSoft));
  #endif
  #ifdef FADE
    float u=clamp((vP.y-from)/(to-from),0.0,1.0); c=mix(c,fadeC,u*u*(3.0-2.0*u));
  #endif
  #ifdef HIGH
    c=mix(c,hiC,hiK*S(dot(n,normalize(l+v)),hiEdge,hiSoft));
  #endif
  #ifdef RIM
    c=mix(c,rimC,rimK*S(1.0-dot(n,v),rimEdge,rimSoft)*S(lit,0.0,0.2));
  #endif
    gl_FragColor=vec4(c,1.0);
    #include <colorspace_fragment>
  }\`;
  return new THREE.ShaderMaterial({uniforms:U,vertexShader:vert,fragmentShader:frag,side:src.side});
}
const byName=Object.fromEntries(L.materials.map(e=>[e.name,e])); const meshes=[]; gltf.scene.traverse(o=>{if(o.isMesh)meshes.push(o)}); const used={};
for(const m of meshes){ const e=byName[m.material.name]; used[m.material.name]=e.kind; m.userData.paint=m.material.name;
  if(e.kind==='toon') m.material=toon(e,m.material); else if(e.kind==='ink') m.material=ink(e.colour,0,THREE.FrontSide); else if(e.kind!=='file') throw new Error('no way to draw '+e.name); }
for(const line of L.outlines){ if(line.in_mesh) continue; const name=line.node[line.node.length-1]; let node=null; gltf.scene.traverse(o=>{if(o.userData.name===name)node=o});
  const parts=node.isMesh?[node]:node.children.filter(c=>c.isMesh); for(const p of parts){ const s=new THREE.Mesh(p.geometry,ink((line.by_material||{})[p.userData.paint]||line.colour,line.width_m,THREE.BackSide)); p.add(s); } }
const cam=new THREE.PerspectiveCamera(C.fov,W/H,0.1,100); cam.position.set(...C.position);
R.render(scene,cam); window.result={png:R.domElement.toDataURL('image/png'),used};
} catch(e) { window.result={error:String(e&&e.stack||e)}; }
</script></body>`;
(async()=>{
  const server=http.createServer((q,r)=>{const u=q.url.split('?')[0]; if(u==='/'){r.writeHead(200,{'Content-Type':'text/html'});return r.end(PAGE);}
    const f=u==='/glb'?glb:u==='/look'?look:u.startsWith('/three/')?path.join(__dirname,'node_modules',u):null;
    if(!f||!fs.existsSync(f)){if(u!=='/favicon.ico'){console.log('look_three: not found: '+(f||u)); process.exitCode=1; r.writeHead(404); r.end(); return process.exit(1);} r.writeHead(404);return r.end();} r.writeHead(200,{'Content-Type':f.endsWith('.js')?'text/javascript':'application/octet-stream'}); fs.createReadStream(f).pipe(r);});
  await new Promise(d=>server.listen(0,'127.0.0.1',d));
  const b=await chromium.launch({args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']}); const p=await b.newPage();
  p.on('console',m=>{if(m.type()==='error')console.log(m.text().slice(0,600))});
  await p.goto('http://127.0.0.1:'+server.address().port+'/?camera='+encodeURIComponent(camera)); await p.waitForFunction(()=>window.result,null,{timeout:120000}); const res=await p.evaluate(()=>window.result);
  if(res.png){fs.writeFileSync(png,Buffer.from(res.png.split(',')[1],'base64')); delete res.png;} console.log(JSON.stringify(res)); await b.close(); server.close();
})();
