import { framePoses } from './motionViewport.js';

// The study's film (FilmButton): its frames one after the other, 0.15 s each as in the GIF, faster when that would pass a minute.
export const studyFrameAt = (study, t) => Math.min(study.frames.length - 1, Math.floor(t / Math.min(60, study.frames.length * 0.15) * study.frames.length));

export async function saveStudyGif(study, name, restorePose) {
  const { GIFEncoder, quantize, applyPalette } = await import('gifenc');
  const gif = GIFEncoder();
  const frame = document.createElement('canvas');
  const ctx = frame.getContext('2d', { willReadFrequently: true });
  const pose = poses => window.dispatchEvent(new CustomEvent('mt-body-pose', { detail: { poses } }));
  try {
    for (const row of study.frames) {
      pose(framePoses(row));
      let captured = false;
      window.dispatchEvent(new CustomEvent('mt-view-command', { detail: { action: 'view:motion-frame', capture(canvas) {
        const scale = Math.min(1, 640 / canvas.width, 480 / canvas.height);
        frame.width = Math.max(1, Math.round(canvas.width * scale));
        frame.height = Math.max(1, Math.round(canvas.height * scale));
        ctx.drawImage(canvas, 0, 0, frame.width, frame.height);
        captured = true;
      } } }));
      if (!captured) throw new Error('Open the 3D view to export the motion study');
      const { data } = ctx.getImageData(0, 0, frame.width, frame.height);
      const palette = quantize(data, 256);
      gif.writeFrame(applyPalette(data, palette), frame.width, frame.height, { palette, delay: 150 });
      await new Promise(resolve => requestAnimationFrame(resolve));
    }
    gif.finish();
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([gif.bytes()], { type: 'image/gif' }));
    link.download = (name.trim() || study.parameter) + '.gif';
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 10000);
  } finally {
    pose(restorePose);
  }
}
