// The 3D view of the robot: the model, the light, the camera and what a person does with them. explorer.ts loads this file only when the view is needed.
// Robot axes and millimetres throughout: x forward, y left, z up, the ground at z = 0.
import {
  Color, DirectionalLight, EdgesGeometry, Euler, Group, Mesh, MeshStandardMaterial, NeutralToneMapping, PCFShadowMap, PerspectiveCamera, PMREMGenerator, Raycaster, Scene,
  Vector2, Vector3, WebGLRenderer, type BufferGeometry,
} from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { LineMaterial } from 'three/addons/lines/LineMaterial.js';
import { LineSegments2 } from 'three/addons/lines/LineSegments2.js';
import { LineSegmentsGeometry } from 'three/addons/lines/LineSegmentsGeometry.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { dimensionLines, type Dimension, type DimensionLine } from './dimension-lines.ts';
import { Eased } from './eased.ts';
import { basis, corners, fit, nearestTurn, type Point } from './framing.ts';
import { listen } from './gestures.ts';
import { GroundShadow, SHADOW_LAYER } from './ground-shadow.ts';
import { places } from './label-places.ts';

/** The parts of parts.json that count here. */
export interface Part {
  id: string;
  system: string;
  solid: boolean;
  explode_mm: number[];
}
export interface Options {
  /** A canvas with a WebGL 2 context of the renderer's attributes, or none to make one. */
  canvas?: HTMLCanvasElement;
  /** Gets the canvas. */
  host: HTMLElement;
  /** The place inside the host that the robot fills; the page moves it when something covers the view. */
  frame: HTMLElement;
  /** Name and explanation of the canvas for a screen reader. */
  label: string;
  describedBy: string;
  model: string;
  parts: Part[];
  dimensions: Dimension[];
  /** One label per dimension, in the same order, and one for the part under the pointer. */
  dimensionLabels: HTMLElement[];
  partLabel: HTMLElement;
  nameOf(part: string): string;
  onPick(part: string | null): void;
  /** The browser took the graphics away. The view is gone then. */
  onLost(): void;
}
/** What the view shows. */
export interface Shown {
  parts: string[];
  selected: string | null;
  /** Systems to show; none means all. */
  systems: string[];
  /** 0 is the robot as it is built, 1 is fully taken apart. */
  explode: number;
  /** Ids of the dimensions to draw. */
  dimensions: string[];
}
export type Look = 'corner' | 'front' | 'side' | 'top';
export interface View {
  show(shown: Shown): void;
  look(from: Look): void;
  zoom(factor: number): void;
  readonly visibleParts: string[];
  readonly moving: boolean;
  /** Pictures drawn so far. */
  readonly frames: number;
  /** A point on the page where a click hits this part, or null if other parts hide it. */
  pointOf(part: string): { x: number; y: number } | null;
  /** The space on the page that the robot takes, with its dimension lines if they are shown. */
  readonly extent: { left: number; top: number; right: number; bottom: number };
  dispose(): void;
}

// Azimuth and elevation in degrees. The first one is the view of poster.svg (tools/oniri_gen/poster.py), so the drawing turns into the model
const LOOKS: Record<Look, [number, number]> = { corner: [38, 24], front: [0, 6], side: [90, 6], top: [180, 89.9] };
const LOWEST = 3, HIGHEST = 89.9; // degrees above the ground
const FIELD = 24; // degrees of view from top to bottom: a long lens, so that lengths stay easy to compare
const ZOOM = [0.7, 8];
const DROP = 240; // mm above its place where a module appears
const GHOST = { face: 0, line: 0.09 }, DIMMED = { face: 0.07, line: 0.2 }, PLAIN = { face: 1, line: 0.6 };

interface Body {
  part: Part;
  home: Vector3;
  mesh: Mesh<BufferGeometry, MeshStandardMaterial>;
  line: LineSegments2;
  colour: Color;
  /** Opacity in the model file: the printed camera bracket and lidar plate, designed by a third party, are see-through. */
  solidity: number;
  corners: Point[];
  present: Eased;
  face: Eased;
  edge: Eased;
  accent: Eased;
  hover: Eased;
}

const token = (name: string) => new Color(getComputedStyle(document.documentElement).getPropertyValue(`--oni-${name}`).trim());

