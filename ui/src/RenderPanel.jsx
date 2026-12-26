import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Aperture, Camera, ChevronDown, ChevronRight, Crosshair, FolderOpen, Images, Plus, RefreshCw, Trash2, X } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import NumberInput from './NumberInput.jsx';
import { DEFAULT_RENDER, RENDER_BACKGROUNDS, RENDER_LOOKS, RENDER_SAMPLES, RENDER_SIZES, RENDER_TONES } from './renderStudio.js';
import { api } from './model.js';
import { useSettings } from './useSettings.js';
import { PRESETS as LIGHT_PRESETS, lightValues as lightOf, presetSettings } from './lighting.js';
import { setValues, getValues } from './settings.js';
import { TURNTABLE_COUNTS, turntableShots } from './turntable.js';
import './renderStudio.css';

const STORE = 'mt-render-settings';
const load = () => { try { return { ...DEFAULT_RENDER, ...(JSON.parse(localStorage.getItem(STORE) || '{}') || {}), highlight: [] }; } catch { return { ...DEFAULT_RENDER }; } };
const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));
// What a shot keeps of the panel's settings (not the HDR image, which is a file on this computer only)
export const SHOT_SETTINGS = ['look', 'tone', 'highlight', 'background', 'environment', 'hdrRotation', 'exposure', 'shadows', 'edges', 'denoise', 'bounces', 'size', 'width', 'height', 'samples', 'format'];
const ask = (what, extra = {}) => new Promise(resolve => { let answered = false;
  fire('mt-render-query', { what, ...extra, reply: info => { answered = true; resolve(info); } });
  window.setTimeout(() => { if (!answered) resolve(null); }, 300); });
const renderOnce = (settings, progress, cancelled) => new Promise((resolve, reject) => fire('mt-render-save', { settings, progress, cancelled,
  done: (result, error) => (error || !result?.url ? reject(error || new Error('no picture')) : resolve(result)) }));
const nextId = shots => `shot${Math.max(0, ...shots.map(shot => Number(/^shot(\d+)$/.exec(shot.id)?.[1]) || 0)) + 1}`;
const imageUrl = image => `/api/presentations/image?${new URLSearchParams({ path: image.path, v: String(image.modified) })}`;

