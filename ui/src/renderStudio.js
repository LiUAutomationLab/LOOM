// Photo-realistic render mode of the 3D view (View > Render, SC216). Nothing here changes the model: while the mode is on, the view's solids
// wear physical materials worked out from their material (metal, polymer, wood...) and colour, the scene is lit by a room environment
// (RoomEnvironment through PMREM) and a soft key light that casts real shadows onto a shadow-catching ground, and the picture is tone mapped.
// The key light is the one chosen under Review > View > Light (lighting.js, `settings.light`): its direction, height, colour and strength,
// and the fill scales the room light, so the picture matches the look in the view (audit LGT-001, 2026-12-19).
// Render & Save draws the same scene at the chosen size off screen, many times with the camera moved by a fraction of a pixel and the key light
// moved over a small disc each time, and averages them (progressive accumulation): smooth edges and soft shadows. The average is tone mapped
// and saved as a PNG. Turning the mode off puts every material, light and setting back.
//
// Events (window):
//   mt-render-studio  detail: { on: boolean, settings }               the mode on or off, with its settings (see DEFAULT_RENDER)
//   mt-render-save    detail: { settings, progress(done, total), done(url | null, error) , cancelled() }   render and hand back a PNG data URL
//                     (settings.camera, from a saved shot, renders from that camera instead of the view's)
//   mt-render-query   detail: { what: 'view' | 'turn' (azimuth, elevation) | 'place' (camera), reply({ camera, selected }) }   read or move the view
import * as THREE from 'three';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { shapeEdgesGeometry } from './shapeEdges.js';
import { setStudio } from './faceFinish.js';
import { resolveLighting, viewDirection, DEFAULTS as LIGHT_DEFAULTS } from './lighting.js';
import { fetchRetrying } from './networkRetry.js';   // the materials list waits for a server still starting (HP-06)

export const RENDER_SIZES = [['view', 'View size'], ['1280x720', '1280 × 720'], ['1920x1080', '1920 × 1080 (Full HD)'], ['2560x1440', '2560 × 1440'],
  ['3840x2160', '3840 × 2160 (4K)'], ['2048x2048', '2048 × 2048 (square)'], ['custom', 'Custom']];
export const RENDER_BACKGROUNDS = [['studio', 'Studio (soft room)'], ['white', 'White'], ['view', 'As the view'], ['transparent', 'Transparent']];
export const RENDER_SAMPLES = [16, 64, 128, 256];
// Looks for slides and posters, beside the photo-real one: X-ray (faint glass bodies, bright edges), Highlight (the chosen bodies in amber,
// the rest faded) and Flat (one tone for every body, crisp edges). Tones colour the Flat look and the faded bodies.
export const RENDER_LOOKS = [['realistic', 'Realistic'], ['xray', 'X-ray'], ['highlight', 'Highlight'], ['flat', 'Flat colour']];
export const RENDER_TONES = [['teal', 'Teal'], ['steel', 'Steel'], ['paper', 'Paper'], ['model', 'Model colours']];
export const DEFAULT_RENDER = { background: 'studio', environment: 1, exposure: 1, shadows: true, edges: false, size: '1920x1080', width: 1920, height: 1080, samples: 64, format: 'png',
  look: 'realistic', tone: 'teal', highlight: [], hdrRotation: 0 };

const TONES = {
  teal: { body: 0x2c6f6a, edge: 0xa6efe0, metalness: 0.75, roughness: 0.3 },
  steel: { body: 0x8a99a6, edge: 0xdfe8ee, metalness: 0.75, roughness: 0.3 },
  paper: { body: 0xf2efe6, edge: 0x7f8f99, metalness: 0, roughness: 0.8 },
  model: { body: null, edge: 0x24313a, metalness: 0.2, roughness: 0.55 },
};
// The material and edge settings one body wears in a look other than Realistic, or null for Realistic. `color` null means the body's own colour.
export function lookSpec(look, tone = 'teal', lit = false) {
  const t = TONES[tone] || TONES.teal;
  if (look === 'xray') return { color: 0x3fb8a2, metalness: 0.3, roughness: 0.5, opacity: 0.16, transparent: true, castShadow: false, edge: { color: 0x8ff0dc, opacity: 0.55 } };
  if (look === 'highlight') return lit
    ? { color: 0xf0a53a, metalness: 0.35, roughness: 0.35, emissive: 0x5a3000, emissiveIntensity: 0.35, opacity: 1, transparent: false, castShadow: true, edge: { color: 0xffe2b0, opacity: 0.9 } }
    : { color: t.body ?? 0x6f8794, metalness: 0.2, roughness: 0.6, opacity: 0.08, transparent: true, castShadow: false, edge: { color: 0x9fb4c0, opacity: 0.18 } };
  if (look === 'flat') return { color: t.body, metalness: t.metalness, roughness: t.roughness, opacity: 1, transparent: false, castShadow: true, edge: { color: t.edge, opacity: 0.75 } };
  return null;
}

// Camera angles for typed views, in the view's frame (Y up): azimuth turns from +Z toward +X, elevation lifts toward +Y. Degrees.
export function cameraPosition(target, distance, azimuth, elevation) {
  const a = THREE.MathUtils.degToRad(Number(azimuth) || 0), e = THREE.MathUtils.degToRad(Math.max(-89.9, Math.min(89.9, Number(elevation) || 0)));
  return new THREE.Vector3(target.x + distance * Math.cos(e) * Math.sin(a), target.y + distance * Math.sin(e), target.z + distance * Math.cos(e) * Math.cos(a));
}
export function cameraAngles(position, target) {
  const d = new THREE.Vector3().subVectors(position, target), length = Math.max(d.length(), 1e-9);
  const round = value => Math.round(value * 10) / 10;
  return { azimuth: round(THREE.MathUtils.radToDeg(Math.atan2(d.x, d.z))), elevation: round(THREE.MathUtils.radToDeg(Math.asin(Math.max(-1, Math.min(1, d.y / length))))), distance: length };
}