export async function createView(options: Options): Promise<View> {
  const { host, frame } = options;
  const gltf = await new GLTFLoader().loadAsync(options.model);
  const canvas = options.canvas ?? document.createElement('canvas');
  const renderer = new WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: 'low-power' });
  renderer.debug.checkShaderErrors = !import.meta.env.PROD; // the check waits for each shader to finish; the site ships only shaders that compile
  const scene = new Scene(), robot = new Group(), camera = new PerspectiveCamera(FIELD);
  // The light of the scene is brighter than white, and would wash the accent out
  const colours = { line: token('model-line'), accent: token('model-accent').multiplyScalar(0.8), strong: token('model-accent'), dark: token('model-shadow'), lamp: token('model-lamp') };

  // Light: a bright room for the soft part, and one lamp at the front left for the shadows inside the frame
  renderer.toneMapping = NeutralToneMapping;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = PCFShadowMap;
  renderer.shadowMap.autoUpdate = false;
  const room = new RoomEnvironment(), filter = new PMREMGenerator(renderer);
  const surroundings = filter.fromScene(room, 0.04);
  room.dispose();
  filter.dispose();
  scene.environment = surroundings.texture;
  scene.environmentIntensity = 0.85;
  scene.environmentRotation = new Euler(Math.PI / 2, 0, 0); // the room is y up
  const lamp = new DirectionalLight(colours.lamp, 2.3);
  lamp.position.set(700, 1300, 2000);
  lamp.castShadow = true;
  lamp.shadow.mapSize.set(1024, 1024);
  lamp.shadow.radius = 3;
  lamp.shadow.normalBias = 2;
  Object.assign(lamp.shadow.camera, { left: -900, right: 900, top: 900, bottom: -900, near: 500, far: 4500 });
  const ground = new GroundShadow(colours.dark, token('model-lamp').lerp(token('model-accent'), 0.2)); // the cool light of the rest of the page
  scene.add(robot, lamp, ground.plane);

  const bodies = options.parts.filter((p) => p.solid).map((part) => addBody(part));
  const byId = new Map(bodies.map((b) => [b.part.id, b]));
  const meshes = bodies.map((b) => b.mesh);

  function addBody(part: Part): Body {
    const node = gltf.scene.getObjectByName(part.id);
    if (!(node instanceof Mesh)) throw new Error(`the model has no part ${part.id}`);
    const geometry = (node.geometry as BufferGeometry).scale(1000, 1000, 1000); // metres in the file
    geometry.computeBoundingBox();
    const solidity = (node.material as MeshStandardMaterial).opacity;
    const colour = token(`system-${part.system}`);
    // Always "transparent", so that a part can fade without a new shader. Pushed back a little, so that its edges win from its faces
    const material = new MeshStandardMaterial({ color: colour, roughness: 0.62, metalness: 0.05, transparent: true, polygonOffset: true, polygonOffsetFactor: 1.5, polygonOffsetUnits: 2 });
    const mesh = new Mesh(geometry, material), home = node.position.clone().multiplyScalar(1000);
    mesh.quaternion.copy(node.quaternion);
    mesh.receiveShadow = true;
    mesh.userData.id = part.id;
    const line = new LineSegments2(new LineSegmentsGeometry().fromEdgesGeometry(new EdgesGeometry(geometry, 25)), new LineMaterial({ color: colours.line, transparent: true, depthWrite: false }));
    mesh.add(line);
    robot.add(mesh);
    const box = geometry.boundingBox!, size = box.getSize(new Vector3()), middle = box.getCenter(new Vector3()).applyQuaternion(mesh.quaternion).add(home);
    return {
      part, home, mesh, line, colour, solidity, corners: corners(middle.toArray(), size.toArray()),
      present: new Eased(0, 0.16), face: new Eased(0), edge: new Eased(0), accent: new Eased(0), hover: new Eased(0),
    };
  }

  // Dimensions: the same lines twice, faint where the robot hides them
  // `lines` has every dimension, and the robot keeps clear of them all, so it stays where it is when others are drawn
  let lines: DimensionLine[] = [], rulerPoints: Point[] = [], drawn = '';
  const ruler = new Group();
  robot.add(ruler);
  const rulerStrength = new Eased(0), shade = new Eased(1);
  // Where the labels are now. They keep their place on the line while the robot turns; a standard view starts again, so it always looks the same
  let labelled: ReturnType<typeof places> = [], rearrange = true;

  let shown: Shown = { parts: [], selected: null, systems: [], explode: 0, dimensions: [] };
  let hovered: string | null = null, pointer: { x: number; y: number } | null = null;
  const explode = new Eased(0, 0.12), azimuth = new Eased(LOOKS.corner[0], 0.11), elevation = new Eased(LOOKS.corner[1], 0.11);
  const zoom = new Eased(1), panX = new Eased(0), panY = new Eased(0);
  const place = { x: new Eased(0, 0.12), y: new Eased(0, 0.12), width: new Eased(1, 0.12), height: new Eased(1, 0.12) };
  const eased = () => [explode, azimuth, elevation, zoom, panX, panY, rulerStrength, shade, ...Object.values(place), ...bodies.flatMap((b) => [b.present, b.face, b.edge, b.accent, b.hover])];

  const calm = matchMedia('(prefers-reduced-motion: reduce)');
  let request = 0, last = 0, frames = 0, gliding = false, inSight = true, gone = false, width = 0, height = 0;

  function wake(): void {
    if (!request && inSight && !gone) request = requestAnimationFrame(tick);
  }

  function tick(now: number): void {
    request = 0;
    const dt = last ? Math.min((now - last) / 1000, 0.1) : 1 / 60;
    let moving = false;
    for (const number of eased()) {
      if (calm.matches) number.set(number.goal);
      else if (number.step(dt)) moving = true;
    }
    gliding = moving;
    draw();
    last = moving ? now : 0;
    if (moving) wake();
  }

  /** What each part should look like now. */
  function aim(): void {
    const hidden = (b: Body) => shown.systems.length > 0 && !shown.systems.includes(b.part.system);
    const picked = byId.has(shown.selected ?? '') ? shown.selected : null;
    for (const b of bodies) {
      const here = shown.parts.includes(b.part.id), selected = b.part.id === picked;
      const style = hidden(b) ? GHOST : picked && !selected ? DIMMED : PLAIN;
      b.present.goal = here ? 1 : 0;
      b.face.goal = selected ? Math.max(0.5, b.solidity) : style.face * b.solidity;
      b.edge.goal = selected ? 1 : style.line;
      b.accent.goal = selected ? 1 : 0;
      b.hover.goal = b.part.id === hovered && !selected ? 1 : 0;
      b.mesh.userData.pickable = here && style !== GHOST;
    }
    explode.goal = shown.explode;
    if (shown.dimensions.length && !rulerStrength.goal) rearrange = true;
    rulerStrength.goal = shown.dimensions.length ? 1 : 0;
    rule();
    shade.goal = picked ? 0.4 : 1;
    wake();
  }

  /** Draws the lines of the chosen dimensions. When there are none, the last ones stay and fade. */
  function rule(): void {
    if (!lines.length || !shown.dimensions.length || drawn === shown.dimensions.join()) return;
    drawn = shown.dimensions.join();
    rearrange = true;
    const points = new LineSegmentsGeometry().setPositions(lines.filter((l) => shown.dimensions.includes(l.id)).flatMap((l) => l.segments).flat());
    for (const line of ruler.children as LineSegments2[]) {
      line.geometry.dispose();
      line.geometry = points;
    }
  }

  /** Parts as they stand at this moment, and how far the robot is lifted so that nothing is below the ground. */
  function pose(): { points: Point[]; box: [Point, Point]; lift: number } {
    const points: Point[] = [];
    for (const b of bodies) {
      const on = b.present.value;
      if (on < 1e-3) continue;
      const [x, y, z] = b.part.explode_mm, by = explode.value * on;
      for (const c of b.corners) points.push([c[0] + x * by, c[1] + y * by, c[2] + z * by]);
    }
    const reach = (pick: typeof Math.min) => [0, 1, 2].map((i) => pick(...points.map((p) => p[i]))) as unknown as Point;
    const box: [Point, Point] = [reach(Math.min), reach(Math.max)];
    return { points, box, lift: Math.max(0, -box[0][2]) };
  }

  let shadowOf = '';
  function draw(): void {
    if (!width || !height || !bodies.some((b) => b.present.value)) return;
    const { points, box, lift } = pose();
    robot.position.z = lift;
    for (const b of bodies) {
      const on = b.present.value, [x, y, z] = b.part.explode_mm, by = explode.value * on;
      b.mesh.position.set(b.home.x + x * by, b.home.y + y * by, b.home.z + z * by + (1 - on) * DROP);
      const face = b.face.value * on, edge = b.edge.value * on, { accent, hover } = b;
      b.mesh.visible = face > 0.005 || edge > 0.005;
      b.mesh.material.visible = face > 0.005;
      b.mesh.material.opacity = face;
      b.mesh.material.depthWrite = face > 0.9;
      b.mesh.material.color.copy(b.colour).lerp(colours.line, 0.28 * hover.value).lerp(colours.accent, accent.value);
      b.mesh.castShadow = face > 0.5;
      if (b.face.goal > 0 && b.present.goal) b.mesh.layers.enable(SHADOW_LAYER);
      else b.mesh.layers.disable(SHADOW_LAYER);
      b.line.visible = edge > 0.005;
      b.line.material.opacity = Math.min(1, edge + 0.4 * hover.value);
      b.line.material.linewidth = 1.1 + 1.1 * Math.max(accent.value, hover.value);
    }

    // Camera: far enough for the robot to fill its frame from here, whatever is shown
    const centre: Point = [(box[0][0] + box[1][0]) / 2, (box[0][1] + box[1][1]) / 2, (box[0][2] + box[1][2]) / 2];
    const from = basis(azimuth.value, elevation.value), focal = height / 2 / Math.tan((FIELD * Math.PI) / 360);
    const within = (all: Point[]) => fit(all, centre, from, focal, place.width.value, place.height.value);
    const bare = within(points), ruled = rulerStrength.value ? within([...points, ...rulerPoints]) : bare; // the dimension lines stand around the robot
    const [distance, aside, above] = (['distance', 'x', 'y'] as const).map((key) => bare[key] + (ruled[key] - bare[key]) * rulerStrength.value);
    camera.aspect = width / height;
    camera.near = Math.max(10, distance - 1500);
    camera.far = distance + 2500;
    camera.zoom = zoom.value;
    camera.up.set(...from.up);
    camera.position.set(...centre).addScaledVector(new Vector3(...from.towards), distance);
    camera.position.z += lift;
    camera.lookAt(centre[0], centre[1], centre[2] + lift);
    const [x, y] = [place.x.value + panX.value - aside * zoom.value, place.y.value + panY.value + above * zoom.value];
    camera.setViewOffset(width, height, width / 2 - x, height / 2 - y, width, height);
    scene.updateMatrixWorld();
    camera.updateMatrixWorld();

    if (pointer) hover(partAt(pointer.x, pointer.y));
    ground.strength = shade.value;
    ruler.visible = rulerStrength.value > 0.01;
    for (const line of ruler.children as LineSegments2[]) line.material.opacity = rulerStrength.value * (line.material.depthTest ? 1 : 0.3);

    // Shadows are only made again when a part has moved, come or gone
    const now = bodies.map((b) => [b.mesh.position.z, b.mesh.castShadow, b.mesh.layers.mask]).join() + explode.value;
    if (now !== shadowOf) {
      shadowOf = now;
      ground.update(renderer, scene);
      renderer.shadowMap.needsUpdate = true;
    }
    renderer.render(scene, camera);
    frames++;
    write(lift);
  }

  const toPage = (p: Point, lift = 0) => {
    const at = new Vector3(p[0], p[1], p[2] + lift).project(camera);
    return { x: ((at.x + 1) / 2) * width, y: ((1 - at.y) / 2) * height };
  };

  /** Puts the labels where their parts and lines are now. */
  function write(lift: number): void {
    const name = hovered === shown.selected ? null : hovered, { partLabel } = options; // the page names the chosen part
    partLabel.hidden = !name;
    if (name) {
      partLabel.textContent = options.nameOf(name);
      const { mesh } = byId.get(name)!, centre = mesh.geometry.boundingBox!.getCenter(new Vector3()).add(mesh.position);
      const { x, y } = toPage(centre.toArray(), lift);
      const half = partLabel.offsetWidth / 2 + 8;
      partLabel.style.transform = `translate(${Math.max(half, Math.min(width - half, x)).toFixed(1)}px, ${Math.max(20, Math.min(height - 20, y)).toFixed(1)}px) translate(-50%, -50%)`;
    }
    const chosen = lines.flatMap((line, i) => shown.dimensions.includes(line.id) ? [{ line, label: options.dimensionLabels[i] }] : []);
    for (const label of options.dimensionLabels) label.hidden = !chosen.some((c) => c.label === label);
    if (!chosen.length) return;
    // The labels stay in the frame, because the title, the buttons and the edge of the view are around it. A little more below it is free everywhere
    const [left, top] = [place.x.value - place.width.value / 2, place.y.value - place.height.value / 2];
    const onPage = chosen.map(({ line: { ends: [a, b] }, label: { offsetWidth, offsetHeight } }) => {
      return { ends: [toPage(a, lift), toPage(b, lift)] as [{ x: number; y: number }, { x: number; y: number }], w: offsetWidth / 2, h: offsetHeight / 2 };
    });
    labelled = places(onPage, { left, top, right: left + place.width.value, bottom: top + place.height.value + 12 }, rearrange && !gliding || labelled.length !== chosen.length ? [] : labelled);
    if (!gliding) rearrange = false;
    for (const [i, { label }] of chosen.entries()) {
      const spot = labelled[i];
      label.style.opacity = spot ? '1' : '0';
      if (spot) label.style.transform = `translate(${spot.x.toFixed(1)}px, ${spot.y.toFixed(1)}px) translate(-50%, -50%)`;
    }
  }

  const ray = new Raycaster();
  function partAt(x: number, y: number): string | null {
    ray.setFromCamera(new Vector2((x / width) * 2 - 1, 1 - (y / height) * 2), camera);
    return (ray.intersectObjects(meshes.filter((m) => m.userData.pickable), false)[0]?.object.userData.id as string) ?? null;
  }
  function hover(id: string | null): void {
    if (id === hovered) return;
    hovered = id;
    canvas.style.cursor = id ? 'pointer' : '';
    aim();
  }

  function limitPan(): void {
    const room = Math.max(0, zoom.goal - 1);
    panX.goal = Math.max(-1, Math.min(1, panX.goal / (room * place.width.goal || 1))) * room * place.width.goal;
    panY.goal = Math.max(-1, Math.min(1, panY.goal / (room * place.height.goal || 1))) * room * place.height.goal;
    wake();
  }
  function zoomAt(factor: number, x: number, y: number): void {
    const before = zoom.goal;
    zoom.goal = Math.max(ZOOM[0], Math.min(ZOOM[1], before * factor));
    const by = zoom.goal / before, [fromX, fromY] = [x - place.x.goal, y - place.y.goal];
    panX.goal = fromX - (fromX - panX.goal) * by;
    panY.goal = fromY - (fromY - panY.goal) * by;
    limitPan();
  }
  function look(name: Look): void {
    const [a, e] = LOOKS[name];
    azimuth.goal = nearestTurn(azimuth.value, a);
    elevation.goal = e;
    zoom.goal = 1;
    panX.goal = panY.goal = 0;
    rearrange = true;
    wake();
  }
  const stopListening = listen(canvas, {
    turn(dx, dy) {
      const degrees = 200 / Math.max(320, Math.min(width, height)) / Math.max(1, zoom.goal);
      azimuth.goal -= dx * degrees;
      elevation.goal = Math.max(LOWEST, Math.min(HIGHEST, elevation.goal + dy * degrees));
      wake();
    },
    pan(dx, dy) {
      panX.goal += dx;
      panY.goal += dy;
      limitPan();
    },
    zoom: zoomAt,
    pick: (x, y) => options.onPick(partAt(x, y)),
    hover(at) {
      pointer = at;
      if (at) wake();
      else hover(null);
    },
    reset: () => look('corner'),
    escape: () => options.onPick(null),
  });

  /** Reads where the page wants the robot. Gliding there looks right when a panel opens, and wrong when the window changes size. */
  function measure(): void {
    const outer = host.getBoundingClientRect(), inner = frame.getBoundingClientRect();
    const resized = outer.width !== width || outer.height !== height;
    const goals = { x: inner.left - outer.left + inner.width / 2, y: inner.top - outer.top + inner.height / 2, width: inner.width, height: inner.height };
    for (const key of ['x', 'y', 'width', 'height'] as const) {
      if (resized) place[key].set(goals[key]);
      else place[key].goal = goals[key];
    }
    if (resized) {
      rearrange = true;
      [width, height] = [outer.width, outer.height];
      renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
      renderer.setSize(width, height, false);
      draw(); // now, because a new size empties the canvas
    }
    wake();
  }
  const sizes = new ResizeObserver(measure);
  const sight = new IntersectionObserver(([entry]) => {
    inSight = entry.isIntersecting;
    last = 0;
    wake();
  });

  function dispose(): void {
    if (gone) return;
    gone = true;
    cancelAnimationFrame(request);
    stopListening();
    sizes.disconnect();
    sight.disconnect();
    for (const b of bodies) for (const thing of [b.mesh.geometry, b.mesh.material, b.line.geometry, b.line.material]) thing.dispose();
    for (const line of ruler.children as LineSegments2[]) { line.geometry.dispose(); line.material.dispose(); }
    ground.dispose();
    lamp.dispose();
    surroundings.dispose();
    renderer.dispose();
    renderer.forceContextLoss();
    canvas.remove();
    for (const label of [options.partLabel, ...options.dimensionLabels]) label.hidden = true;
  }
  canvas.addEventListener('webglcontextlost', () => {
    if (gone) return;
    dispose();
    options.onLost();
  });

  canvas.tabIndex = 0;
  canvas.setAttribute('role', 'application');
  canvas.setAttribute('aria-label', options.label);
  canvas.setAttribute('aria-describedby', options.describedBy);
  host.append(canvas);
  // The shaders are made beside the page (KHR_parallel_shader_compile) and not in the first frame, where they would hold the page still
  await renderer.compileAsync(scene, camera);

  let started = false;
  return {
    show(next) {
      shown = next;
      aim();
      if (started) return;
      // The first picture is the finished one: nothing flies in while the drawing fades into the model
      started = true;
      for (const number of eased()) number.set(number.goal);
      explode.set(0); // the lines stand around the robot in one piece
      lines = dimensionLines(options.dimensions, pose().box);
      explode.set(next.explode);
      rulerPoints = lines.flatMap((l) => l.segments);
      const points = new LineSegmentsGeometry().setPositions(rulerPoints.flat());
      for (const depthTest of [false, true]) {
        const line = new LineSegments2(points, new LineMaterial({ color: colours.strong, linewidth: 1.6, transparent: true, depthTest, depthWrite: false }));
        line.renderOrder = 2;
        ruler.add(line);
      }
      rule();
      sizes.observe(host);
      sizes.observe(frame);
      sight.observe(host);
      measure();
    },
    look,
    zoom: (factor) => zoomAt(factor, place.x.goal, place.y.goal),
    get visibleParts() { return bodies.filter((b) => b.mesh.userData.pickable).map((b) => b.part.id); },
    get moving() { return request !== 0; },
    get frames() { return frames; },
    pointOf(id) {
      const body = byId.get(id);
      if (!body?.mesh.userData.pickable) return null;
      const size = body.mesh.geometry.boundingBox!, origin = canvas.getBoundingClientRect();
      // From the middle outwards, over the space the part takes on the page
      const steps = [0.5, 0.35, 0.65, 0.2, 0.8, 0.08, 0.92];
      for (const i of steps) for (const j of steps) for (const k of steps) {
        const p = new Vector3(i, j, k).multiply(size.getSize(new Vector3())).add(size.min).add(body.mesh.position);
        const { x, y } = toPage(p.toArray(), robot.position.z);
        if (partAt(x, y) === id) return { x: x + origin.left, y: y + origin.top };
      }
      return null;
    },
    get extent() {
      const origin = canvas.getBoundingClientRect(), { points, lift } = pose();
      const seen = [...points, ...(shown.dimensions.length ? rulerPoints : [])].map((p) => toPage(p, lift)), [x, y] = [seen.map((p) => p.x), seen.map((p) => p.y)];
      return { left: origin.left + Math.min(...x), top: origin.top + Math.min(...y), right: origin.left + Math.max(...x), bottom: origin.top + Math.max(...y) };
    },
    dispose,
  };
}