// View > Render: the render mode's panel over the 3D view (renderStudio.js does the drawing). While it is open the view shows the
// chosen look (photo-real, X-ray, Highlight or Flat); Render & Save accumulates the chosen number of samples at the chosen size and
// downloads the picture. Shots keep a look and a camera together in the project (Presentations/<Model>.shots.json), so the
// same pictures can be rendered again, into the project's Presentations folder, after the model changes.
export default function RenderPanel({ active = true, path = '' }) {
  const [open, setOpen] = useState(false), [settings, setSettings] = useState(load), [progress, setProgress] = useState(null), [message, setMessage] = useState('');
  const [hdr, setHdr] = useState(null), [angle, setAngle] = useState({ azimuth: 35, elevation: 25 });
  const [turns, setTurns] = useState(24), [list, setList] = useState(null), [shotsOpen, setShotsOpen] = useState(true), [rendering, setRendering] = useState('');
  const cancel = useRef(false), openNow = useRef(false), values = useSettings(), light = lightOf(values), lightKey = JSON.stringify(light);
  openNow.current = open;
  useEffect(() => {
    const onCommand = event => { if (active && event.detail?.action === 'view:studio-render') { setOpen(true); setMessage(''); } };
    window.addEventListener('mt-view-command', onCommand);
    return () => window.removeEventListener('mt-view-command', onCommand);
  }, [active]);
  useEffect(() => { try { localStorage.setItem(STORE, JSON.stringify({ ...settings, highlight: [] })); } catch { /* not remembered */ } }, [settings]);
  useEffect(() => { if (open && active) fire('mt-render-studio', { on: true, settings: { ...settings, hdr, light: JSON.parse(lightKey) } }); }, [open, active, settings, hdr, lightKey]);   // the light follows Review > View > Light at once
  useEffect(() => () => hdr?.texture.dispose(), [hdr]);
  useEffect(() => { if (!active && openNow.current) { fire('mt-render-studio', { on: false }); setOpen(false); } }, [active]);
  useEffect(() => () => { if (openNow.current) fire('mt-render-studio', { on: false }); }, []);
  const refreshList = useCallback(() => {
    if (!path.startsWith('User Library/')) { setList(null); return Promise.resolve(); }
    return api(`/api/presentations/list?${new URLSearchParams({ model: path })}`).then(reply => setList((reply.presentations || []).find(row => row.model === path) || { path: '', shots: [], images: {} }))
      .catch(() => setList({ path: '', shots: [], images: {} }));
  }, [path]);
  useEffect(() => { if (open) { refreshList(); ask('view').then(info => { if (info) setAngle({ azimuth: info.camera.azimuth, elevation: info.camera.elevation }); }); } }, [open, refreshList]);
  if (!open || !active) return null;
  const set = change => setSettings(old => ({ ...old, ...change }));
  const close = () => { cancel.current = true; fire('mt-render-studio', { on: false }); setOpen(false); setProgress(null); };
  const save = () => {
    cancel.current = false; setMessage(''); setProgress([0, settings.samples]);
    renderOnce({ ...settings, light }, (done, total) => setProgress([done, total]), () => cancel.current).then(result => {
      const link = document.createElement('a');
      link.href = result.url; link.download = `${(path || 'model').split('/').pop().replace(/\.mt$/, '')}_render_${result.width}x${result.height}.${settings.format}`;
      document.body.appendChild(link); link.click(); link.remove();
      if (result.url.startsWith('blob:')) setTimeout(() => URL.revokeObjectURL(result.url), 60000);
      setMessage(`Saved ${result.width} × ${result.height} px, ${result.samples} samples.`);
    }).catch(error => setMessage(error?.message === 'Render cancelled' ? 'Render cancelled.' : `The render failed: ${error?.message || 'no picture'}`))
      .finally(() => setProgress(null));
  };
  const busy = Boolean(progress);
  const loadEnvironment = async file => {
    if (!file) return;
    const url = URL.createObjectURL(file);
    try {
      const { HDRLoader } = await import('three/examples/jsm/loaders/HDRLoader.js');
      const texture = await new HDRLoader().loadAsync(url);
      setHdr({ texture, name: file.name }); setMessage('');
    } catch { setMessage('Could not read this Radiance HDR image.'); }
    finally { URL.revokeObjectURL(url); }
  };
  const useSelection = async () => {
    const info = await ask('view');
    const ids = info?.selected || [];
    set({ highlight: ids });
    setMessage(ids.length ? `${ids.length} bod${ids.length === 1 ? 'y' : 'ies'} highlighted.` : 'Select bodies in the view first, then press Use selection.');
  };
  const turn = async () => { const info = await ask('turn', angle); if (info) setAngle({ azimuth: info.camera.azimuth, elevation: info.camera.elevation }); };
  // Shots: kept in the project at once, so a crash or a reload loses nothing
  const storeShots = async shots => {
    const reply = await api('/api/presentations/save', { method: 'POST', body: JSON.stringify({ model: path, path: list?.path || '', shots, expected_hash: list?.content_hash || '' }) });
    setList(reply); return reply;
  };
  const shotFromView = async (base = {}) => {
    const info = await ask('view');
    if (!info) throw new Error('The 3D view is not ready');
    const kept = Object.fromEntries(SHOT_SETTINGS.map(key => [key, settings[key]]));
    if (kept.format === 'exr') kept.format = 'png';   // shots are for slides: PNG or JPEG
    return { ...base, ...kept, light, camera: info.camera };
  };
  const act = async (label, work) => { setMessage(''); try { await work(); } catch (error) { setMessage(`${label}: ${error?.message || error}`); } };
  const addShot = () => act('Could not add the shot', async () => {
    const shots = list?.shots || [], id = nextId(shots);
    await storeShots([...shots, await shotFromView({ id, name: `Shot ${shots.length + 1}` })]);
    setMessage('Shot added: this look and this camera.');
  });
  const updateShot = shot => act('Could not update the shot', async () => {
    const fresh = await shotFromView({ id: shot.id, name: shot.name });
    await storeShots(list.shots.map(item => (item.id === shot.id ? fresh : item)));
    setMessage(`${shot.name} now uses this look and this camera.`);
  });
  const renameShot = (shot, name) => setList(old => ({ ...old, shots: old.shots.map(item => (item.id === shot.id ? { ...item, name } : item)) }));
  const deleteShot = shot => act('Could not delete the shot', () => storeShots(list.shots.filter(item => item.id !== shot.id)));
  const goTo = shot => act('Could not go to the shot', async () => {
    set(Object.fromEntries(SHOT_SETTINGS.filter(key => key in shot).map(key => [key, shot[key]])));
    if (shot.light) setValues({ ...getValues(), ...lightOf(shot.light) });   // the shot's light comes back too
    if (shot.camera) await ask('place', { camera: shot.camera });
  });
  const renderShots = shots => act('The render failed', async () => {
    cancel.current = false;
    for (const [index, shot] of shots.entries()) {
      if (cancel.current) { setMessage('Render cancelled.'); break; }
      setRendering(shot.id);
      const wanted = { ...settings, ...Object.fromEntries(SHOT_SETTINGS.filter(key => key in shot).map(key => [key, shot[key]])), camera: shot.camera || null, hdr, light: shot.light ? lightOf(shot.light) : light };
      if (wanted.format === 'exr') wanted.format = 'png';
      setProgress([0, wanted.samples]);
      const result = await renderOnce(wanted, (done, total) => setProgress([done, total]), () => cancel.current);
      await api('/api/presentations/image', { method: 'POST', body: JSON.stringify({ path: list.path, shot: shot.id, data: result.url, format: wanted.format }) });
      setMessage(`Rendered ${index + 1} of ${shots.length}: ${shot.name} (${result.width} × ${result.height}).`);
    }
    await refreshList();
  }).finally(() => { setRendering(''); setProgress(null); });
  const makeTurntable = () => act('The turntable failed', async () => {   // N shots round the model, from the view as it is, then each is rendered (LGT-013)
    const shots = list?.shots || [], base = await shotFromView({}), made = turntableShots(base, turns, 1, shots);
    if (shots.length + made.length > 200) throw new Error('A project keeps at most 200 shots: delete some first');
    const reply = await storeShots([...shots, ...made]);
    setMessage(`Turntable: ${made.length} shots added. Rendering them now.`);
    await renderShots((reply.shots || []).filter(shot => made.some(item => item.id === shot.id)));
  });
  const reveal = () => act('Could not open the folder', () => api('/api/presentations/reveal', { method: 'POST', body: JSON.stringify({ path: list.path }) }));
  const shots = list?.shots || [], slide = settings.look && settings.look !== 'realistic';
  return <div className="render-panel" role="dialog" aria-label="Render">
    <div className="render-panel-head"><Aperture size={15} /><b>Render</b><button type="button" className="icon-button" title="Close the render mode" aria-label="Close the render mode" onClick={close}><X size={14} /></button></div>
    <label><span>Look</span><select aria-label="Look" value={settings.look || 'realistic'} disabled={busy} onChange={event => set({ look: event.target.value })}>
      {RENDER_LOOKS.map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></label>
    {(settings.look === 'flat' || settings.look === 'highlight') && <label><span>{settings.look === 'flat' ? 'Tone' : 'Faded in'}</span><select aria-label="Tone" value={settings.tone || 'teal'} disabled={busy} onChange={event => set({ tone: event.target.value })}>
      {RENDER_TONES.map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></label>}
    {settings.look === 'highlight' && <div className="render-row"><small>{(settings.highlight || []).length} highlighted</small>
      <button type="button" className="button" disabled={busy} title="Highlight the bodies selected in the view; every other body is faded" onClick={useSelection}><Crosshair size={13} />Use selection</button></div>}
    <label><span>Light</span><select aria-label="Light" value={light['lighting.preset']} disabled={busy} title="The light of the 3D view and the render: the same as Review > View > Light. Exact values: Preferences > Lighting."
      onChange={event => { const chosen = presetSettings(event.target.value); if (chosen) setValues({ ...getValues(), ...chosen }); }}>
      {Object.entries(LIGHT_PRESETS).map(([id, preset]) => <option key={id} value={id}>{preset.label}</option>)}
      {light['lighting.preset'] === 'custom' && <option value="custom">Custom ({Math.round(light['lighting.azimuth'])}°, {Math.round(light['lighting.elevation'])}° up)</option>}</select></label>
    <label><span>Background</span><select value={settings.background} disabled={busy} onChange={event => set({ background: event.target.value })}>
      {RENDER_BACKGROUNDS.map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select>{slide && settings.background !== 'transparent' && <InfoTip about="the background">For a slide, a Transparent background lets the picture sit on any colour.</InfoTip>}</label>
    <div className="render-angle"><span>Angle</span>
      <NumberInput step="5" aria-label="Azimuth in degrees" title="Azimuth: turns around the model, in degrees" value={angle.azimuth} disabled={busy} onNumber={azimuth => setAngle(old => ({ ...old, azimuth }))} />
      <NumberInput step="5" min="-89" max="89" aria-label="Elevation in degrees" title="Elevation: looks down from above, in degrees" value={angle.elevation} disabled={busy} onNumber={elevation => setAngle(old => ({ ...old, elevation }))} />
      <button type="button" className="button" disabled={busy} title="Turn the view to this azimuth and elevation, keeping the distance" onClick={turn}>Turn</button></div>
    <label><span>Environment</span><input type="range" min="0" max="3" step="0.05" value={settings.environment} disabled={busy} onChange={event => set({ environment: Number(event.target.value) })} /><small>{Number(settings.environment).toFixed(2)}</small></label>
    <label><span>Turn environment</span><input type="range" aria-label="Turn environment" min="0" max="360" step="5" value={settings.hdrRotation || 0} disabled={busy} onChange={event => set({ hdrRotation: Number(event.target.value) })} /><small>{Number(settings.hdrRotation || 0).toFixed(0)}°</small></label>
    <label><span>HDR image</span><input type="file" accept=".hdr" disabled={busy} onChange={event => { loadEnvironment(event.target.files[0]); event.target.value = ''; }} /></label>
    {hdr && <button type="button" disabled={busy} onClick={() => setHdr(null)}>Remove {hdr.name}</button>}
    <label><span>Exposure</span><input type="range" min="0.2" max="3" step="0.05" value={settings.exposure} disabled={busy} onChange={event => set({ exposure: Number(event.target.value) })} /><small>{Number(settings.exposure).toFixed(2)}</small></label>
    <label className="render-check"><input type="checkbox" checked={settings.shadows} disabled={busy} onChange={event => set({ shadows: event.target.checked })} /><span>Soft shadows on the ground</span></label>
    {!slide && <label className="render-check"><input type="checkbox" checked={settings.edges} disabled={busy} onChange={event => set({ edges: event.target.checked })} /><span>Draw edges</span></label>}
    <label className="render-check"><input type="checkbox" checked={Boolean(settings.guides)} disabled={busy} onChange={event => set({ guides: event.target.checked })} /><span>Frame guides</span></label>
    <label className="render-check"><input type="checkbox" checked={Boolean(settings.denoise)} disabled={busy} onChange={event => set({ denoise: event.target.checked })} /><span>Denoise</span></label>
    <label><span>Light bounces</span><select aria-label="Light bounces" value={settings.bounces || 0} disabled={busy} onChange={event => set({ bounces: Number(event.target.value) })}>
      {[0, 1, 2, 3, 4].map(count => <option key={count} value={count}>{count}</option>)}</select></label>
    <label><span>Size</span><select value={settings.size} disabled={busy} onChange={event => set({ size: event.target.value })}>
      {RENDER_SIZES.map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></label>
    {settings.size === 'custom' && <div className="render-custom"><input type="number" min="16" max="8192" aria-label="Width in pixels" value={settings.width} disabled={busy} onChange={event => set({ width: Number(event.target.value) })} />
      <span>×</span><input type="number" min="16" max="8192" aria-label="Height in pixels" value={settings.height} disabled={busy} onChange={event => set({ height: Number(event.target.value) })} /><small>px</small></div>}
    <label><span>Samples</span><select value={settings.samples} disabled={busy} onChange={event => set({ samples: Number(event.target.value) })}>
      {RENDER_SAMPLES.map(count => <option key={count} value={count}>{count}{count === 64 ? ' (good)' : count >= 256 ? ' (best, slow)' : count <= 16 ? ' (draft)' : ''}</option>)}</select></label>
    <label><span>File format</span><select value={settings.format} disabled={busy} onChange={event => set({ format: event.target.value })}>
      <option value="png">PNG</option><option value="jpg">JPEG</option><option value="exr">OpenEXR (linear HDR)</option></select></label>
    {busy && <div className="render-progress" role="progressbar" aria-valuemin={0} aria-valuemax={progress[1]} aria-valuenow={progress[0]}><i style={{ width: `${100 * progress[0] / Math.max(progress[1], 1)}%` }} /><small>{rendering ? `${shots.find(shot => shot.id === rendering)?.name || ''}: ` : ''}{progress[0]} / {progress[1]} samples</small></div>}
    {message && <p className="render-message" role="status">{message}</p>}
    <div className="render-actions">
      <button type="button" className="button" title="The view exactly as it is, as a PNG at the canvas size" disabled={busy} onClick={() => fire('mt-view-command', { action: 'view:render' })}><Camera size={13} />Quick PNG</button>
      {busy ? <button type="button" className="button" onClick={() => { cancel.current = true; }}>Cancel</button>
        : <button type="button" className="button primary" onClick={save}>Render &amp; Save</button>}
    </div>
    {list && <section className="render-shots" aria-label="Shots">
      <button type="button" className="render-shots-head" aria-expanded={shotsOpen} onClick={() => setShotsOpen(value => !value)}>
        {shotsOpen ? <ChevronDown size={13} /> : <ChevronRight size={13} />}<Images size={13} /><b>Shots</b><small>{shots.length}</small></button>
      {shotsOpen && <>
        <p className="render-hint">Keeps this look and camera. <InfoTip about="shots">A shot is kept in the project, so its picture can be made again after the model changes. Pictures go to the project's Presentations folder, ready for a slide.</InfoTip></p>
        <ul>{shots.map(shot => { const image = list.images?.[shot.id];
          return <li key={shot.id} className={rendering === shot.id ? 'busy' : ''}>
            <button type="button" className="render-thumb" title="Go to this shot: its look and its camera" disabled={busy} onClick={() => goTo(shot)}>{image ? <img src={imageUrl(image)} alt="" /> : <Camera size={14} />}</button>
            <input aria-label="Shot name" value={shot.name} disabled={busy} onChange={event => renameShot(shot, event.target.value)} onBlur={() => act('Could not rename the shot', () => storeShots(list.shots))} />
            <small>{RENDER_LOOKS.find(([id]) => id === (shot.look || 'realistic'))?.[1]}</small>
            <button type="button" className="icon-button" title="Use the look and camera you have now for this shot" aria-label={`Update ${shot.name}`} disabled={busy} onClick={() => updateShot(shot)}><RefreshCw size={13} /></button>
            <button type="button" className="icon-button" title="Render this shot into the Presentations folder" aria-label={`Render ${shot.name}`} disabled={busy} onClick={() => renderShots([shot])}><Aperture size={13} /></button>
            <button type="button" className="icon-button" title="Delete this shot (its picture stays in the folder)" aria-label={`Delete ${shot.name}`} disabled={busy} onClick={() => deleteShot(shot)}><Trash2 size={13} /></button>
          </li>; })}</ul>
        {!shots.length && <p className="render-hint">No shots yet. Set a look and turn the view, then Add shot.</p>}
        <div className="render-actions">
          {list.path && <button type="button" className="button" title="Open the folder with the rendered pictures" disabled={busy} onClick={reveal}><FolderOpen size={13} />Folder</button>}
          {shots.length > 0 && <button type="button" className="button" title="Render every shot again into the Presentations folder" disabled={busy} onClick={() => renderShots(shots)}>Render all</button>}
          <select aria-label="Turntable frames" value={turns} disabled={busy} onChange={event => setTurns(Number(event.target.value))}>{TURNTABLE_COUNTS.map(n => <option key={n} value={n}>{n} frames</option>)}</select>
          <button type="button" className="button" title="Turn the camera once round the model: one shot for each frame, rendered into the Presentations folder" disabled={busy} onClick={makeTurntable}>Turntable</button>
          <button type="button" className="button primary" title="Keep this look and this camera as a shot" disabled={busy} onClick={addShot}><Plus size={13} />Add shot</button>
        </div>
      </>}
    </section>}
  </div>;
}