// The picture size in pixels for the settings: a preset, the custom numbers, or the view's own canvas. Kept within what the GPU can draw.
export function renderSize(settings = {}, view = [1280, 720], max = 8192) {
  let [width, height] = settings.size === 'view' ? view : settings.size === 'custom' ? [settings.width, settings.height] : String(settings.size || '1920x1080').split('x').map(Number);
  width = Math.round(Number(width) || 1920); height = Math.round(Number(height) || 1080);
  const scale = Math.min(1, max / Math.max(width, height));
  return [Math.max(16, Math.round(width * scale)), Math.max(16, Math.round(height * scale))];
}

// What a body is made of, as one of the material library's categories: from the library row when the name is one of its materials, else from
// words in the name. 'glass' and 'default' are the render's own.
const CATEGORY_WORDS = [
  ['glass', /glass|perspex|plexi|clear acrylic/i],
  ['metal', /steel|stainless|alumin|titan|copper|brass|bronze|iron|zinc|nickel|gold|silver|chrom|magnes|inconel|metal/i],
  ['composite', /carbon|fibre|fiber|composite|cfrp|gfrp|kevlar/i],
  ['elastomer', /rubber|silicone|elastomer|epdm|neoprene|tpu|tpe|foam/i],
  ['natural', /wood|oak|pine|birch|beech|maple|walnut|plywood|mdf|bamboo|cork|leather|paper|card|timber/i],
  ['ceramic', /ceramic|porcelain|concrete|stone|marble|granite|brick|alumina/i],
  ['liquid', /water|oil|liquid/i],
  ['polymer', /\babs\b|\bpla\b|petg|nylon|\bpa\d*\b|polymer|plastic|acryl|pmma|\bpc\b|polycarb|poly|hdpe|ldpe|\bpp\b|pvc|pom|delrin|peek|resin/i],
];
export function materialCategory(name, known = {}) {
  const text = String(name || '');
  if (!text) return 'default';
  if (/glass/i.test(text)) return 'glass';
  if (known[text]) return known[text];
  return (CATEGORY_WORDS.find(([, pattern]) => pattern.test(text)) || ['default'])[0];
}

// Finishes (AssignMaterial / BodyAppearance `finish`, mtstudio/kernel/ops/finish.py): how a surface looks whatever it is made of.
// wood, marble and granite are solid textures worked out in the shader from the body's own 3D position (no texture coordinates needed).
export const FINISH_LOOKS = {
  'gloss paint': { metalness: 0, roughness: 0.3, clearcoat: 1, clearcoatRoughness: 0.04 },
  'metallic paint': { metalness: 0.55, roughness: 0.38, clearcoat: 1, clearcoatRoughness: 0.05 },
  'matte paint': { metalness: 0, roughness: 0.92, clearcoat: 0, clearcoatRoughness: 0 },
  satin: { metalness: 0, roughness: 0.55, clearcoat: 0.3, clearcoatRoughness: 0.4 },
  polished: { metalness: 1, roughness: 0.07, clearcoat: 0, clearcoatRoughness: 0 },
  chrome: { metalness: 1, roughness: 0.04, clearcoat: 0, clearcoatRoughness: 0 },
  'brushed metal': { metalness: 1, roughness: 0.28, anisotropy: 0.8, clearcoat: 0, clearcoatRoughness: 0 },
  anodised: { metalness: 0.75, roughness: 0.32, clearcoat: 0.4, clearcoatRoughness: 0.25 },
  wood: { metalness: 0, roughness: 0.55, clearcoat: 0.35, clearcoatRoughness: 0.3, pattern: 'wood' },
  marble: { metalness: 0, roughness: 0.18, clearcoat: 0.6, clearcoatRoughness: 0.08, pattern: 'marble' },
  granite: { metalness: 0, roughness: 0.35, clearcoat: 0.3, clearcoatRoughness: 0.2, pattern: 'granite' },
};

// The finish a body is drawn with: the one it was given, or for a wood, marble or granite material that texture.
export function finishOf(row = {}) {
  if (row.finish && FINISH_LOOKS[row.finish]) return row.finish;
  const name = String(row.material || '');
  if (/oak|walnut|wood|pine|maple|beech|birch|teak|mahogany|cherry|\bash\b|timber|plywood/i.test(name)) return 'wood';
  if (/marble/i.test(name)) return 'marble';
  if (/granite|stone/i.test(name)) return 'granite';
  return '';
}

const NOISE_GLSL = `
float mtHash(vec3 p) { p = fract(p * 0.3183099 + 0.1); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
float mtNoise(vec3 x) {
  vec3 i = floor(x), f = fract(x); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(mix(mtHash(i), mtHash(i + vec3(1, 0, 0)), f.x), mix(mtHash(i + vec3(0, 1, 0)), mtHash(i + vec3(1, 1, 0)), f.x), f.y),
             mix(mix(mtHash(i + vec3(0, 0, 1)), mtHash(i + vec3(1, 0, 1)), f.x), mix(mtHash(i + vec3(0, 1, 1)), mtHash(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}
float mtFbm(vec3 p) { float v = 0.0, a = 0.5; for (int k = 0; k < 5; k++) { v += a * mtNoise(p); p *= 2.03; a *= 0.5; } return v; }
`;
// Each pattern changes diffuseColor from the body's own colour, in metres of the model: wood rings about 4 mm apart round the vertical axis,
// marble veins a few centimetres apart, granite speckles of a millimetre or two.
const PATTERN_GLSL = {
  wood: `{ vec3 q = vPatternPos * 250.0; float ring = length(q.xz) + mtFbm(q * 0.15) * 3.0 + mtFbm(q * vec3(0.02, 0.6, 0.02)) * 0.8;
    float grain = smoothstep(0.25, 0.75, abs(fract(ring) * 2.0 - 1.0)); float fibre = mtFbm(q * vec3(2.0, 0.08, 2.0));
    diffuseColor.rgb *= mix(0.68, 1.12, grain) * mix(0.9, 1.06, fibre); }`,
  marble: `{ vec3 q = vPatternPos * 12.0; float v = sin(q.x * 3.0 + q.y * 1.3 + mtFbm(q * 1.8) * 7.0);
    float vein = 1.0 - smoothstep(0.0, 0.16, abs(v)); float cloud = mtFbm(q * 3.0);
    diffuseColor.rgb = mix(diffuseColor.rgb * mix(0.92, 1.06, cloud), diffuseColor.rgb * 0.32, vein * 0.8); }`,
  granite: `{ vec3 q = vPatternPos * 600.0; float n = mtFbm(q); float speck = step(0.62, mtNoise(q * 1.7)); float light = step(0.7, mtNoise(q * 1.3 + 7.0));
    diffuseColor.rgb *= mix(0.75, 1.1, n); diffuseColor.rgb = mix(diffuseColor.rgb, diffuseColor.rgb * 0.25, speck * 0.8); diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.92), light * 0.5); }`,
};

