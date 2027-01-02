// The finish of one face (FaceAppearance `finish`): polished, or metal brushed straight, in rays from the middle (a watch dial) or in rings
// (a turned face). The brushing is worked out in the shader from the face's own middle, axis and long direction (mtstudio/kernel/ops/
// menu_operations.py face_grain), so it needs no picture and no texture coordinates, and the lines keep their size on a small or a large face.
// The ordinary 3D view has no room to mirror, so there the shader adds a plain studio (bright above, darker at the horizon); in the render
// mode the real light room is mirrored instead.
import * as THREE from 'three';

export const FACE_FINISHES = ['polished', 'brushed metal', 'sunray brushed', 'circular brushed'];
const ROUGHNESS = { polished: 0.07, 'brushed metal': 0.3, 'sunray brushed': 0.27, 'circular brushed': 0.28 };
// 0 polished, 1 straight lines along `along`, 2 rays from the middle, 3 rings round the axis
export function grainKind(look) {
  if (look?.finish === 'sunray brushed') return 2;
  if (look?.finish === 'circular brushed') return 3;
  if (look?.finish === 'brushed metal') return look.along ? 1 : 3;
  return 0;
}

const toScene = ([x, y, z]) => new THREE.Vector3(x, z, -y);   // as scenePoint: the model's Z is up, the scene's Y

const HEAD = `
varying vec3 vFinishPos;
uniform mat3 normalMatrix;
uniform vec3 finishCentre, finishAxis, finishAlong; uniform float finishSize, finishKind, finishStudio;
float finishHash(float n) { return fract(sin(n * 127.1) * 43758.5453); }
float finishNoise(float x) { float i = floor(x), f = fract(x); return mix(finishHash(i), finishHash(i + 1.0), f * f * (3.0 - 2.0 * f)); }
// lines at three widths; each fades out where it would be finer than a pixel
float finishLines(float x) {
  float sum = 0.0, scale = 90.0;
  for (int k = 0; k < 3; k++) { float fade = 1.0 - smoothstep(0.35, 1.0, fwidth(x) * scale); sum += (finishNoise(x * scale + float(k) * 17.0) - 0.5) * fade; scale *= 3.1; }
  return sum;
}`;
// Sets the grain (the way the lines run, in the view's frame) and tilts the normal across it
const GRAIN = `
vec3 finishGrain = vec3(0.0); float finishLine = 0.0;
if (finishKind > 0.5) {
  vec3 arm = vFinishPos - finishCentre; float height = dot(arm, finishAxis); vec3 flatArm = arm - height * finishAxis; float reach = length(flatArm);
  vec3 ray = flatArm / max(reach, 1e-9), ring = cross(finishAxis, ray), grain;
  if (finishKind < 1.5) { grain = finishAlong; finishLine = finishLines(dot(arm, normalize(cross(finishAxis, finishAlong))) / finishSize + 7.0); }
  else if (finishKind < 2.5) {
    grain = ray; vec3 start = normalize(abs(finishAxis.y) > 0.9 ? cross(finishAxis, vec3(1.0, 0.0, 0.0)) : cross(finishAxis, vec3(0.0, 1.0, 0.0)));
    float turn = atan(dot(ray, cross(finishAxis, start)), dot(ray, start));
    finishLine = finishLines(abs(turn) * 0.35 + (turn < 0.0 ? 11.0 : 7.0)) * smoothstep(0.0, 0.06, reach / finishSize);
  } else { grain = ring; finishLine = finishLines((reach + abs(height)) / finishSize + 7.0); }
  finishGrain = normalize(normalMatrix * grain);
  normal = normalize(normal + cross(normal, finishGrain) * finishLine * 0.16);
}`;
const SHINE = `
{
  vec3 toEye = normalize(vViewPosition), lamp = normalize(vec3(-0.35, 0.75, 0.6)), halfway = normalize(toEye + lamp);
  float gain = 1.0;
  if (finishKind > 0.5) {   // light runs along the lines: the bright fan of a sunray dial, the streak of a turned face
    float along = dot(finishGrain, halfway), fan = pow(max(0.0, 1.0 - along * along), 24.0);
    gain = mix(0.72, 1.55, fan) * (1.0 + finishLine * 0.22);
    gain = mix(1.0 + (gain - 1.0) * 0.45, gain, finishStudio);
  } else if (finishStudio > 0.5) {   // a mirror of a plain studio
    vec3 seen = reflect(-toEye, normal);
    gain = 0.5 + 0.95 * smoothstep(0.1, 0.62, seen.y) - 0.3 * smoothstep(0.78, 0.96, seen.y) + 0.45 * smoothstep(0.55, 0.9, -seen.x * 0.8 + seen.z * 0.35);
  }
  outgoingLight *= gain;
}`;

/** The material of a face with a finish. `setStudio(material, false)` hands it to the render mode's real light. */
export function faceFinishMaterial(colour, look) {
  // at the body's own depth (drawn after it, equal passes), not before it: print of 0.02 mm on a dial must still lie on top
  const material = new THREE.MeshPhysicalMaterial({ color: new THREE.Color(colour), side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1 });
  const axis = toScene(look.axis || [0, 0, 1]).normalize();
  const uniforms = { finishCentre: { value: toScene(look.centre || [0, 0, 0]) }, finishAxis: { value: axis },
    finishAlong: { value: look.along ? toScene(look.along).normalize() : new THREE.Vector3(1, 0, 0) },
    finishSize: { value: Math.max(Number(look.size) || 0, 1e-6) }, finishKind: { value: grainKind(look) }, finishStudio: { value: 1 } };
  material.userData.finish = { name: look.finish, uniforms };
  material.onBeforeCompile = shader => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vFinishPos;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvFinishPos = position;');
    shader.fragmentShader = shader.fragmentShader.replace('#include <common>', '#include <common>\n' + HEAD)
      .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\n' + GRAIN)
      .replace('#include <opaque_fragment>', SHINE + '\n#include <opaque_fragment>');
  };
  material.customProgramCacheKey = () => 'mt-face-finish';
  setStudio(material, true);
  return material;
}

/** studio true: the ordinary view (lit as paint, with the shader's own studio); false: real metal, for a scene with a room to mirror. */
export function setStudio(material, studio) {
  const finish = material?.userData?.finish;
  if (!finish) return false;
  finish.uniforms.finishStudio.value = studio ? 1 : 0;
  material.metalness = studio ? 0.1 : 1;
  material.roughness = studio ? 0.5 : ROUGHNESS[finish.name] ?? 0.3;
  return true;
}
