// Review > View > Light > Aim at face: pick a face and the key light moves to give it a highlight (KeyShot's "set highlight").
// The window says where the eye is (mt-view-eye); the light goes where a mirror-like face would show it (lighting.js aimAtFace).
import { aimAtFace } from './lighting.js';
import { getValues, setValues } from './settings.js';
import { notify } from './hints.js';

const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));
let stop = null;

export function startLightAim() {
  stop?.();
  notify('Click a face of the model: the key light moves to give it a highlight. Esc cancels.');
  fire('mt-pick-points', { active: true });
  const done = () => { window.removeEventListener('mt-point-picked', picked); window.removeEventListener('keydown', key, true); fire('mt-pick-points', { active: false }); stop = null; };
  const key = event => { if (event.key === 'Escape') done(); };
  const picked = event => {
    const detail = event.detail || {};
    if (detail.kind !== 'face' || !Array.isArray(detail.direction)) return;
    done();
    let eye = null;
    fire('mt-view-eye', { reply: direction => { eye = direction; } });
    const change = aimAtFace(detail.direction, eye || detail.direction);
    if (change) { setValues({ ...getValues(), ...change }); notify(`The key light now comes from ${change['lighting.azimuth']}° up ${change['lighting.elevation']}°.`); }
  };
  window.addEventListener('mt-point-picked', picked); window.addEventListener('keydown', key, true);
  stop = done;
}