// Puts a solid texture on a material: the shader is given the vertex position and the pattern's colour change.
export function applyPattern(material, pattern) {
  if (!PATTERN_GLSL[pattern]) return material;
  material.onBeforeCompile = shader => {
    shader.vertexShader = shader.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vPatternPos;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvPatternPos = position;');
    shader.fragmentShader = shader.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec3 vPatternPos;\n${NOISE_GLSL}`)
      .replace('#include <color_fragment>', `#include <color_fragment>\n${PATTERN_GLSL[pattern]}`);
  };
  material.customProgramCacheKey = () => `mt-pattern-${pattern}`;
  material.userData.pattern = pattern;
  return material;
}

const CLEAR_GLASS = 0.25;   // a body this see-through is clear glass, not tinted or frosted

// The physical material settings for one body: { metalness, roughness, clearcoat, clearcoatRoughness, transmission, ior, sheen }.
// See-through bodies (opacity below 1, the material library's glass) become transmissive.
export function physicalLook({ category = 'default', opacity = 1, closed = true, finish = '' } = {}) {
  const looks = {
    metal: { metalness: 1, roughness: 0.32, clearcoat: 0, clearcoatRoughness: 0, transmission: 0 },
    polymer: { metalness: 0, roughness: 0.42, clearcoat: 0.25, clearcoatRoughness: 0.35, transmission: 0 },
    composite: { metalness: 0.05, roughness: 0.38, clearcoat: 0.8, clearcoatRoughness: 0.12, transmission: 0 },
    elastomer: { metalness: 0, roughness: 0.86, clearcoat: 0, clearcoatRoughness: 0, transmission: 0 },
    natural: { metalness: 0, roughness: 0.72, clearcoat: 0.1, clearcoatRoughness: 0.6, transmission: 0 },
    ceramic: { metalness: 0, roughness: 0.25, clearcoat: 0.5, clearcoatRoughness: 0.1, transmission: 0 },
    liquid: { metalness: 0, roughness: 0.03, clearcoat: 0, clearcoatRoughness: 0, transmission: 0.85 },
    glass: { metalness: 0, roughness: 0.04, clearcoat: 0, clearcoatRoughness: 0, transmission: 0.95 },
    default: { metalness: 0.05, roughness: 0.45, clearcoat: 0.1, clearcoatRoughness: 0.4, transmission: 0 },
  };
  const { pattern, ...finished } = FINISH_LOOKS[finish] || {};
  const look = { ...(looks[category] || looks.default), ...finished, ior: category === 'liquid' ? 1.33 : 1.5 };
  if (closed && opacity < 1 && !look.transmission) Object.assign(look, looks.glass);
  if (closed && opacity <= CLEAR_GLASS && look.transmission) Object.assign(look, { roughness: 0, transmission: 1 });   // a polished crystal or lens: what is behind it stays sharp and has no veil
  return look;
}

// A low-discrepancy sequence in [-0.5, 0.5]^2: where each sample's camera sits inside its pixel. Sample 0 is the centre.
const halton = (index, base) => { let f = 1, r = 0; while (index > 0) { f /= base; r += f * (index % base); index = Math.floor(index / base); } return r; };
// The render's key light for a look (`light`: lighting.* settings, missing ones the Studio default), in the view's frame (Y up), for a model
// of this centre and radius: where it stands, its colour and strength. Studio puts it where the render's light always stood, front left
// and above, at (-1.6, 3.2, 2.2) radii from the centre; the strength is 1.8 at the default brightness of 1 (LGT-001).
export function keyLightFor(center, radius, light = {}) {
  const lit = resolveLighting({ ...LIGHT_DEFAULTS, ...(light || {}) }), [dx, dy, dz] = viewDirection(lit.direction), reach = radius * Math.hypot(1.6, 3.2, 2.2);
  return { position: [center[0] + dx * reach, center[1] + dy * reach, center[2] + dz * reach], colour: lit.keyColour, intensity: 1.8 * lit.key, fill: lit.ambient / LIGHT_DEFAULTS['lighting.ambient'] };
}
// How thick a see-through body bends the light: 5% of the scene, but never more than the body's own thinnest side. A 2 mm watch crystal drawn
// as 10 mm of glass showed a dial bent out of shape.
export function glassThickness(scene, geometry) {
  if (!geometry.boundingBox) geometry.computeBoundingBox();
  const own = geometry.boundingBox.getSize(new THREE.Vector3()), thinnest = Math.min(own.x, own.y, own.z);
  const usual = Math.max(scene.length() * 0.05, 0.001);
  return thinnest > 0 ? Math.min(usual, thinnest) : usual;
}
export const jitterOf = index => index === 0 ? [0, 0] : [halton(index, 2) - 0.5, halton(index, 3) - 0.5];

