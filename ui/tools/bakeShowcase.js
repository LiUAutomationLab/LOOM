// Paste into the browser console of the running app, with ui/tools/showcase_receiver.py running.
// It opens each model in SHOW from the Start screen, steps the History bar through every step, and for the steps named in
// `labels` captures a clean picture (no grid, axes or shadow) cropped to the model's outline at a fixed shape, then sends it to
// the receiver, which writes it into ui/public. A card picture is baked too. The code shown in the hero is added afterwards by
// ui/tools/showcase_code.py, which reads the .mt source. See README.md in this folder.
(async () => {
  const SHOW = {   // the models whose build is played in the hero: path -> { title, labels (History steps to show, in order) }
    'User Library/Bicycle/Bicycle.mt': { title: 'Bicycle', labels: ['frame', 'cockpit', 'saddle', 'brakes', 'accessories', 'frontWheel', 'chain'] },
    // film: true bakes the real triangles of every step (showcase/<Model>-film.json) for the 3D film, instead of pictures
    'User Library/IPhone18Pro/IPhone18Pro.mt': { title: 'iPhone 18 Pro', film: true },
  };
  const ZOOM = 0.62, FRAME_ASPECT = 1.7, CARD_ASPECT = 1.6, RECEIVER = 'http://127.0.0.1:3091';
  const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
  const visible = selector => [...document.querySelectorAll(selector)].find(element => element.offsetParent !== null);
  const post = (dir, name, body, kind) => fetch(`${RECEIVER}/save?dir=${dir}&name=${name}${kind ? '&kind=' + kind : ''}`, { method: 'POST', body }).then(reply => reply.status);
  const capture = (aspect, width) => new Promise(done => window.dispatchEvent(new CustomEvent('mt-view-command', { detail: { action: 'capture', zoom: ZOOM, aspect, margin: 1.2, width, done } })));
  const exportScene = geometry => new Promise(done => window.dispatchEvent(new CustomEvent('mt-view-command', { detail: { action: 'export', geometry, done } })));
  const setStep = value => { const slider = visible('.history-slider'); Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(slider, String(value)); slider.dispatchEvent(new Event('input', { bubbles: true })); };
  const goStart = async () => {
    for (let attempt = 0; attempt < 3; attempt++) {
      [...document.querySelectorAll('button')].find(button => (button.getAttribute('aria-label') || button.title) === 'Start')?.click();
      await sleep(1500);
      if (document.querySelector('.start-card')) return true;
    }
    return false;
  };
  const open = async path => {
    if (!(await goStart())) throw new Error('the Start screen did not open');
    const card = [...document.querySelectorAll('.start-card')].find(row => row.title === path);
    if (!card) throw new Error('no sample card for ' + path);
    card.click();
    await sleep(800);
    [...document.querySelectorAll('.lens-switch button')].find(button => /^3D$/.test(button.textContent.trim()))?.click();   // the History bar lives in the 3D view
    for (let i = 0; i < 90; i++) {
      await sleep(1000);
      const canvas = visible('.three-scene canvas');
      if (visible('.history-slider') && canvas && canvas.width > 10 && document.body.textContent.includes(path)) break;
    }
    for (let i = 0; i < 150 && Number(visible('.history-slider')?.max || 0) < 2; i++) await sleep(1000);   // a big model lists its steps only once it has been evaluated
    await sleep(3500);
  };
  const log = window.__bakeLog = [], index = window.__index = [];
  window.__bakeDone = false;
  const only = window.__bakeOnly;   // optional: re-bake just these paths, e.g. window.__bakeOnly = ['User Library/Bicycle/Bicycle.mt']
  for (const [path, { title, labels, film }] of Object.entries(SHOW).filter(([path]) => !only || only.includes(path))) {
    const id = path.split('/').pop().replace(/\.mt$/, '').replace(/[^A-Za-z0-9_-]/g, '');
    try {
      await open(path);
      const total = Number(visible('.history-slider')?.max || 0), found = {};
      setStep(total); await sleep(1800);
      await capture(FRAME_ASPECT, 320);   // a throwaway picture: it makes the capture remember the whole model's box, so every step is framed alike
      if (film) {
        const all = await exportScene(true), byId = Object.fromEntries(all.map(row => [row.id, row])), seen = new Set(), steps = [];
        for (let at = 1; at <= total; at++) {
          setStep(at); await sleep(800);
          const label = (visible('.history-readout span')?.textContent || '').replace(/\s·\s\d+\sitems?$/, '');
          const fresh = (await exportScene(false)).map(row => row.id).filter(id => !seen.has(id));
          fresh.forEach(id => seen.add(id));
          steps.push({ label, meshes: fresh.map(id => ({ color: byId[id].color, positions: byId[id].positions, indices: byId[id].indices })) });
        }
        log.push(`${id} film ${await post('showcase', `${id}-film`, JSON.stringify({ title, steps }), 'json')} ${steps.length} steps`);
        index.push({ id, title, path, film: `showcase/${id}-film.json`, frames: steps.map(step => ({ src: '', label: step.label })) });
      }
      for (let at = 1; !film && at <= total; at++) {
        setStep(at); await sleep(total > 40 ? 1800 : 1100);
        const label = (visible('.history-readout span')?.textContent || '').replace(/\s·\s\d+\sitems?$/, '');
        if (!labels.includes(label) || found[label]) continue;
        const url = await capture(FRAME_ASPECT, 1280);
        if (!url || url.length < 5000) { log.push(`${id} ${label} blank`); continue; }
        const n = labels.indexOf(label);
        log.push(`${id} ${label} ${await post('showcase', `${id}-${n}`, url)}`);
        found[label] = { src: `showcase/${id}-${n}.jpg`, label };
      }
      const frames = (labels || []).filter(label => found[label]).map(label => found[label]);
      if (!film && frames.length > 1) index.push({ id, title, path, frames });
      setStep(total); await sleep(1500);
      const poster = await capture(CARD_ASPECT, 960);
      log.push(poster && poster.length > 5000 ? `${id} poster ${await post('thumbs', id, poster)}` : `${id} poster blank`);
    } catch (error) { log.push(`${id} ERROR ${error.message}`); }
  }
  const known = await fetch('showcase/index.json').then(reply => reply.json()).catch(() => ({ models: [] }));   // models not re-baked keep their entries
  const kept = (known.models || []).filter(model => !index.some(row => row.id === model.id) && Object.keys(SHOW).includes(model.path));
  await post('showcase', 'index', JSON.stringify({ plate: known.plate === true, models: [...kept, ...index] }, null, 1), 'json');   // plate: true would put the drawn Standoff demo back into the rotation
  window.__bakeDone = true;
})();
