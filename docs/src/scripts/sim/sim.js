// The browser simulation of the Simulate page: MuJoCo (WebAssembly) moves the robot, three.js draws it, the lidar is MuJoCo's ray cast,
// and nav-rs (WebAssembly) maps and drives. In the scanned office Spark draws the scan, a Gaussian splat.
//
// The scenes are made by make generate (simulation/oniri_sim/browser.py) from the generated robot: simulation/browser/generated/.
// The splat is not in git: make sim-assets puts it in simulation/browser/assets/. Without it the office is not offered.
// Plain JavaScript: the MuJoCo bindings are generated and have no types worth writing here.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import loadMujoco from '@mujoco/mujoco';
import mujocoWasm from '@mujoco/mujoco/mujoco.wasm?url';
import navWasm from '../../../../simulation/browser/onirik_nav.wasm?url';
import { loadNav, rangesFrom } from './nav.js';
import { index, scenes, splatUrl } from './scenes.js';

const XML = import.meta.glob('../../../../simulation/browser/generated/*.xml', { query: '?raw', import: 'default' });

const lidar = index.sensors.lidar;
const CFG = {
  vMax: 0.9, vBack: 0.4, wMax: 1.4,         // driving by hand, m/s and rad/s
  acc: 0.8, dec: 1.5, wAcc: 3.0,            // ramps, m/s² and rad/s²
  perRev: lidar.rays, rate: 10, range: lidar.range_m,   // robot.yaml: the lidar's rays a turn, 10 turns a second
  chunk: 120, maxPoints: 3000,
  scanBins: lidar.rays, scanPeriod: 0.1, scanRange: 8.0, bandZ: [0.05, 0.75],   // the 2D scan for nav-rs
  navDt: 0.05, navV: 0.6, navW: 1.0,
};

export async function start(root) {
  const $ = (name) => root.querySelector(`[data-sim="${name}"]`);
  const say = (msg) => { $('loading-msg').textContent = msg; };
  const fail = (err) => {
    console.error(err);
    $('loading').hidden = false;
    say(`The simulation could not start: ${err && err.message ? err.message : err}`);
  };
  try {
    await run(root, $, say);
  } catch (err) {
    fail(err);
  }
}