// Instant radiosity: trace a light path and place a shadowed secondary emitter at each diffuse hit.
function traceBounces(lights, meshes, bounds, key, sample) {
  if (!lights.length) return;
  const radius = Math.max(bounds.getSize(new THREE.Vector3()).length() / 2, 0.001);
  const center = bounds.getCenter(new THREE.Vector3());
  const direction = key.target.position.clone().sub(key.position).normalize();
  const tangent = new THREE.Vector3(), bitangent = new THREE.Vector3();
  function basis(axis) {
    tangent.set(0, Math.abs(axis.y) > 0.9 ? 0 : 1, Math.abs(axis.y) > 0.9 ? 1 : 0).cross(axis).normalize();
    bitangent.crossVectors(axis, tangent);
  }
  basis(direction);
  const origin = center.addScaledVector(direction, -2 * radius)
    .addScaledVector(tangent, (halton(sample + 1, 2) * 2 - 1) * radius)
    .addScaledVector(bitangent, (halton(sample + 1, 3) * 2 - 1) * radius);
  const ray = new THREE.Raycaster(), throughput = key.color.clone().multiplyScalar(key.intensity * radius * radius);
  for (const light of lights) light.intensity = 0;
  for (const [depth, light] of lights.entries()) {
    ray.set(origin, direction);
    const hit = ray.intersectObjects(meshes, false)[0];
    if (!hit?.face) break;
    const material = Array.isArray(hit.object.material) ? hit.object.material[hit.face.materialIndex] : hit.object.material;
    const normal = hit.face.normal.clone().applyNormalMatrix(new THREE.Matrix3().getNormalMatrix(hit.object.matrixWorld));
    if (normal.dot(direction) > 0) normal.negate();
    throughput.multiply(material.color).multiplyScalar((1 - (material.metalness || 0)) * (1 - (material.transmission || 0)));
    if (Math.max(throughput.r, throughput.g, throughput.b) < 1e-10) break;
    origin.copy(hit.point).addScaledVector(normal, 0.002 * radius);
    light.position.copy(origin); light.color.copy(throughput); light.intensity = 1;
    light.shadow.camera.near = 0.001 * radius; light.shadow.camera.far = 5 * radius; light.shadow.camera.updateProjectionMatrix();
    basis(normal);
    const seed = 1 + sample + depth * 257, angle = 2 * Math.PI * halton(seed, 5), disk = halton(seed, 7);
    direction.copy(normal).multiplyScalar(Math.sqrt(1 - disk)).addScaledVector(tangent, Math.sqrt(disk) * Math.cos(angle)).addScaledVector(bitangent, Math.sqrt(disk) * Math.sin(angle));
  }
}

const QUAD_VERTEX = 'varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }';
const BLEND_FRAGMENT = `uniform sampler2D tAcc; uniform sampler2D tNew; uniform float weight; varying vec2 vUv;
void main() { gl_FragColor = mix(texture2D(tAcc, vUv), texture2D(tNew, vUv), weight); }`;
// ACES filmic exactly as three's ACESFilmicToneMapping (so the saved picture matches the view), then the sRGB curve. A see-through background
// keeps its alpha; colours are un-premultiplied so the PNG's edges are clean.
const FINAL_FRAGMENT = `uniform sampler2D tAcc; uniform float exposure; varying vec2 vUv;
vec3 fitRRT(vec3 v) { vec3 a = v * (v + 0.0245786) - 0.000090537; vec3 b = v * (0.983729 * v + 0.4329510) + 0.238081; return a / b; }
vec3 aces(vec3 color) {
  const mat3 inputMat = mat3(vec3(0.59719, 0.07600, 0.02840), vec3(0.35458, 0.90834, 0.13383), vec3(0.04823, 0.01566, 0.83777));
  const mat3 outputMat = mat3(vec3(1.60475, -0.10208, -0.00327), vec3(-0.53108, 1.10813, -0.07276), vec3(-0.07367, -0.00605, 1.07602));
  color *= exposure / 0.6; color = inputMat * color; color = fitRRT(color); color = outputMat * color; return clamp(color, 0.0, 1.0);
}
vec3 srgb(vec3 c) { return mix(c * 12.92, 1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055, step(vec3(0.0031308), c)); }
void main() {
  vec4 texel = texture2D(tAcc, vUv);
  vec3 color = texel.a > 0.0001 ? texel.rgb / texel.a : texel.rgb;
  gl_FragColor = vec4(srgb(aces(max(color, vec3(0.0)))), clamp(texel.a, 0.0, 1.0));
}`;

