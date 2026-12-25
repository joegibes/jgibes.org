// Live 3D truck for /mn82/. Draws only while something moves, and starts on the same view as the still picture.
import {
  BackSide, Box3, Color, CustomToneMapping, DirectionalLight, DoubleSide, HemisphereLight, Mesh, MeshBasicMaterial, PCFShadowMap,
  PerspectiveCamera, PlaneGeometry, PMREMGenerator, Scene, ShaderChunk, ShaderMaterial, SphereGeometry, Vector3, WebGLRenderer,
} from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import S from './scene.json';

// Blender's AgX with its Medium High Contrast look
ShaderChunk.tonemapping_pars_fragment = ShaderChunk.tonemapping_pars_fragment.replace('vec3 CustomToneMapping( vec3 color ) { return color; }',
  'vec3 CustomToneMapping(vec3 color){vec3 c=pow(max(AgXToneMapping(color),0.),vec3(1./2.2));c=pow(c,vec3(1.28))*1.1;float l=dot(c,vec3(.2126,.7152,.0722));c=clamp(l+(c-l)*1.22,0.,1.);return pow(c,vec3(2.2));}');

// The softboxes already show up as reflections, so the lamps add only a little shine of their own
ShaderChunk.lights_physical_pars_fragment = ShaderChunk.lights_physical_pars_fragment.replace(/(reflectedLight\.directSpecular|clearcoatSpecularDirect) \+= irradiance/g, '$1 += .12 * irradiance').replace(/clearcoatSpecularDirect \+= ccIrradiance/g, 'clearcoatSpecularDirect += .01 * ccIrradiance');

const PARTS = ['servo', 'front-axle', 'battery', 'gearbox', 'driveshafts', 'rear-axle'];
// Where the camera goes for each part: angle around the truck, height, distance
const LOOK = [[62, 34, .88], [58, 17, .88], [48, 42, .88], [28, 40, .88], [16, 24, 1.2], [-42, 19, .9]];
const rad = Math.PI / 180, clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const calm = matchMedia('(prefers-reduced-motion: reduce)');

/** Softboxes from the Blender scene, seen in reflections and used as soft light. */
function studio(renderer) {
  const s = new Scene(), c = new Vector3(0, .06, -.12);
  const panel = (at, w, h, power, color = 0xffffff) => {
    const m = new Mesh(new PlaneGeometry(w, h), new MeshBasicMaterial({ color: new Color(color).multiplyScalar(power), side: DoubleSide }));
    m.position.set(...at).sub(c); m.lookAt(0, 0, 0); s.add(m);
  };
  s.add(new Mesh(new SphereGeometry(5), new MeshBasicMaterial({ color: new Color(.08, .086, .096), side: BackSide })));
  panel([.30, .62, .70], .55, .40, 3.2);
  panel([.25, .34, -.85], .45, .16, 7, 0xe6f2ff);
  panel([.90, .26, -.20], .70, .26, 1.8);
  panel([-.95, .52, -.86], 1.3, .8, .9);
  const p = new PMREMGenerator(renderer), t = p.fromScene(s, .015, .01, 20); p.dispose();
  s.traverse(o => { o.geometry?.dispose(); o.material?.dispose(); });
  return t.texture;
}

/** Soft contact shadow: a blurred rectangle worked out in the shader, no texture. */
function ground() {
  const [w, h] = S.ground.size, m = new Mesh(new PlaneGeometry(w + .3, h + .3), new ShaderMaterial({
    transparent: true, depthWrite: false, toneMapped: false,
    uniforms: { half2: { value: [w / 2, h / 2] }, all: { value: [w + .3, h + .3] } },
    vertexShader: 'varying vec2 p;uniform vec2 all;void main(){p=position.xy;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    fragmentShader: 'varying vec2 p;uniform vec2 half2;vec2 s(vec2 x,float b){return smoothstep(-b,b,x);}void main(){vec2 a=s(p+half2,.075)*s(half2-p,.075);vec2 c=s(p+half2,.02)*s(half2-p,.02);gl_FragColor=vec4(0.,0.,0.,.5*a.x*a.y+.18*c.x*c.y);}',
  }));
  m.rotation.x = -Math.PI / 2; m.position.set(S.ground.center[0], .0005, S.ground.center[1]); m.renderOrder = -1; return m;
}

