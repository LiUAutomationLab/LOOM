// Display the actual checkpoint files; no MT evaluation or modelling occurs here.
for (const block of document.querySelectorAll('pre[data-source]')) {
  try {
    const response = await fetch(block.dataset.source);
    if (!response.ok) throw new Error('Source unavailable');
    block.textContent = await response.text();
  } catch {
    block.dataset.unavailable = 'true';
    block.textContent = 'Open this handout through http://127.0.0.1:3031/tutorials/loom-wing/ to load the checkpoint source, or use the download link.';
  }
}
for (const block of document.querySelectorAll('pre')) {
  if (block.dataset.unavailable) continue;
  const button = document.createElement('button'); button.type = 'button'; button.textContent = block.classList.contains('prompt') ? 'Copy prompt' : 'Copy code';
  button.addEventListener('click', async () => {
    try { await navigator.clipboard.writeText(block.textContent); button.textContent = 'Copied'; }
    catch { button.textContent = 'Select and copy the text'; }
  });
  block.before(button);
}
