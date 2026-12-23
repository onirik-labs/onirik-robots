// The ground: a pool of light, because a shadow cannot be seen on a dark page, and the soft shadow in it. The robot is drawn once from below, darker where it is closer to the ground, then blurred twice: wide for the body,
// narrow for where the wheels touch. A shadow map cannot get this soft, and this one is only made again when a part moves.
import {
  Camera, CustomBlending, DoubleSide, HalfFloatType, Mesh, MaxEquation, OneFactor, OrthographicCamera, PlaneGeometry, ShaderMaterial, Vector2, WebGLRenderTarget,
  ZeroFactor, type Color, type IUniform, type Scene, type WebGLRenderer,
} from 'three';

const SIZE = 2400; // mm of ground that can get a shadow
const PIXELS = 256; // enough: it is blurred over more than this can show
const HEIGHT = 700; // mm above the ground where a part stops giving a shadow
/** Parts on this layer give a shadow. */
export const SHADOW_LAYER = 1;

const flat = 'varying vec2 at; void main() { at = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }';
const placed = 'varying vec2 at; void main() { at = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }';

function shader(vertexShader: string, fragmentShader: string, uniforms: Record<string, IUniform> = {}): ShaderMaterial {
  return new ShaderMaterial({ vertexShader, fragmentShader, uniforms, transparent: true, depthTest: false, depthWrite: false });
}

export class GroundShadow {
  /** The picture on the ground, to add to the scene. */
  readonly plane: Mesh<PlaneGeometry, ShaderMaterial>;
  private readonly below = new OrthographicCamera(-SIZE / 2, SIZE / 2, SIZE / 2, -SIZE / 2, 1, HEIGHT + 1);
  private readonly targets = [0, 1].map(() => new WebGLRenderTarget(PIXELS, PIXELS, { type: HalfFloatType, depthBuffer: false }));
  private readonly height = shader(
    'varying float up; void main() { vec4 p = modelMatrix * vec4(position, 1.0); up = p.z; gl_Position = projectionMatrix * viewMatrix * p; }',
    `varying float up; void main() { float near = clamp(1.0 - up / ${HEIGHT}.0, 0.0, 1.0); gl_FragColor = vec4(near * near, pow(near, 12.0), 0.0, 1.0); }`,
  );
  // Red is the wide shadow and green the narrow one
  private readonly blur = shader(flat, `
    uniform sampler2D picture; uniform vec2 along; varying vec2 at;
    void main() {
      vec2 sum = vec2(0.0); float all = 0.0;
      for (int i = -8; i <= 8; i++) {
        float x = float(i) / 4.0, share = exp(-0.5 * x * x);
        sum += share * vec2(texture2D(picture, at + along * x).r, texture2D(picture, at + along * x * 0.22).g);
        all += share;
      }
      gl_FragColor = vec4(sum / all, 0.0, 1.0);
    }`, { picture: { value: null }, along: { value: new Vector2() } });
  private readonly screen = new Mesh(new PlaneGeometry(2, 2), this.blur);
  private readonly still = new Camera();

  constructor(dark: Color, light: Color) {
    this.below.position.set(0, 0, -1);
    this.below.up.set(0, 1, 0);
    this.below.lookAt(0, 0, 0);
    this.below.layers.set(SHADOW_LAYER);
    this.height.side = DoubleSide;
    // Where parts overlap, the lowest one counts
    this.height.blending = CustomBlending;
    this.height.blendEquation = MaxEquation;
    this.height.blendSrc = this.height.blendDst = OneFactor;
    this.blur.blending = CustomBlending;
    this.blur.blendDst = ZeroFactor; // replace what was there
    this.screen.frustumCulled = false;
    this.plane = new Mesh(new PlaneGeometry(SIZE, SIZE), shader(placed, `
      uniform sampler2D picture; uniform vec3 dark; uniform vec3 light; uniform float strength; varying vec2 at;
      void main() {
        vec2 near = texture2D(picture, vec2(1.0 - at.x, at.y)).rg;
        float shade = strength * (1.0 - (1.0 - 0.6 * near.r) * (1.0 - 0.75 * near.g));
        float away = length(at - 0.5) * 2.0, pool = 0.2 * pow(max(0.0, 1.0 - away * away), 2.0) * (1.0 - shade);
        gl_FragColor = vec4(mix(dark, light, pool / max(pool + shade, 1e-4)), min(1.0, pool + shade));
        #include <colorspace_fragment>
      }`, { picture: { value: this.targets[0].texture }, dark: { value: dark }, light: { value: light }, strength: { value: 1 } }));
    this.plane.renderOrder = -1;
  }

  set strength(value: number) { this.plane.material.uniforms.strength.value = value; }

  update(renderer: WebGLRenderer, scene: Scene): void {
    const [first, second] = this.targets;
    scene.overrideMaterial = this.height;
    renderer.setRenderTarget(first);
    renderer.render(scene, this.below);
    scene.overrideMaterial = null;
    for (const [from, to, x, y] of [[first, second, 1, 0], [second, first, 0, 1]] as const) {
      this.blur.uniforms.picture.value = from.texture;
      this.blur.uniforms.along.value.set(x, y).multiplyScalar(60 / SIZE);
      renderer.setRenderTarget(to);
      renderer.render(this.screen, this.still);
    }
    renderer.setRenderTarget(null);
  }

  dispose(): void {
    for (const target of this.targets) target.dispose();
    for (const thing of [this.height, this.blur, this.screen.geometry, this.plane.geometry, this.plane.material]) thing.dispose();
  }
}