export async function mount(box, { model, pins, onTouch, onLost }) {
  const canvas = document.createElement('canvas'), still = pins.map(p => p.style.cssText);
  const renderer = new WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: 'high-performance', failIfMajorPerformanceCaveat: !globalThis.mn82AnyGpu });
  renderer.toneMapping = CustomToneMapping; renderer.autoClear = false;
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = PCFShadowMap; renderer.shadowMap.autoUpdate = false;
  const scene = new Scene(), camera = new PerspectiveCamera(S.fov, S.frame[0] / S.frame[1], .2, 4);

  const loader = new GLTFLoader(); loader.setMeshoptDecoder(MeshoptDecoder);
  const { scene: truck } = await loader.loadAsync(model);
  scene.environment = studio(renderer); truck.position.z = S.shift; scene.add(truck, ground());
  const key = new DirectionalLight(0xfff8f0, 1.5); key.position.set(.30, .75, .55); key.target.position.set(0, .03, -.12); key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024); Object.assign(key.shadow.camera, { left: -.24, right: .24, top: .24, bottom: -.24, near: .3, far: 1.6 });
  key.shadow.radius = 3; key.shadow.normalBias = .0015; key.shadow.bias = -.0004; key.layers.enableAll(); 
  const sky = new HemisphereLight(0xffffff, 0x14161a, .5), edge = new DirectionalLight(0xdbedff, .8); edge.position.set(-.60, .34, -.40); sky.layers.enableAll(); edge.layers.enableAll();
  scene.add(key, key.target, sky, edge);

  const body = truck.getObjectByName('body'), parts = PARTS.map(n => truck.getObjectByName(n));
  const paint = new Set(); truck.traverse(o => { if (o.isMesh) { o.castShadow = !o.material.transparent; o.receiveShadow = true; } });
  body.traverse(o => { if (o.isMesh) { o.material = o.material.clone(); o.material.userData.o = o.material.opacity; o.material.userData.t = o.material.transparent; if (o.material.clearcoat) o.material.clearcoatRoughness = .2; paint.add(o.material); } });
  // Own materials for each part, so a lit one can drop the shading baked in under the frame
  const skins = parts.map(p => { const l = []; p.traverse(o => { if (o.isMesh) { o.material = o.material.clone(); l.push(o.material); } }); return l; });
  scene.updateMatrixWorld(true);
  const middle = parts.map(p => new Box3().setFromObject(p).getCenter(new Vector3()));
  const spots = S.pins?.map(p => new Vector3(...p)) ?? middle;

  // Everything that moves: now -> goal
  const home = { az: S.azimuth, el: S.elevation, d: S.distance, x: S.target[0], y: S.target[1], z: S.target[2] };
  const now = { ...home, dim: 0, body: 0 }, goal = { ...now };
  let part = -1, lit = -1, raf = 0, last = 0, seen = true, shape = '', ratio = Math.min(devicePixelRatio, 2), slow = 0, spin = 0, gone = false, pad = 0, wide = 1, tall = 1;

  function size() {
    const w = box.clientWidth, h = box.clientHeight; if (!w) return;
    // The canvas reaches into the padding around the picture, so a close view runs to the edge
    const [fw, fh, x, y, cw] = S.frame, k = cw / w; pad = parseFloat(getComputedStyle(box.parentElement).paddingLeft) || 0; wide = w + pad * 2; tall = h + pad;
    camera.setViewOffset(fw, fh, x - pad * k, y - pad * k, wide * k, tall * k);
    canvas.style.cssText += `;left:${-pad}px;top:${-pad}px;width:${wide}px;height:${tall}px`;
    renderer.setPixelRatio(ratio); renderer.setSize(wide, tall, false); wake();
  }
  function wake() { if (!raf && seen && !gone) { last = 0; raf = requestAnimationFrame(frame); } }
  const v = new Vector3();
  function frame(t) {
    raf = 0; if (gone) return;
    const dt = last ? Math.min(t - last, 50) : 16; const first = !last; last = t;
    if (spin && !held) { goal.az = now.az += spin * dt; spin *= Math.exp(-dt / 260); if (Math.abs(spin) < .002) spin = 0; }
    let moving = !!spin || held;
    for (const k in now) {
      const e = goal[k] - now[k], small = k === 'az' || k === 'el' ? .02 : .0003;
      if (Math.abs(e) < small || calm.matches) now[k] = goal[k];
      else { now[k] += e * (1 - Math.exp(-dt / (held ? 35 : k === 'body' ? 90 : 130))); moving = true; }
    }
    if (part < 0 && now.dim === 0) lit = -1;
    draw();
    // Too slow for this phone? Use fewer pixels
    if (!first && moving) { slow = t - (frame.p || t) > 26 ? slow + 1 : Math.max(0, slow - .5); if (slow > 12 && ratio > 1) { ratio = Math.max(1, ratio - .5); slow = 0; size(); } }
    frame.p = t;
    if (moving) raf = requestAnimationFrame(frame); else frame.p = 0;
  }
  function draw() {
    const a = now.az * rad, e = now.el * rad;
    camera.position.set(now.x + Math.cos(a) * Math.cos(e) * now.d, now.y + Math.sin(e) * now.d, now.z + Math.sin(a) * Math.cos(e) * now.d);
    camera.lookAt(now.x, now.y, now.z); camera.updateMatrixWorld();
    const b = now.body, state = b < .02 ? 'off' : b > .98 ? 'on' : 'move';
    body.visible = state !== 'off'; body.position.y = body.userData.y + (1 - b) * .05;
    if (state !== shape) { for (const m of paint) { const tr = state === 'move' || m.userData.t; if (m.transparent !== tr) { m.transparent = tr; m.needsUpdate = true; } } if (state !== 'move') renderer.shadowMap.needsUpdate = true; shape = state; }
    for (const m of paint) m.opacity = m.userData.o * (state === 'on' ? 1 : b);
    // The bare chassis is black, so it gets more light than the painted truck
    const bare = 1 - b; scene.environmentIntensity = .46 + bare * .86; key.intensity = 2.1 + bare * .3; sky.intensity = 1.1 + bare * .6; edge.intensity = .5 + bare * 1.6;
    renderer.clear(); camera.layers.set(0); renderer.toneMappingExposure = 1 - now.dim * .6; renderer.render(scene, camera);
    // The chosen part is drawn again on top, so the frame can't hide it
    if (lit >= 0 && b < .5) {
      const bake = v => { for (const m of skins[lit]) m.aoMapIntensity = v; };
      bake(1 - now.dim * .8); renderer.clearDepth(); camera.layers.set(1); renderer.toneMappingExposure = 1 + now.dim * .8; renderer.render(scene, camera); bake(1);
    }
    if (b < .5) spots.forEach((p, i) => { v.copy(p).project(camera); pins[i].style.left = (v.x + 1) / 2 * wide - pad + 'px'; pins[i].style.top = (1 - v.y) / 2 * tall - pad + 'px'; });
  }

  body.userData.y = body.position.y;
  const api = {
    select(i) {
      part = i; spin = 0; goal.body = 0;
      if (i < 0) { Object.assign(goal, home, { dim: 0 }); return wake(); }
      parts.forEach((p, n) => p.traverse(o => n === i ? o.layers.enable(1) : o.layers.disable(1))); lit = i;
      const [az, el, d] = LOOK[i], m = middle[i]; now.az -= Math.round((now.az - az) / 360) * 360;
      Object.assign(goal, { az, el, d, x: m.x * .85 + home.x * .15, y: m.y * .85 + home.y * .15, z: m.z * .85 + home.z * .15, dim: 1 }); wake();
    },
    body(on) { goal.body = +on; part = -1; Object.assign(goal, { d: home.d, x: home.x, y: home.y, z: home.z, dim: 0 }); wake(); },
    reset() { now.az -= Math.round((now.az - home.az) / 360) * 360; api.select(-1); goal.body = Math.round(now.body); wake(); },
    snap(to = {}) { Object.assign(goal, to); Object.assign(now, goal); if (part < 0) lit = -1; draw(); return canvas; },
    info: () => ({ ...renderer.info.render, ratio, now }),
  };

  // Drag to turn. Up and down still scrolls the page on a phone
  let held = false, px = 0, py = 0, pt = 0;
  canvas.style.touchAction = 'pan-y pinch-zoom';
  canvas.addEventListener('pointerdown', e => { if (e.button) return; held = true; px = e.clientX; py = e.clientY; pt = e.timeStamp; spin = 0; canvas.setPointerCapture(e.pointerId); goal.az = now.az; wake(); });
  canvas.addEventListener('pointermove', e => {
    if (!held) return; const k = 190 / box.clientWidth, dx = (e.clientX - px) * k, dy = (e.clientY - py) * k, ms = Math.max(1, e.timeStamp - pt);
    px = e.clientX; py = e.clientY; pt = e.timeStamp; goal.az += dx; spin = spin * .6 + dx / ms * .4;
    if (e.pointerType !== 'touch') goal.el = clamp(goal.el + dy, 4, 80);
    if (dx) onTouch?.(); wake();
  });
  const drop = e => { if (!held) return; held = false; if (e.type === 'pointercancel' || e.timeStamp - pt > 60 || calm.matches) spin = 0; wake(); };
  canvas.addEventListener('pointerup', drop); canvas.addEventListener('pointercancel', drop);
  canvas.tabIndex = 0; canvas.setAttribute('role', 'img'); canvas.setAttribute('aria-label', '3D model of the MN82. Use the arrow keys to turn it.');
  canvas.addEventListener('keydown', e => {
    const m = { ArrowLeft: [-15, 0], ArrowRight: [15, 0], ArrowUp: [0, 8], ArrowDown: [0, -8] }[e.key]; if (!m) return;
    e.preventDefault(); goal.az += m[0]; goal.el = clamp(goal.el + m[1], 4, 80); onTouch?.(); wake();
  });
  canvas.addEventListener('webglcontextlost', () => { gone = true; canvas.remove(); box.classList.remove('live'); pins.forEach((p, i) => { p.style.cssText = still[i]; }); onLost?.(); });

  new ResizeObserver(size).observe(box);
  new IntersectionObserver(([e]) => { seen = e.isIntersecting; if (seen) wake(); else { cancelAnimationFrame(raf); raf = 0; } }).observe(box);

  // Get every shader ready before showing anything, so the first drag is smooth
  body.visible = true; camera.layers.enableAll(); await renderer.compileAsync(scene, camera); camera.layers.set(0);
  renderer.shadowMap.needsUpdate = true; size(); cancelAnimationFrame(raf); raf = 0; draw();
  box.prepend(canvas);
  return api;
}
