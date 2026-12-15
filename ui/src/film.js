// Save film (gap audit AS-137): the 3D view recorded while something moves in it, as a video file. Used by the motion study, Simulation > Motion
// and the exploded views. `show(t)` puts the parts where they are at t seconds; the film runs at its own speed, so saving takes as long as it plays.
const KINDS = [['video/mp4;codecs=avc1.42E01E', 'mp4'], ['video/mp4', 'mp4'], ['video/webm;codecs=vp9', 'webm'], ['video/webm', 'webm']];
export const FILM_RATE = 25, LONGEST_FILM = 60, WIDEST = 1920;

// The first kind of video this browser writes: MP4 where it can, as every player opens it.
export const filmKind = (Recorder = globalThis.MediaRecorder) => KINDS.find(([type]) => Recorder?.isTypeSupported?.(type)) || null;
// The picture's size: never wider than full HD, and even numbers, which video needs.
export function filmSize(width, height, most = WIDEST) {
  const scale = Math.min(1, most / width, most / height), even = value => Math.max(2, 2 * Math.round(value * scale / 2));
  return [even(width), even(height)];
}
export const filmTimes = seconds => { const count = Math.max(1, Math.round(seconds * FILM_RATE)); return Array.from({ length: count + 1 }, (_, i) => i * seconds / count); };
export const filmName = (name, ending) => `${String(name || 'film').trim().replace(/[\\/:*?"<>|]+/g, '_') || 'film'}.${ending}`;

const oneFrame = () => new Promise(resolve => { let got = null; window.dispatchEvent(new CustomEvent('mt-view-command', { detail: { action: 'view:motion-frame', capture: canvas => { got = canvas; } } })); resolve(got); });
const until = time => new Promise(resolve => window.setTimeout(resolve, Math.max(0, time - performance.now())));

export async function saveFilm({ name, seconds, show, onProgress }) {
  const kind = filmKind();
  if (!kind) throw new Error('This browser cannot record a film.');
  if (seconds > LONGEST_FILM) throw new Error(`A film is at most ${LONGEST_FILM} s long; this one is ${Math.round(seconds)} s.`);
  show(0);
  const first = await oneFrame();
  if (!first) throw new Error('Open the 3D view to save a film.');
  const picture = document.createElement('canvas'), pen = picture.getContext('2d');
  [picture.width, picture.height] = filmSize(first.width, first.height);
  const stream = picture.captureStream(FILM_RATE), recorder = new MediaRecorder(stream, { mimeType: kind[0], videoBitsPerSecond: 8e6 }), parts = [];
  recorder.ondataavailable = event => { if (event.data.size) parts.push(event.data); };
  const ended = new Promise((resolve, reject) => { recorder.onstop = resolve; recorder.onerror = event => reject(event.error || new Error('The film could not be recorded.')); });
  const draw = async () => { const canvas = await oneFrame(); if (!canvas) throw new Error('The 3D view was closed while the film was saved.'); pen.drawImage(canvas, 0, 0, picture.width, picture.height); };
  try {
    await draw();
    recorder.start();
    const began = performance.now();
    for (const t of filmTimes(seconds)) {
      show(t);
      await until(Math.max(began + t * 1000, performance.now() + 1));      // a panel moves the parts after its own redraw
      await draw();
      onProgress?.(seconds ? t / seconds : 1);
    }
    await until(performance.now() + 400);      // the last picture stays a moment
    recorder.stop();
    await ended;
  } finally {
    if (recorder.state !== 'inactive') recorder.stop();
    stream.getTracks().forEach(track => track.stop());
  }
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob(parts, { type: kind[0].split(';')[0] }));
  link.download = filmName(name, kind[1]);
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(link.href), 10000);
  return link.download;
}
