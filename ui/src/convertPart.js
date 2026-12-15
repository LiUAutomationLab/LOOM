import { api } from './model.js';

// Convert to editable MT: rebuild one imported (exact STEP) part as sketches and features, next to the exact one, then open the result.
export const convertible = path => /^User Library\/[^/]+\/stepparts\/[^/]+\.mt$/.test(path || '') && !/\/Fasteners_[^/]*\.mt$/.test(path);

/** The file of a STEP file that was one part: the project's own file, which reads the exact body itself. '' for any other model. */
export const onePartImport = (path, source) => {
  const project = (/^User Library\/([^/]+)\/\1\.mt$/.exec(path || '') || [])[1];
  return project && String(source || '').includes(`body.path = "User Library/${project}/reference/`) ? path : '';
};

export async function convertStepPart(sourcePath) {
  const say = text => window.dispatchEvent(new CustomEvent('mt-hint', { detail: { text } }));
  say('Converting to editable MT: this can take a few minutes, and you can keep working.');
  try {
    const { job } = await api('/api/library/convert/step', { method: 'POST', body: JSON.stringify({ source_path: sourcePath }) });
    for (;;) {
      await new Promise(resolve => setTimeout(resolve, 2500));
      let reply;
      try { reply = await api(`/api/library/import/step/status?job=${job}`); } catch { continue; }
      if (reply.state === 'failed') { say(`Convert failed: ${reply.error}`); return; }
      if (reply.state === 'done') {
        window.dispatchEvent(new CustomEvent('mt-library-changed', { detail: { created_source_path: reply.result.source_path } }));
        setTimeout(() => window.dispatchEvent(new CustomEvent('mt-open-model', { detail: { path: reply.result.source_path } })), 1500);
        say('Converted: the editable version is opening in a new tab. The exact import is unchanged.');
        return;
      }
      say(`${reply.message} (${reply.seconds} s)`);
    }
  } catch (error) { say(`Convert failed: ${error.message}`); }
}