async function run(root, $, say) {
  const url = new URLSearchParams(location.search);
  // Only a scene of the list: anybody can type the address, and "constructor" is a name that every object answers to
  const has = (id) => typeof id === 'string' && Object.hasOwn(scenes, id);
  const sceneId = has(url.get('scene')) ? url.get('scene') : has(root.dataset.scene) ? root.dataset.scene : 'warehouse';
  const meta = scenes[sceneId];
  const css = getComputedStyle(root);
  const token = (name) => new THREE.Color(css.getPropertyValue(`--oni-${name}`).trim());

  for (const a of root.querySelectorAll('[data-scene-pick]')) {
    const id = a.dataset.scenePick;
    if (!scenes[id]) { a.remove(); continue; }
    a.setAttribute('aria-current', String(id === sceneId));
    const u = new URL(location.href); u.searchParams.set('scene', id); u.hash = root.id; a.href = u.search + u.hash;
  }
  if (meta.credits) { $('credits').textContent = meta.credits; $('credits').hidden = false; }

  say('Loading the physics engine (MuJoCo, 6 MB)…');
  const mj = await loadMujoco({ locateFile: () => mujocoWasm });
  say(`Loading the ${meta.title.toLowerCase()}…`);
  const xml = await XML[`../../../../simulation/browser/generated/${meta.file}`]();
  const model = mj.MjModel.from_xml_string(xml);
  const data = new mj.MjData(model);
  let nav = null;
  try { nav = await loadNav(navWasm); } catch (e) { console.warn('nav-rs did not load: driving by hand only', e); }

  const OBJ = mj.mjtObj;
  const idOf = (kind, name) => {
    const i = mj.mj_name2id(model, OBJ[kind].value, name);
    if (i < 0) throw new Error(`the scene has no ${kind} named ${name}`);
    return i;
  };
  const nameOf = (kind, i) => mj.mj_id2name(model, OBJ[kind].value, i) || '';
  const base = idOf('mjOBJ_BODY', 'base');
  const lidarBody = idOf('mjOBJ_BODY', 'lidar_unit');
  const lidarSite = idOf('mjOBJ_SITE', 'lidar');
  const camId = idOf('mjOBJ_CAMERA', 'oak_rgb');
  const actL = idOf('mjOBJ_ACTUATOR', 'wheel_left_motor'), actR = idOf('mjOBJ_ACTUATOR', 'wheel_right_motor');
  const wheelL = idOf('mjOBJ_BODY', 'wheel_left'), wheelR = idOf('mjOBJ_BODY', 'wheel_right');
  const wheelRadius = model.geom_size[3 * idOf('mjOBJ_GEOM', 'wheel_left')];
  const track = model.body_pos[3 * wheelL + 1] - model.body_pos[3 * wheelR + 1];
  const axleX = model.body_pos[3 * wheelL];
  const camAspect = model.cam_resolution[2 * camId] / model.cam_resolution[2 * camId + 1];

  const startPose = () => {
    mj.mj_resetDataKeyframe(model, data, 0);
    mj.mj_forward(model, data);
  };
  startPose();
  if (url.has('debug')) window.__sim = { mj, model, data };  // for tests

  const ngeom = model.ngeom;
  const geomBody = model.geom_bodyid.slice();
  const isRobot = new Uint8Array(ngeom);
  for (let i = 0; i < ngeom; i++) isRobot[i] = model.body_rootid[geomBody[i]] === base ? 1 : 0;
  $('lidar-height').textContent = `${Math.round(lidar.height_m * 1000)} mm`;

  // ---- three.js ------------------------------------------------------------------------------
  say('Building the scene…');
  THREE.Object3D.DEFAULT_UP.set(0, 0, 1);
  const view = $('view');
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.autoClear = false;
  view.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  const sky = token('bg');
  const light = sky.getHSL({}).l > 0.5; // the robot pages are always light; the docs can be dark
  scene.background = sky;
  if (!meta.splat) scene.fog = new THREE.Fog(sky, 18, 45);
  const sky0 = new THREE.HemisphereLight(new THREE.Color(1, 1, 1), token('glow'), 1.5);
  const sun = new THREE.DirectionalLight(new THREE.Color(1, 1, 1), 1.6);
  sun.position.set(-6, -9, 14);
  sun.target.position.set(4, 0, 0);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -16, right: 16, top: 16, bottom: -16, near: 1, far: 50 });
  sun.shadow.bias = -0.0005;
  // In a scan the robot takes the light of the room: the colour of its walls from above and of its floor from below (office.py),
  // from the ceiling, with a soft shadow on the scanned floor. A plane that draws only shadows catches it, over the splats.
  if (meta.light) {
    sky0.color.set(meta.light.sky);
    sky0.groundColor.set(meta.light.ground);
    sky0.intensity = 2.2;
    sun.intensity = 1.1;
    sun.shadow.mapSize.set(1024, 1024);
    Object.assign(sun.shadow.camera, { left: -1.5, right: 1.5, top: 1.5, bottom: -1.5, near: 0.5, far: 8 });
    sun.shadow.radius = 5;
    const catcher = new THREE.Mesh(new THREE.PlaneGeometry(60, 60), new THREE.ShadowMaterial({ opacity: 0.4, depthWrite: false }));
    catcher.position.z = 0.004;
    catcher.receiveShadow = true;
    catcher.renderOrder = 10;
    scene.add(catcher);
  }
  scene.add(sky0, sun, sun.target);

  const cam = new THREE.PerspectiveCamera(50, 1, 0.03, 200);
  cam.up.set(0, 0, 1);
  cam.layers.enable(1);                                 // layer 1: lidar points and the path, in the main view only
  const controls = new OrbitControls(cam, renderer.domElement);
  controls.enableDamping = true;
  // OrbitControls takes every touch for itself. On a touch screen an up or down swipe scrolls the page instead, as on the robot page
  // (gestures.ts): the view is most of the screen there, and a visitor could not get past it. Sideways it still turns the view
  if (matchMedia('(pointer: coarse)').matches) renderer.domElement.style.touchAction = 'pan-y';
  controls.maxPolarAngle = Math.PI * 0.495;
  if (meta.splat) {
    // Seen from high up the scan breaks into streaks: it was filmed low down, 99 % of it is under 1.9 m. Near level it holds, so the
    // view stays within 30 degrees of level and pans along the floor (2026-12-18). Since the camera stays over open floor (pullIn),
    // it may go 4 m from what it looks at, not 3 (2026-12-19).
    controls.minPolarAngle = Math.PI / 3;
    controls.maxDistance = 4;
    controls.screenSpacePanning = false;
  }
  const eye = new THREE.PerspectiveCamera(model.cam_fovy[camId], camAspect, 0.03, 80);

  const mats = new Map();
  const matFor = (r, g, b, a) => {
    const key = `${r},${g},${b},${a}`;
    if (!mats.has(key)) {
      mats.set(key, new THREE.MeshStandardMaterial({ color: new THREE.Color().setRGB(r, g, b, THREE.SRGBColorSpace), roughness: 0.8, metalness: 0.05,
        transparent: a < 1, opacity: a, depthWrite: a >= 1 }));
    }
    return mats.get(key);
  };
  const m4 = new THREE.Matrix4();
  const place = (obj, pos, mat, i) => {
    obj.position.set(pos[3 * i], pos[3 * i + 1], pos[3 * i + 2]);
    const k = 9 * i;
    m4.set(mat[k], mat[k + 1], mat[k + 2], 0, mat[k + 3], mat[k + 4], mat[k + 5], 0, mat[k + 6], mat[k + 7], mat[k + 8], 0, 0, 0, 0, 1);
    obj.quaternion.setFromRotationMatrix(m4);
  };
  const moving = [];                                    // [mesh, geom] of what moves: the robot
  const still = new Map();                              // material to the geometries of the world, merged into one mesh each
  {
    const gsize = model.geom_size, gtype = model.geom_type, rgba = model.geom_rgba, group = model.geom_group;
    const xpos = data.geom_xpos, xmat = data.geom_xmat;
    const tmp = new THREE.Object3D();
    for (let i = 0; i < ngeom; i++) {
      if (group[i] === 3 || rgba[4 * i + 3] === 0) continue;                              // rolling shapes and bare masses
      const name = nameOf('mjOBJ_GEOM', i);
      if (meta.splat && geomBody[i] === 0 && /^(floor|wall_)/.test(name)) continue;    // the scan is the picture of these
      const s = [gsize[3 * i], gsize[3 * i + 1], gsize[3 * i + 2]];
      let geo;
      switch (gtype[i]) {
        case 0: geo = new THREE.PlaneGeometry(60, 60); break;
        case 2: geo = new THREE.SphereGeometry(s[0], 20, 14); break;
        case 3: geo = new THREE.CapsuleGeometry(s[0], 2 * s[1], 6, 16).rotateX(Math.PI / 2); break;
        case 4: geo = new THREE.SphereGeometry(1, 20, 14).scale(s[0], s[1], s[2]); break;
        case 5: geo = new THREE.CylinderGeometry(s[0], s[0], 2 * s[1], 28).rotateX(Math.PI / 2); break;
        case 6: geo = new THREE.BoxGeometry(2 * s[0], 2 * s[1], 2 * s[2]); break;
        default: continue;
      }
      const mat = gtype[i] === 0 ? floorMaterial(token('surface-2'), token(light ? 'line' : 'glow')) : matFor(rgba[4 * i], rgba[4 * i + 1], rgba[4 * i + 2], rgba[4 * i + 3]);
      if (isRobot[i]) {
        const mesh = new THREE.Mesh(geo, mat);
        place(mesh, xpos, xmat, i);
        mesh.castShadow = mesh.receiveShadow = true;
        moving.push([mesh, i]);
        scene.add(mesh);
      } else if (gtype[i] === 0) {
        const mesh = new THREE.Mesh(geo, mat);
        place(mesh, xpos, xmat, i);
        mesh.receiveShadow = true;
        scene.add(mesh);
      } else {
        place(tmp, xpos, xmat, i);
        tmp.updateMatrix();
        geo.applyMatrix4(tmp.matrix);
        if (!still.has(mat)) still.set(mat, []);
        still.get(mat).push(geo.index ? geo.toNonIndexed() : geo);
      }
    }
    for (const [mat, geos] of still) {
      const mesh = new THREE.Mesh(mergeGeometries(geos), mat);
      mesh.castShadow = mesh.receiveShadow = true;
      mesh.matrixAutoUpdate = false;
      scene.add(mesh);
    }
  }

  // ---- the splat -----------------------------------------------------------------------------
  // Splats are drawn back to front, in an order that Spark sorts for one point of view. Two cameras draw each frame, the view
  // and the robot's camera, so each has its own SparkRenderer: with one, the order of the last camera sorted was used by both,
  // and the scan flickered between the two orders.
  let eyeSpark = null;
  if (meta.splat) {
    say(`Loading the scan (${(meta.splat.bytes / 1e6).toFixed(0)} MB)…`);
    const { SparkRenderer, SplatMesh } = await import('@sparkjsdev/spark');
    // Splats sorted by depth along the view, not by distance: gsplat trains with that order, and on a slow orbit it pops 11 % less
    // (p99 of the change 24 against 29 levels). Spark's other defaults measured best: its anti-aliasing blur, the cut-off (2026-12-19).
    const opts = { renderer, sortRadial: false };
    scene.add(new SparkRenderer(opts));
    eyeSpark = new SparkRenderer(opts);                  // not in the scene: eyeSpark.render() draws the scene with its own order
    // The splats are in the scan's own frame, and frame puts them in the simulation's: Spark works out the colour for the
    // direction of view in the splat's frame, so the harmonics need no rotation (office.py).
    const splat = new SplatMesh({ url: splatUrl(meta.splat.file) });
    const f = meta.splat.frame;
    splat.position.fromArray(f.position);
    splat.quaternion.fromArray(f.quaternion);
    splat.scale.setScalar(f.scale);
    await splat.initialized;
    scene.add(splat);
    if (window.__sim) Object.assign(window.__sim, { splat, sparks: [scene.children.find((c) => c instanceof SparkRenderer), eyeSpark] });
  }
  const seeFromEye = () => (eyeSpark ? eyeSpark.render(scene, eye) : renderer.render(scene, eye));

  // ---- lidar ---------------------------------------------------------------------------------
  // One plane, perRev rays a turn; each turn starts a little further round (a Halton step), as the motor of a real one wanders.
  const NTAB = 1 << 16;
  const dirs = new Float32Array(3 * NTAB);
  {
    const halton = (k, b) => { let f = 1, r = 0; while (k > 0) { f /= b; r += f * (k % b); k = Math.floor(k / b); } return r; };
    for (let k = 0; k < NTAB; k++) {
      const az = 2 * Math.PI * (((k % CFG.perRev) + halton(Math.floor(k / CFG.perRev) + 1, 2)) / CFG.perRev);
      dirs[3 * k] = Math.cos(az); dirs[3 * k + 1] = Math.sin(az); dirs[3 * k + 2] = 0;
    }
  }
  // One scan for nav-rs: where its rays met something and where they met nothing, x and y in the world. A turn of the
  // lidar takes 0.1 s, and the robot moves meanwhile: rangesFrom (nav.js) puts them together as seen from where it is at the end.
  const acc = { hits: [], clear: [], t: 0 };
  const newScan = () => { acc.hits.length = acc.clear.length = 0; acc.t = 0; };
  let dirAt = 0, rayDebt = 0;
  const CHUNK = CFG.chunk;                      // mj_multiRay wants output buffers exactly as long as the ray count
  const gidBuf = new mj.IntBuffer(CHUNK), distBuf = new mj.DoubleBuffer(CHUNK), normBuf = new mj.DoubleBuffer(3 * CHUNK);
  const vec = new Array(3 * CHUNK);
  const groups = [1, 1, 1, 0, 0, 0];

  const ptsPos = new Float32Array(3 * CFG.maxPoints), ptsCol = new Float32Array(3 * CFG.maxPoints);
  const ptsGeo = new THREE.BufferGeometry();
  ptsGeo.setAttribute('position', new THREE.BufferAttribute(ptsPos, 3).setUsage(THREE.DynamicDrawUsage));
  ptsGeo.setAttribute('color', new THREE.BufferAttribute(ptsCol, 3).setUsage(THREE.DynamicDrawUsage));
  ptsGeo.setDrawRange(0, 0);
  const points = new THREE.Points(ptsGeo, new THREE.PointsMaterial({ size: 0.045, vertexColors: true, sizeAttenuation: true }));
  points.frustumCulled = false;
  points.layers.set(1);
  scene.add(points);
  const hitColour = token('mark'), selfColour = token('soon');
  let ptsHead = 0, ptsCount = 0;
  const win = { t: 0, hits: 0, self: 0 };
  let shown = { pts: '–', self: '–' };

  function castLidar(dtSim, dtWall) {
    rayDebt += dtSim * CFG.perRev * CFG.rate;
    const chunks = Math.min(20, Math.floor(rayDebt / CHUNK));
    rayDebt -= chunks * CHUNK;
    const sp = data.site_xpos, sm = data.site_xmat;
    const p = [sp[3 * lidarSite], sp[3 * lidarSite + 1], sp[3 * lidarSite + 2]];
    const k9 = 9 * lidarSite;
    const R = Array.from(sm.subarray(k9, k9 + 9));
    const showSelf = $('t-self').checked;
    for (let c = 0; c < chunks; c++) {
      for (let j = 0; j < CHUNK; j++) {
        const d = 3 * ((dirAt + j) % NTAB);
        const x = dirs[d], y = dirs[d + 1];
        vec[3 * j] = R[0] * x + R[1] * y; vec[3 * j + 1] = R[3] * x + R[4] * y; vec[3 * j + 2] = R[6] * x + R[7] * y;
      }
      dirAt = (dirAt + CHUNK) % NTAB;
      mj.mj_multiRay(model, data, p, vec, groups, true, lidarBody, gidBuf, distBuf, normBuf, CHUNK, CFG.range);
      const gid = gidBuf.GetView(), dist = distBuf.GetView();
      for (let j = 0; j < CHUNK; j++) {
        const g = gid[j];
        if (g < 0) { acc.clear.push(p[0] + vec[3 * j] * CFG.scanRange, p[1] + vec[3 * j + 1] * CFG.scanRange); continue; }
        win.hits++;
        const dd = dist[j];
        const x = p[0] + vec[3 * j] * dd, y = p[1] + vec[3 * j + 1] * dd, z = p[2] + vec[3 * j + 2] * dd;
        if (!isRobot[g] && z > CFG.bandZ[0] && z < CFG.bandZ[1]) acc.hits.push(x, y);
        if (isRobot[g]) { win.self++; if (!showSelf) continue; }
        if (!points.visible) continue;
        const o = 3 * ptsHead, c3 = isRobot[g] ? selfColour : hitColour;
        ptsPos[o] = x; ptsPos[o + 1] = y; ptsPos[o + 2] = z;
        ptsCol[o] = c3.r; ptsCol[o + 1] = c3.g; ptsCol[o + 2] = c3.b;
        ptsHead = (ptsHead + 1) % CFG.maxPoints;
        ptsCount = Math.min(CFG.maxPoints, ptsCount + 1);
      }
    }
    ptsGeo.setDrawRange(0, ptsCount);
    ptsGeo.attributes.position.needsUpdate = true;
    ptsGeo.attributes.color.needsUpdate = true;
    win.t += dtWall;
    if (win.t >= 1) {
      shown = { pts: `${(win.hits / win.t / 1000).toFixed(1)}k /s`, self: win.hits ? `${(100 * win.self / win.hits).toFixed(0)} %` : '–' };
      Object.assign(win, { t: 0, hits: 0, self: 0 });
    }
  }
  const clearPoints = () => { ptsHead = 0; ptsCount = 0; ptsGeo.setDrawRange(0, 0); };

  // ---- driving -------------------------------------------------------------------------------
  // Keys only while the simulation has the focus, so that the page still scrolls with the arrows
  const keys = new Set();
  const DRIVE = ['KeyW', 'KeyA', 'KeyS', 'KeyD', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'Space'];
  root.addEventListener('keydown', (e) => {
    if (e.target instanceof HTMLInputElement) return;
    if (e.ctrlKey || e.metaKey || e.altKey) return;   // a shortcut of the browser, not a key of the robot
    // Space on a button or a link that has the focus presses it, as on every page; anywhere else in the simulation it stops the robot
    if (e.code === 'Space' && e.target instanceof Element && e.target.closest('button, a')) return;
    if (DRIVE.includes(e.code)) { keys.add(e.code); e.preventDefault(); }
    if (e.code === 'KeyR') reset();
    if (e.code === 'KeyC') toggleView();
  });
  root.addEventListener('keyup', (e) => keys.delete(e.code));
  // After a click with a mouse or a finger the keys belong to the robot again, so Space stops it. A button reached with Tab keeps the
  // focus: a click that the keyboard makes has detail 0
  root.addEventListener('click', (e) => {
    if (e.detail > 0 && e.target instanceof Element && e.target.closest('button')) root.focus({ preventScroll: true });
  });
  root.addEventListener('focusout', () => keys.clear());
  // The joystick of a touch screen: up and down is the speed, left and right the turn, each from -1 to 1. While a finger is on it, it drives,
  // and in the middle it holds the robot still
  const stick = $('stick'), knob = $('knob'), hand = { id: null, x: 0, y: 0 };
  const DEAD = 0.15;   // near an axis the thumb means the axis: straight on, or a turn on the spot
  const bend = (a) => Math.sign(a) * Math.max(0, Math.abs(a) - DEAD) / (1 - DEAD);
  const pull = (e) => {
    const box = stick.getBoundingClientRect(), reach = (box.width - knob.offsetWidth) / 2;
    let x = (e.clientX - box.left - box.width / 2) / reach, y = (box.top + box.height / 2 - e.clientY) / reach;
    const far = Math.max(1, Math.hypot(x, y));
    x /= far; y /= far;
    hand.x = bend(x); hand.y = bend(y);
    knob.style.transform = `translate(${x * reach}px, ${-y * reach}px)`;
  };
  const letGo = () => { hand.id = null; hand.x = hand.y = 0; knob.style.transform = ''; };
  stick.addEventListener('pointerdown', (e) => {
    e.preventDefault();
    if (hand.id !== null || e.button) return;   // a second finger changes nothing
    hand.id = e.pointerId;
    stick.setPointerCapture(e.pointerId);
    pull(e);
  });
  stick.addEventListener('pointermove', (e) => { if (e.pointerId !== hand.id) return; if (e.buttons) pull(e); else letGo(); });
  // Whatever ends the touch lets go, so the robot never drives on without a hand: the finger leaves, wherever that is, the browser takes the
  // touch for itself, no finger is left on the screen, or the page goes to the back
  for (const ev of ['pointerup', 'pointercancel']) window.addEventListener(ev, (e) => { if (e.pointerId === hand.id) letGo(); }, true);
  stick.addEventListener('lostpointercapture', (e) => { if (e.pointerId === hand.id) letGo(); });
  for (const ev of ['touchend', 'touchcancel']) window.addEventListener(ev, (e) => { if (!e.touches.length) letGo(); }, { capture: true, passive: true });
  for (const ev of ['touchstart', 'contextmenu']) stick.addEventListener(ev, (e) => e.preventDefault());   // a long press opens no menu and selects nothing
  const leave = () => { keys.clear(); letGo(); };
  window.addEventListener('blur', leave);
  window.addEventListener('pagehide', leave);
  document.addEventListener('visibilitychange', () => { if (document.hidden) leave(); });
  if (window.__sim) window.__sim.hand = hand;
  let v = 0, w = 0;
  const ramp = (cur, target, up, down, dt) => {
    const lim = (Math.abs(target) < Math.abs(cur) || Math.sign(target) !== Math.sign(cur) ? down : up) * dt;
    return cur + Math.max(-lim, Math.min(lim, target - cur));
  };
  function drive(dt) {
    const fwd = keys.has('KeyW') || keys.has('ArrowUp'), back = keys.has('KeyS') || keys.has('ArrowDown');
    const left = keys.has('KeyA') || keys.has('ArrowLeft'), right = keys.has('KeyD') || keys.has('ArrowRight');
    let vt = (fwd ? CFG.vMax : 0) - (back ? CFG.vBack : 0) + hand.y * (hand.y > 0 ? CFG.vMax : CFG.vBack);
    let wt = (left ? CFG.wMax : 0) - (right ? CFG.wMax : 0) - hand.x * CFG.wMax;
    const manual = fwd || back || left || right || keys.has('Space') || hand.id !== null;
    if (manual && navOut.goal) stopNav('stopped: driving by hand');
    if (!manual && navOut.goal) { vt = navOut.v; wt = navOut.w; }
    if (keys.has('Space')) { vt = 0; wt = 0; }
    v = ramp(v, vt, CFG.acc, CFG.dec, dt);
    w = ramp(w, wt, CFG.wAcc, CFG.wAcc * 1.5, dt);
    data.ctrl[actL] = (v - w * track / 2) / wheelRadius;
    data.ctrl[actR] = (v + w * track / 2) / wheelRadius;
  }

  // ---- nav-rs --------------------------------------------------------------------------------
  const yawOf = () => { const q = data.qpos; return Math.atan2(2 * (q[3] * q[6] + q[4] * q[5]), 1 - 2 * (q[5] * q[5] + q[6] * q[6])); };
  const axlePose = () => {
    const x = data.xpos, yaw = yawOf();
    return [x[3 * base] + axleX * Math.cos(yaw), x[3 * base + 1] + axleX * Math.sin(yaw), yaw];
  };
  let navOut = { status: 'idle', v: 0, w: 0, goal: null, exploring: false };
  let navMsg = '', navT = 0, pathAge = 1;
  if (window.__sim) Object.defineProperty(window.__sim, 'navOut', { get: () => navOut });
  const G = meta.nav_grid;
  // nav-rs's controller turns and drives forward, never back: where there is no room for even a part of a turn, a hand backs the robot out
  const BLOCKED = 'blocked: back it out by hand (S, or the joystick down), then try again';
  if (window.__sim) Object.assign(window.__sim, { nav, axlePose, grid: G });
  const navInit = () => {
    if (!nav) return;
    nav.init(G, axlePose(), CFG.navV, CFG.navW);
    navOut = { status: 'idle', v: 0, w: 0, goal: null, exploring: false };
    navMsg = ''; newScan();
  };
  const stopNav = (msg) => { if (!nav) return; nav.cancel(); navOut = { ...navOut, goal: null, v: 0, w: 0, exploring: false }; navMsg = msg || ''; pathAge = 1; };
  function emitScan() {
    const sp = data.site_xpos, pose = [sp[3 * lidarSite], sp[3 * lidarSite + 1], yawOf()];
    nav.scan(rangesFrom(acc.hits, acc.clear, pose, CFG.scanBins, CFG.scanRange), pose, -Math.PI, 2 * Math.PI / CFG.scanBins, CFG.scanRange);
    newScan();
  }

  const pathGeo = new THREE.BufferGeometry();
  pathGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(3 * 4000), 3));
  pathGeo.setDrawRange(0, 0);
  const pathLine = new THREE.Line(pathGeo, new THREE.LineBasicMaterial({ color: token('brand') }));
  pathLine.frustumCulled = false; pathLine.layers.set(1); scene.add(pathLine);
  const goalMark = new THREE.Mesh(new THREE.RingGeometry(0.16, 0.24, 40), new THREE.MeshBasicMaterial({ color: token('brand'), side: THREE.DoubleSide }));
  goalMark.layers.set(1); goalMark.visible = false; scene.add(goalMark);
  const refusedMark = new THREE.Mesh(new THREE.RingGeometry(0.16, 0.24, 40), new THREE.MeshBasicMaterial({ color: token('ink-2'), side: THREE.DoubleSide }));
  refusedMark.layers.set(1); refusedMark.visible = false; scene.add(refusedMark);
  let refusedAt = 0;
  function drawPath() {
    const xy = nav ? nav.path() : new Float64Array(0), pos = pathGeo.attributes.position.array;
    const n = Math.min(xy.length / 2, 4000);
    for (let i = 0; i < n; i++) { pos[3 * i] = xy[2 * i]; pos[3 * i + 1] = xy[2 * i + 1]; pos[3 * i + 2] = 0.02; }
    pathGeo.setDrawRange(0, n); pathGeo.attributes.position.needsUpdate = true;
    goalMark.visible = !!navOut.goal;
    if (refusedMark.visible && (navOut.goal || performance.now() - refusedAt > 2500)) refusedMark.visible = false;
    if (navOut.goal) goalMark.position.set(navOut.goal[0], navOut.goal[1], 0.015);
  }

  // the map of nav-rs: unknown, free and occupied, with the path, the goal and the robot
  const mini = $('map');
  mini.width = G.w; mini.height = G.h;
  const mctx = mini.getContext('2d'), mimg = mctx.createImageData(G.w, G.h);
  // Free is the light colour and a wall the dark one, in both themes
  const shade = light ? { unknown: token('line'), free: token('surface'), occupied: token('ink') } : { unknown: token('surface-2'), free: token('ink-2'), occupied: token('bg') };
  const toPx = (x, y) => [(x - G.ox) / G.res, G.h - (y - G.oy) / G.res];
  function drawMap() {
    if (!nav) return;
    const m = nav.map(), d = mimg.data;
    for (let iy = 0; iy < G.h; iy++) {
      const row = (G.h - 1 - iy) * G.w;
      for (let ix = 0; ix < G.w; ix++) {
        const c = m[iy * G.w + ix], o = 4 * (row + ix), col = c === -128 ? shade.unknown : c > 0 ? shade.occupied : shade.free;
        d[o] = col.r * 255; d[o + 1] = col.g * 255; d[o + 2] = col.b * 255; d[o + 3] = 255;
      }
    }
    mctx.putImageData(mimg, 0, 0);
    const xy = nav.path();
    if (xy.length >= 4) {
      mctx.strokeStyle = `#${token('brand').getHexString()}`; mctx.lineWidth = 2; mctx.beginPath();
      for (let i = 0; i < xy.length; i += 2) { const [px, py] = toPx(xy[i], xy[i + 1]); i ? mctx.lineTo(px, py) : mctx.moveTo(px, py); }
      mctx.stroke();
    }
    if (navOut.goal) { const [gx, gy] = toPx(navOut.goal[0], navOut.goal[1]); mctx.fillStyle = `#${token('brand').getHexString()}`; mctx.beginPath(); mctx.arc(gx, gy, 5, 0, 7); mctx.fill(); }
    const [ax, ay, yaw] = axlePose(), [rx, ry] = toPx(ax, ay);
    mctx.save(); mctx.translate(rx, ry); mctx.rotate(-yaw);
    mctx.fillStyle = `#${token('mark').getHexString()}`;
    mctx.beginPath(); mctx.moveTo(9, 0); mctx.lineTo(-7, 6); mctx.lineTo(-7, -6); mctx.closePath(); mctx.fill();
    mctx.restore();
  }

  if (nav) {
    navInit();
    const explore = () => { const r = nav.explore(axlePose()); navMsg = r === 1 ? '' : r === 0 ? 'nothing left to explore' : BLOCKED; pathAge = 1; };
    $('explore').addEventListener('click', explore);
    $('stop').addEventListener('click', () => stopNav('stopped'));
    if (url.get('auto') === 'explore') setTimeout(explore, 1500);
    // A click on the floor (not a drag) sends the robot there, in whichever view it falls: the view from outside or the robot's
    // camera, large or in the inset. A goal that nav-rs refuses says why (nav.js, REFUSED) and leaves a mark where it was.
    let down = null;
    const floor = new THREE.Plane(new THREE.Vector3(0, 0, 1), 0), ray = new THREE.Raycaster();
    renderer.domElement.addEventListener('pointerdown', (e) => { down = e.button === 0 ? [e.clientX, e.clientY] : null; });
    renderer.domElement.addEventListener('pointerup', (e) => {
      if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 5) return;
      down = null;
      const box = renderer.domElement.getBoundingClientRect(), px = e.clientX - box.left, py = e.clientY - box.top;
      const v = views.findLast((v) => px >= v.left && px <= v.left + v.w && py >= v.top && py <= v.top + v.h);
      if (!v) return;
      const a = v.camera.aspect;
      v.camera.aspect = v.w / v.h; v.camera.updateProjectionMatrix();
      ray.setFromCamera(new THREE.Vector2(((px - v.left) / v.w) * 2 - 1, -((py - v.top) / v.h) * 2 + 1), v.camera);
      v.camera.aspect = a; v.camera.updateProjectionMatrix();
      const hit = ray.ray.intersectPlane(floor, new THREE.Vector3());
      if (!hit) { navMsg = 'click on the floor'; return; }
      const said = nav.goal(axlePose(), [hit.x, hit.y, NaN]);   // a click gives a place, not a heading: any will do
      navMsg = said === 1 ? '' : nav.REFUSED[-said] ?? 'no way there';
      refusedMark.visible = said !== 1;
      refusedMark.position.set(hit.x, hit.y, 0.015);
      refusedAt = performance.now();
      pathAge = 1;
    });
  } else {
    $('nav').hidden = true; mini.hidden = true;
  }

  // ---- views ---------------------------------------------------------------------------------
  let eyeMain = url.get('view') === 'camera';
  const toggleView = () => { eyeMain = !eyeMain; $('view-toggle').setAttribute('aria-pressed', String(eyeMain)); };
  $('view-toggle').setAttribute('aria-pressed', String(eyeMain));
  $('view-toggle').addEventListener('click', toggleView);
  $('reset').addEventListener('click', () => reset());
  $('t-lidar').addEventListener('change', () => { points.visible = $('t-lidar').checked; });
  $('t-self').addEventListener('change', clearPoints);

  const basePos = () => { const x = data.xpos; return new THREE.Vector3(x[3 * base], x[3 * base + 1], x[3 * base + 2]); };

  // The view's camera stays over open floor. From inside a wall or a desk the scan is a smear of the splats round the camera: that was
  // most of the noise "from some points of view" (2026-12-19). In the warehouse a rack or a wall hid the robot for more than half of an
  // Explore (2026-12-25). view_free (office.py) has the cells of the map where the camera may be, view_solid (browser.py) the blocks where
  // it may not, up to their height; each frame the camera is pulled in along its line to what it looks at, to before the first such
  // place, and lifted over the robot when that is close. OrbitControls keeps the place the user chose (wanted), which is put back before
  // its next update.
  const viewFree = (() => {
    if (meta.view_free) {
      const g = meta.nav_grid, bytes = Uint8Array.from(atob(meta.view_free), (ch) => ch.charCodeAt(0));
      return (x, y) => {
        const ix = Math.floor((x - g.ox) / g.res), iy = Math.floor((y - g.oy) / g.res), k = iy * g.w + ix;
        return ix >= 0 && iy >= 0 && ix < g.w && iy < g.h && ((bytes[k >> 3] >> (7 - (k & 7))) & 1) === 1;
      };
    }
    if (!meta.view_solid) return null;
    const within = ([x0, y0, x1, y1], x, y) => x > x0 && x < x1 && y > y0 && y < y1, { room, racks } = meta.view_solid;
    return (x, y, z) => (z > room[4] || within(room, x, y)) && !racks.some((r) => z < r[4] && within(r, x, y));
  })();
  const viewOver = Math.max(...(meta.view_solid?.racks.map((r) => r[4]) ?? [Infinity]));   // from higher than the racks the whole warehouse is the view
  let wanted = null, wantedLen = 0, shownLen = 0, inFrame = false;   // the lengths: from what the camera looks at to wanted, and to where it is shown
  const pullIn = (() => {
    if (!viewFree) return () => {};
    const NEAR = 0.9, STEP = 0.02, BACK = 0.08, CLOSE = 1.4, OVER = 1.2, d = new THREE.Vector3(), p = new THREE.Vector3();
    return () => {
      wanted = cam.position.clone();
      const t = controls.target, len = d.subVectors(wanted, t).length();
      wantedLen = shownLen = len;
      if (wanted.z > viewOver) return;
      let seen = false;
      for (let r = 0; r <= len; r += STEP) {
        p.copy(t).addScaledVector(d, r / len);
        if (viewFree(p.x, p.y, p.z)) seen = true;
        else if (seen) {
          const at = Math.max(NEAR, r - BACK);
          cam.position.copy(t).addScaledVector(d, at / len);
          if (at < CLOSE) cam.position.z = Math.max(cam.position.z, OVER);   // the robot is 0.49 m high
          shownLen = cam.position.distanceTo(t);
          return;
        }
      }
    };
  })();
  // OrbitControls also moves the camera inside its own wheel and pointer handlers, between two frames, from the place where it is
  // shown. The next frame put the old choice back, so a turn of the wheel did nothing. What the user did there now goes
  // into the choice: the new direction, and the same change of distance. Nearer starts from what the user sees, the pulled-in place
  if (viewFree) {
    const d = new THREE.Vector3();
    controls.addEventListener('change', () => {
      if (inFrame || !wanted || !shownLen) return;
      const now = d.subVectors(cam.position, controls.target).length(), by = now / shownLen;
      if (!(now > 0)) return;
      wantedLen = by < 1 - 1e-6 ? Math.min(wantedLen, shownLen) * by : by > 1 + 1e-6 ? wantedLen * by : wantedLen;   // a turn keeps the distance
      wanted.copy(controls.target).addScaledVector(d, wantedLen / now);
      shownLen = now;
    });
  }
  const homeCamera = () => {
    const p = basePos(), yaw = yawOf(), c = Math.cos(yaw), s = Math.sin(yaw);
    const ahead = view.clientWidth < view.clientHeight ? 0.1 : 0.6; // a view that is higher than wide has no room beside the robot
    controls.target.set(p.x + ahead * c, p.y + ahead * s, 0.3);
    cam.position.set(p.x - 1.9 * c + 1.3 * s, p.y - 1.9 * s - 1.3 * c, 1.25);
    wanted = null;
    controls.update();
  };
  if (window.__sim) {
    window.__sim.look = (from, at) => { controls.target.fromArray(at); cam.position.fromArray(from); wanted = null; controls.update(); };
    window.__sim.camAt = () => cam.position.toArray();
  }
  let lastBase;
  function reset() {
    startPose();
    v = 0; w = 0; clearPoints();
    navInit(); drawPath();
    homeCamera();
    lastBase = basePos();
  }
  homeCamera();
  lastBase = basePos();

  let W = 1, H = 1;
  // Where each camera was drawn in the last frame, in CSS pixels from the canvas's top left (a viewport counts from its bottom
  // left): a click finds the view it fell in, the inset first, as it is drawn over the main view.
  const views = [];
  const drawnAt = (camera, x, y, w, h) => views.push({ camera, left: x, top: H - y - h, w, h });
  const resize = () => {
    W = Math.max(1, view.clientWidth); H = Math.max(1, view.clientHeight);
    renderer.setSize(W, H, false);
    cam.aspect = W / H;
    cam.updateProjectionMatrix();
  };
  new ResizeObserver(resize).observe(view);
  resize();

  // ---- loop ----------------------------------------------------------------------------------
  const ts = model.opt.timestep;
  let simDebt = 0, last = performance.now(), rtSim = 0, rtWall = 0;
  $('loading').hidden = true;
  root.dataset.ready = 'true';

  function frame(now) {
    try { step(now); } catch (err) { console.error(err); $('loading').hidden = false; say(`The simulation stopped: ${err.message}`); return; }
    requestAnimationFrame(frame);
  }
  function step(now) {
    // a frame's time can be older than `last`, set after the load: a negative dt would run the ramps backwards
    const dt = Math.max(0, Math.min(0.1, (now - last) / 1000));
    last = now;
    drive(dt);
    simDebt += dt;
    const steps = Math.min(60, Math.floor(simDebt / ts));
    simDebt -= steps * ts;
    if (simDebt > 0.1) simDebt = 0;                     // it cannot keep up: drop time rather than fall behind for ever
    for (let s = 0; s < steps; s++) mj.mj_step(model, data);
    rtSim += steps * ts; rtWall += dt;

    castLidar(steps * ts, dt);
    if (nav) {
      acc.t += steps * ts;
      if (acc.t >= CFG.scanPeriod) emitScan();
      navT += steps * ts;
      while (navT >= CFG.navDt) {
        navT -= CFG.navDt;
        const had = navOut.goal;
        navOut = nav.tick(axlePose(), CFG.navDt);
        if (had && !navOut.goal) pathAge = 1;
      }
      pathAge += dt;
      if (pathAge > 0.25) { drawPath(); drawMap(); pathAge = 0; }
      $('s-nav').textContent = navMsg || (navOut.exploring ? 'exploring' : navOut.status === 'blocked' ? BLOCKED : navOut.status);
    }

    for (const [mesh, i] of moving) place(mesh, data.geom_xpos, data.geom_xmat, i);
    const p = basePos();
    if (meta.light) { sun.position.set(p.x + 0.5, p.y + 0.3, 4); sun.target.position.set(p.x, p.y, 0); }
    if (wanted) cam.position.copy(wanted);
    if ($('t-follow').checked) { const d = p.clone().sub(lastBase); cam.position.add(d); controls.target.add(d); }
    lastBase = p;
    inFrame = true; controls.update(); inFrame = false;
    pullIn();
    place(eye, data.cam_xpos, data.cam_xmat, camId);   // a MuJoCo camera looks down -z with +y up, as a three.js one

    renderer.setScissorTest(true);
    renderer.setViewport(0, 0, W, H); renderer.setScissor(0, 0, W, H);
    renderer.setClearColor(sky, 1);
    renderer.clear();
    views.length = 0;
    let inset = eye;
    if (eyeMain) {
      const ih = Math.min(H, W / camAspect), iw = ih * camAspect;
      renderer.setViewport((W - iw) / 2, (H - ih) / 2, iw, ih); renderer.setScissor((W - iw) / 2, (H - ih) / 2, iw, ih);
      seeFromEye();
      drawnAt(eye, (W - iw) / 2, (H - ih) / 2, iw, ih);
      inset = cam;
    } else {
      renderer.render(scene, cam);
      drawnAt(cam, 0, 0, W, H);
    }
    const iw = Math.round(Math.min(360, W * 0.34)), ih = Math.round(inset === eye ? iw / camAspect : iw * H / W);
    renderer.setViewport(W - iw - 12, 12, iw, ih); renderer.setScissor(W - iw - 12, 12, iw, ih);
    drawnAt(inset, W - iw - 12, 12, iw, ih);
    renderer.clear();
    if (inset === cam) { const a = cam.aspect; cam.aspect = iw / ih; cam.updateProjectionMatrix(); renderer.render(scene, cam); cam.aspect = a; cam.updateProjectionMatrix(); }
    else seeFromEye();
    renderer.setScissorTest(false);
    const label = $('inset-label');
    label.style.bottom = `${12 + ih + 4}px`;
    label.textContent = inset === eye ? `Camera, ${Math.round(index.sensors.camera.hfov_deg)}° (simulated)` : 'View from outside';

    const qd = data.qvel, yaw = yawOf();
    const speed = qd[0] * Math.cos(yaw) + qd[1] * Math.sin(yaw);
    $('s-speed').textContent = `${(Math.abs(speed) < 0.005 ? 0 : speed).toFixed(2)} m/s`;
    $('s-heading').textContent = `${Math.round(yaw * 180 / Math.PI)}°`;
    $('s-pts').textContent = points.visible ? shown.pts : 'off';
    $('s-self').textContent = points.visible ? shown.self : 'off';
    if (rtWall > 1) { $('s-rt').textContent = `${(rtSim / rtWall).toFixed(2)}× real time`; rtSim = 0; rtWall = 0; }
  }
  requestAnimationFrame(frame);
}

// A floor of square tiles in two colours of the page, 1 m each
function floorMaterial(a, b) {
  const c = document.createElement('canvas');
  c.width = c.height = 128;
  const g = c.getContext('2d');
  g.fillStyle = `#${a.getHexString()}`; g.fillRect(0, 0, 128, 128);
  g.fillStyle = `#${b.getHexString()}`; g.fillRect(0, 0, 64, 64); g.fillRect(64, 64, 64, 64);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(30, 30);
  t.anisotropy = 8;
  return new THREE.MeshStandardMaterial({ map: t, roughness: 0.95, metalness: 0 });
}