export function attachRenderStudio({ scene, getCamera, renderer, wake = () => {}, meshes = () => [], active = () => true, hide = () => [], controls = null, selected = () => [] }) {
  let on = false, settings = { ...DEFAULT_RENDER }, environment = null, known = {}, saved = null, busy = false;
  const canvas = renderer.domElement;
  const guide = document.createElement('div');
  guide.className = 'render-frame-guide';
  guide.hidden = true;
  canvas.parentElement.appendChild(guide);
  function updateGuide() {
    guide.hidden = !(on && settings.guides);
    if (guide.hidden) return;
    const [width, height] = renderSize(settings, [canvas.width, canvas.height]);
    const scale = Math.min(canvas.clientWidth / width, canvas.clientHeight / height);
    Object.assign(guide.style, { width: width * scale + 'px', height: height * scale + 'px',
      left: canvas.offsetLeft + (canvas.clientWidth - width * scale) / 2 + 'px',
      top: canvas.offsetTop + (canvas.clientHeight - height * scale) / 2 + 'px' });
  }
  const resize = new ResizeObserver(updateGuide);
  resize.observe(canvas);
  const swapped = new Map();   // mesh -> { original, physical, cast, receive, edges }
  const key = new THREE.DirectionalLight(0xffffff, 1.8);
  key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.radius = 3; key.shadow.bias = -0.0002;
  key.userData.renderStudio = true;
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.ShadowMaterial({ opacity: 0.38, depthWrite: false }));
  ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; ground.raycast = () => {}; ground.userData.renderStudio = true;
  let box = new THREE.Box3(), boxKey = '';
  fetchRetrying('/api/materials').then(response => response.json()).then(data => { known = Object.fromEntries((data.materials || []).filter(row => row.name && row.category).map(row => [row.name, row.category])); restyle(); })
    .catch(() => { /* the names alone are enough */ });
  const environmentMap = () => {
    if (environment) return environment;
    try { const generator = new THREE.PMREMGenerator(renderer); environment = generator.fromScene(new RoomEnvironment(), 0.04).texture; generator.dispose(); } catch (error) { console.warn('Environment light not available', error); }
    return environment;
  };
  // faces with a finish of their own (sceneGeometry syncFaceTints): real metal in this light, the view's look again after it
  const faceFinishes = (mesh, studio) => {
    for (const tint of mesh.userData.tints || []) {
      const finish = tint.material.userData.finish;
      if (!finish) continue;
      tint.visible = studio || !specFor(mesh);   // a slide look (X-ray, flat) draws the whole body its own way
      if (finish.uniforms.finishStudio.value !== (studio ? 1 : 0)) { setStudio(tint.material, studio); tint.receiveShadow = !studio; }
    }
  };
  const solids = () => meshes().filter(mesh => mesh?.isMesh && mesh.userData?.objectId);
  const specFor = mesh => lookSpec(settings.look, settings.tone, (settings.highlight || []).includes(mesh.userData.objectId));
  const physicalFor = (mesh, original) => {
    const spec = specFor(mesh);
    if (spec) {   // a slide look: one material from the look, not from what the body is made of
      const own = mesh.userData.baseColor ?? original.color?.getHex?.() ?? 0x9aa4ab;
      const material = new THREE.MeshPhysicalMaterial({ color: new THREE.Color(spec.color ?? own), metalness: spec.metalness, roughness: spec.roughness,
        emissive: new THREE.Color(spec.emissive ?? 0x000000), emissiveIntensity: spec.emissiveIntensity ?? 0, transparent: spec.transparent, opacity: spec.opacity,
        depthWrite: !spec.transparent, side: spec.transparent ? THREE.DoubleSide : original.side,
        polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1 });
      material.userData.renderStudio = true;
      return material;
    }
    const row = mesh.userData.preview || {}, finish = finishOf(row);
    const look = physicalLook({ category: materialCategory(row.material, known), opacity: row.opacity ?? 1, closed: row.closed !== false, finish });
    const material = new THREE.MeshPhysicalMaterial({ color: new THREE.Color(mesh.userData.baseColor ?? original.color?.getHex?.() ?? 0x9aa4ab), side: original.side,
      polygonOffset: original.polygonOffset, polygonOffsetFactor: original.polygonOffsetFactor, polygonOffsetUnits: original.polygonOffsetUnits, ...look,
      thickness: glassThickness(box.getSize(new THREE.Vector3()), mesh.geometry) });
    if (row.ghost || (!look.transmission && original.transparent)) { material.transparent = true; material.opacity = original.opacity; material.depthWrite = original.depthWrite; }
    if (FINISH_LOOKS[finish]?.pattern) applyPattern(material, FINISH_LOOKS[finish].pattern);
    material.userData.renderStudio = true;
    return material;
  };
  // The light of the look (`settings.light`, the lighting.* settings): the key light comes from its direction at a fixed distance, with its
  // colour and strength (1 = the 1.8 this mode always used); the fill scales the room light. Studio (235 degrees, 50 up) is where the key
  // light always stood here: front left and above.
  const aimKey = () => {
    const center = box.getCenter(new THREE.Vector3()), placed = keyLightFor(center.toArray(), Math.max(box.getSize(new THREE.Vector3()).length() / 2, 0.01), settings.light);
    key.position.fromArray(placed.position); key.target.position.copy(center); key.target.updateMatrixWorld();
    key.color.setHex(placed.colour); key.intensity = placed.intensity;
  };
  const fit = list => {   // the key light, its shadow camera and the ground follow the solids
    const next = new THREE.Box3();
    list.forEach(mesh => next.expandByObject(mesh));
    if (next.isEmpty()) next.set(new THREE.Vector3(-0.05, -0.05, -0.05), new THREE.Vector3(0.05, 0.05, 0.05));
    const signature = [...next.min.toArray(), ...next.max.toArray()].map(value => value.toFixed(5)).join();
    if (signature === boxKey) return;
    boxKey = signature; box = next;
    const center = box.getCenter(new THREE.Vector3()), radius = Math.max(box.getSize(new THREE.Vector3()).length() / 2, 0.01);
    aimKey();
    key.shadow.normalBias = radius * 0.004;   // in model units: a fixed 20 mm would lift the shadow off a small part altogether
    const camera = key.shadow.camera; camera.left = camera.bottom = -radius * 1.6; camera.right = camera.top = radius * 1.6; camera.near = radius * 0.1; camera.far = radius * 10; camera.updateProjectionMatrix();
    ground.scale.set(radius * 12, radius * 12, 1); ground.position.set(center.x, box.min.y - radius * 0.002, center.z);
  };
  const LOOK_KEYS = ['metalness', 'roughness', 'clearcoat', 'clearcoatRoughness', 'transmission', 'ior', 'anisotropy'];
  const SLIDE_KEYS = [...LOOK_KEYS, 'opacity'];   // a slide look also keeps its opacity: the view fades and unfades solids on its own
  const dropLookEdges = entry => { if (entry?.lookEdges) { entry.lookEdges.parent?.remove(entry.lookEdges); entry.lookEdges.geometry.dispose(); entry.lookEdges.material.dispose(); entry.lookEdges = null; } };
  const viewEdgesShown = (mesh, entry) => !entry.lookEdges && Boolean(settings.edges) && entry.edges !== false;
  const sync = () => {   // runs before every frame while the mode is on: new or rebuilt solids get their physical material, and the view's own props stay hidden
    if (!on) return;
    hide().filter(Boolean).forEach(item => { item.visible = false; });
    const list = solids(), live = new Set(list);
    for (const [mesh, entry] of swapped) if (!live.has(mesh)) { dropLookEdges(entry); if (entry.original !== mesh.material) entry.original.dispose?.(); swapped.delete(mesh); }
    fit(list);
    for (const mesh of list) {
      faceFinishes(mesh, false);
      const entry = swapped.get(mesh), ours = entry && mesh.material === entry.physical;
      if (ours && entry.preview === mesh.userData.preview && entry.shape === mesh.geometry) {   // the view sets roughness and opacity on whatever material a solid wears: keep the look
        for (const name of entry.keys) if (entry.physical[name] !== entry.look[name]) entry.physical[name] = entry.look[name];
        if (entry.tint) {   // a slide look also holds its colours: hover and selection repaint whatever material a solid wears
          if (!entry.physical.color.equals(entry.tint.color)) entry.physical.color.copy(entry.tint.color);
          if (!entry.physical.emissive.equals(entry.tint.emissive)) entry.physical.emissive.copy(entry.tint.emissive);
          if (entry.physical.emissiveIntensity !== entry.tint.emissiveIntensity) entry.physical.emissiveIntensity = entry.tint.emissiveIntensity;
        }
        if (mesh.userData.edges && mesh.userData.edges.visible !== viewEdgesShown(mesh, entry)) mesh.userData.edges.visible = viewEdgesShown(mesh, entry);
        continue;
      }
      if (entry) { entry.physical.dispose(); dropLookEdges(entry); }
      const original = ours ? entry.original : mesh.material;
      if (entry && !ours) entry.original.dispose?.();   // the view gave the solid a new material of its own: that one is the original now
      const physical = physicalFor(mesh, original), edges = mesh.userData.edges, spec = specFor(mesh), keys = spec ? SLIDE_KEYS : LOOK_KEYS;
      mesh.material = physical;
      let lookEdges = null;
      if (spec) {   // the look's own edges, in its colours: the view's edges are shared by every solid and stay as they are
        lookEdges = new THREE.LineSegments(shapeEdgesGeometry(mesh.geometry, mesh.userData.preview?.face_ends), new THREE.LineBasicMaterial({ color: spec.edge.color, transparent: true, opacity: spec.edge.opacity, depthWrite: false }));
        lookEdges.raycast = () => {}; lookEdges.userData.renderStudio = true; mesh.add(lookEdges);
      }
      const tint = spec ? { color: physical.color.clone(), emissive: physical.emissive.clone(), emissiveIntensity: physical.emissiveIntensity } : null;
      const next = { original, physical, keys, tint, look: Object.fromEntries(keys.map(name => [name, physical[name]])), preview: mesh.userData.preview, shape: mesh.geometry, lookEdges,
        cast: entry ? entry.cast : mesh.castShadow, receive: entry ? entry.receive : mesh.receiveShadow, edges: entry ? entry.edges : edges?.visible };
      swapped.set(mesh, next);
      mesh.castShadow = spec ? spec.castShadow : true; mesh.receiveShadow = true;
      if (edges) edges.visible = viewEdgesShown(mesh, next);
    }
  };
  const restyle = () => { for (const entry of swapped.values()) entry.preview = null; wake(); };   // settings or the materials table changed: build the looks again
  const applySettings = () => {
    renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = Number(settings.exposure) || 1;
    renderer.shadowMap.enabled = Boolean(settings.shadows); renderer.shadowMap.type = THREE.PCFShadowMap; renderer.shadowMap.needsUpdate = true;
    key.castShadow = Boolean(settings.shadows); ground.visible = Boolean(settings.shadows);
    const map = settings.hdr?.texture || environmentMap();
    if (settings.hdr) map.mapping = THREE.EquirectangularReflectionMapping;
    scene.environment = map; scene.environmentIntensity = Number(settings.environment) * keyLightFor([0, 0, 0], 1, settings.light).fill;
    scene.environmentRotation.y = scene.backgroundRotation.y = THREE.MathUtils.degToRad(Number(settings.hdrRotation) || 0);   // turn the HDR image (or the room) about the vertical axis (LGT-012)
    aimKey();
    if (settings.background === 'studio') { scene.background = map; scene.backgroundBlurriness = 0.65; scene.backgroundIntensity = 0.9 * Math.min(1.5, keyLightFor([0, 0, 0], 1, settings.light).fill); }   // the room dims with the fill: Night is dark (LGT-015)
    else if (settings.background === 'white') { scene.background = new THREE.Color(0xffffff); }
    else if (settings.background === 'transparent') { scene.background = null; }
    else scene.background = saved.background;
    for (const [mesh, entry] of swapped) { const edges = mesh.userData.edges; if (edges) edges.visible = viewEdgesShown(mesh, entry); }
    updateGuide(); restyle();
  };
  const turnOn = () => {
    if (on) return;
    on = true;
    const lights = [];
    scene.traverse(item => { if (item.isLight && !item.userData.renderStudio) lights.push([item, item.intensity]); });
    saved = { toneMapping: renderer.toneMapping, exposure: renderer.toneMappingExposure, shadows: renderer.shadowMap.enabled, shadowType: renderer.shadowMap.type,
      background: scene.background, environment: scene.environment, environmentIntensity: scene.environmentIntensity, blur: scene.backgroundBlurriness, backgroundIntensity: scene.backgroundIntensity,
      lights, props: hide().map(item => item ? item.visible : true), before: scene.onBeforeRender };
    lights.forEach(([light]) => { light.userData.renderDim = light.isHemisphereLight ? 0.12 : 0.1; light.intensity *= light.userData.renderDim; });   // the view sets its lights times renderDim while the mode is on
    scene.add(key, key.target, ground);
    const before = saved.before;
    scene.onBeforeRender = (...args) => { before?.apply(scene, args); sync(); };
    sync(); applySettings(); wake();
    renderer.domElement.dataset.renderStudio = 'on';   // for tests: the mode is on
  };
  const turnOff = () => {
    if (!on) return;
    on = false;
    updateGuide();
    solids().forEach(mesh => faceFinishes(mesh, true));
    for (const [mesh, entry] of swapped) {
      if (mesh.material === entry.physical) { if (!entry.lookEdges) entry.original.color?.copy?.(entry.physical.color); mesh.material = entry.original; }   // a colour set while the mode was on stays (not a look's tone)
      entry.physical.dispose(); dropLookEdges(entry);
      mesh.castShadow = entry.cast; mesh.receiveShadow = entry.receive;
      if (mesh.userData.edges && entry.edges !== undefined) mesh.userData.edges.visible = entry.edges;
    }
    swapped.clear();
    scene.remove(key, key.target, ground);
    renderer.toneMapping = saved.toneMapping; renderer.toneMappingExposure = saved.exposure; renderer.shadowMap.enabled = saved.shadows; renderer.shadowMap.type = saved.shadowType;
    scene.environmentRotation.y = scene.backgroundRotation.y = 0;
    scene.background = saved.background; scene.environment = saved.environment; scene.environmentIntensity = saved.environmentIntensity; scene.backgroundBlurriness = saved.blur; scene.backgroundIntensity = saved.backgroundIntensity;
    saved.lights.forEach(([light]) => { const dim = light.userData.renderDim || 1; delete light.userData.renderDim; light.intensity /= dim; });   // undimmed, not put back: a look chosen meanwhile stays (LGT-002)
    hide().forEach((item, index) => { if (item) item.visible = saved.props[index] ?? true; });   // by place: the grid is rebuilt as the view zooms
    scene.onBeforeRender = saved.before;
    scene.traverse(item => { if (item.material && !Array.isArray(item.material)) item.material.needsUpdate = true; });
    saved = null; boxKey = '';
    delete renderer.domElement.dataset.renderStudio;
    wake();
  };
  const onMode = event => {
    if (!active()) return;
    const detail = event.detail || {};
    if (detail.settings) settings = { ...settings, ...detail.settings };
    if (detail.on === false) turnOff();
    else if (detail.on) { if (on) applySettings(); else turnOn(); }
  };
  // Cameras of saved shots: where the camera is, what it looks at, and how much of the scene the view's height holds (works for both projections)
  const targetOf = () => controls?.target?.clone?.() || box.getCenter(new THREE.Vector3());
  const heightOf = camera => camera.isOrthographicCamera ? (camera.top - camera.bottom) / camera.zoom
    : 2 * camera.position.distanceTo(targetOf()) * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
  const cameraNow = () => {
    const camera = getCamera(), target = targetOf(), round = values => values.map(value => Number(value.toPrecision(7)));
    return { position: round(camera.position.toArray()), target: round(target.toArray()), up: round(camera.up.toArray()), height: Number(heightOf(camera).toPrecision(7)),
      ...cameraAngles(camera.position, target) };
  };
  function placeCamera(camera, spec) {
    const target = new THREE.Vector3().fromArray(spec.target || [0, 0, 0]);
    camera.position.fromArray(spec.position || [0, 0, 1]);
    if (spec.up) camera.up.fromArray(spec.up);
    camera.lookAt(target);
    if (camera.isOrthographicCamera && spec.height > 0) camera.zoom = (camera.top - camera.bottom) / spec.height;
    camera.updateProjectionMatrix();
    return target;
  }
  const onQuery = event => {   // the Render panel asks for the view: { what: 'view' | 'turn' | 'place', reply(info) }
    if (!active()) return;
    const detail = event.detail || {}, camera = getCamera();
    if (detail.what === 'turn' || detail.what === 'place') {
      if (detail.what === 'turn') {
        const target = targetOf(), distance = camera.position.distanceTo(target);
        camera.position.copy(cameraPosition(target, distance, detail.azimuth, detail.elevation)); camera.up.set(0, 1, 0); camera.lookAt(target);
      } else {
        const target = placeCamera(camera, detail.camera || {});
        controls?.target?.copy?.(target);
      }
      controls?.update?.(); wake();
    }
    detail.reply?.({ camera: cameraNow(), selected: [...(selected() || [])] });
  };
  // Render & Save: the accumulation, off screen, at the chosen size
  const renderPicture = async ({ settings: wanted = {}, progress = () => {}, cancelled = () => false }) => {
    const was = on, before = { ...settings };
    settings = { ...settings, ...wanted };
    if (!on) turnOn(); else applySettings();
    const canvas = renderer.domElement, max = Math.min(renderer.capabilities.maxTextureSize || 4096, 8192);
    const [width, height] = renderSize(settings, [canvas.width, canvas.height], max);
    const view = getCamera(), camera = view.clone();
    if (settings.camera) placeCamera(camera, settings.camera);   // a saved shot: its own camera, whatever the view shows
    if (settings.guides) camera.zoom *= Math.max(1, (width / height) / (canvas.clientWidth / canvas.clientHeight));
    if (camera.isPerspectiveCamera) camera.aspect = width / height;
    else { const half = (camera.top - camera.bottom) / 2; camera.top = half; camera.bottom = -half; camera.left = -half * width / height; camera.right = half * width / height; }
    camera.updateProjectionMatrix();
    const float = renderer.extensions.has('EXT_color_buffer_float') ? THREE.FloatType : THREE.HalfFloatType;
    const target = options => new THREE.WebGLRenderTarget(width, height, { type: float, depthBuffer: false, ...options });
    const sample = target({ depthBuffer: true, samples: 4 }), accumulation = [target(), target()], output = new THREE.WebGLRenderTarget(width, height, { depthBuffer: false });
    const quadCamera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1), quadScene = new THREE.Scene(), quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2));
    quadScene.add(quad);
    const blend = new THREE.ShaderMaterial({ uniforms: { tAcc: { value: null }, tNew: { value: null }, weight: { value: 1 } }, vertexShader: QUAD_VERTEX, fragmentShader: BLEND_FRAGMENT, depthTest: false, depthWrite: false });
    const final = new THREE.ShaderMaterial({ uniforms: { tAcc: { value: null }, exposure: { value: Number(settings.exposure) || 1 } }, vertexShader: QUAD_VERTEX, fragmentShader: FINAL_FRAGMENT, depthTest: false, depthWrite: false });
    const clear = new THREE.Color(), clearAlpha = renderer.getClearAlpha(), keyAt = key.position.clone(), toneMapping = renderer.toneMapping;
    renderer.getClearColor(clear);
    const total = Math.max(1, Math.round(Number(settings.samples) || 64)), radius = Math.max(box.getSize(new THREE.Vector3()).length() * 0.12, 0.002);
    const across = new THREE.Vector3().subVectors(key.position, key.target.position).normalize(), u = new THREE.Vector3().crossVectors(across, new THREE.Vector3(0, 1, 0.001)).normalize(), v = new THREE.Vector3().crossVectors(across, u);
    let url = null, failure = null;
    const bounceLights = Array.from({ length: Math.min(4, Math.max(0, Number(settings.bounces) || 0)) }, () => {
      const light = new THREE.PointLight(0xffffff, 0); light.castShadow = true;
      light.shadow.mapSize.set(256, 256); scene.add(light); return light;
    });
    try {
      if (settings.background === 'transparent') renderer.setClearColor(0x000000, 0);
      for (let index = 0; index < total; index++) {
        if (cancelled()) throw new Error('Render cancelled');
        sync();
        const [jx, jy] = jitterOf(index);
        camera.setViewOffset(width, height, jx, jy, width, height);
        const [a, b] = jitterOf(index + 7), angle = a * Math.PI * 2 + Math.PI, reach = Math.sqrt(b + 0.5) * radius;   // a point on the light's disc
        key.position.copy(keyAt).addScaledVector(u, Math.cos(angle) * reach).addScaledVector(v, Math.sin(angle) * reach);
        traceBounces(bounceLights, solids().filter(mesh => mesh.visible), box, key, index);
        renderer.setRenderTarget(sample); renderer.clear(); renderer.render(scene, camera);
        blend.uniforms.tAcc.value = accumulation[0].texture; blend.uniforms.tNew.value = sample.texture; blend.uniforms.weight.value = 1 / (index + 1);
        quad.material = blend; renderer.setRenderTarget(accumulation[1]); renderer.render(quadScene, quadCamera);
        accumulation.reverse();
        progress(index + 1, total);
        if (index % 2 === 1) {   // let the page breathe (and the progress bar move). The view's own loop may draw meanwhile: point the
          renderer.setRenderTarget(null);   // renderer back at the canvas first, or that frame (the view's camera) lands in the accumulation
          await new Promise(resolve => window.setTimeout(resolve, 0));
        }
      }
      if (settings.denoise) {
        const filter = new THREE.ShaderMaterial({ uniforms: { image: { value: accumulation[0].texture }, pixel: { value: new THREE.Vector2(1 / width, 1 / height) } },
          vertexShader: QUAD_VERTEX, depthTest: false, depthWrite: false, fragmentShader: `
          uniform sampler2D image; uniform vec2 pixel; varying vec2 vUv;
          void main() {
            vec4 center = texture2D(image, vUv), sum = vec4(0.); float total = 0.;
            for (int x = -2; x <= 2; x++) for (int y = -2; y <= 2; y++) {
              vec2 offset = vec2(float(x), float(y)); vec4 sampleColor = texture2D(image, vUv + offset * pixel);
              vec4 delta = (sampleColor - center) / (1. + abs(center));
              float weight = exp(-0.5 * dot(offset, offset) - 80. * dot(delta, delta));
              sum += weight * sampleColor; total += weight;
            }
            gl_FragColor = sum / total;
          }` });
        try { quad.material = filter; renderer.setRenderTarget(accumulation[1]); renderer.render(quadScene, quadCamera); accumulation.reverse(); }
        finally { filter.dispose(); }
      }
      final.uniforms.tAcc.value = accumulation[0].texture; quad.material = final;
      renderer.toneMapping = THREE.NoToneMapping;
      if (settings.format === 'exr') {
        const { EXRExporter } = await import('three/examples/jsm/exporters/EXRExporter.js');
        const hdr = await new EXRExporter().parse(renderer, accumulation[0]);
        url = URL.createObjectURL(new Blob([hdr], { type: 'image/x-exr' }));
      } else {
      renderer.setRenderTarget(output); renderer.render(quadScene, quadCamera);
      const pixels = new Uint8Array(width * height * 4);
      renderer.readRenderTargetPixels(output, 0, 0, width, height, pixels);
      const picture = document.createElement('canvas');
      picture.width = width; picture.height = height;
      const context = picture.getContext('2d'), image = context.createImageData(width, height), row = width * 4;
      for (let y = 0; y < height; y++) image.data.set(pixels.subarray((height - 1 - y) * row, (height - y) * row), y * row);   // WebGL rows run bottom up
      context.putImageData(image, 0, 0);
        url = picture.toDataURL(settings.format === 'jpg' ? 'image/jpeg' : 'image/png', 0.95);
      }
    } catch (error) { failure = error; }
    renderer.setRenderTarget(null); renderer.toneMapping = toneMapping; renderer.setClearColor(clear, clearAlpha);
    key.position.copy(keyAt);
    bounceLights.forEach(light => { scene.remove(light); light.dispose(); });
    [sample, output, ...accumulation].forEach(item => item.dispose()); quad.geometry.dispose(); blend.dispose(); final.dispose();
    settings = before;
    if (!was) turnOff(); else applySettings();
    wake();
    if (failure) throw failure;
    return { url, width, height, samples: total };
  };
  const onSave = event => {
    if (!active() || busy) return;
    const detail = event.detail || {};
    busy = true;
    renderPicture(detail).then(result => detail.done?.(result, null)).catch(error => detail.done?.(null, error)).finally(() => { busy = false; });
  };
  window.addEventListener('mt-render-studio', onMode);
  window.addEventListener('mt-render-save', onSave);
  window.addEventListener('mt-render-query', onQuery);
  return {
    get on() { return on; },
    dispose() {
      window.removeEventListener('mt-render-studio', onMode);
      window.removeEventListener('mt-render-save', onSave);
      window.removeEventListener('mt-render-query', onQuery);
      turnOff();
      resize.disconnect(); guide.remove();
      environment?.dispose(); key.dispose(); ground.geometry.dispose(); ground.material.dispose();
    },
  };
}
