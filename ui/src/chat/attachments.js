// Files a person can add to a Chat message: pictures go to the model with the message; a STEP file is imported and rebuilt by the Studio.
export const ACCEPT = '.png,.jpg,.jpeg,.webp,.pdf,.step,.stp';
export const MAX_IMAGES = 3;
const LONG_SIDE = 2000;

export const kindOf = file => /\.(step|stp)$/i.test(file.name || '') ? 'step' : /\.pdf$/i.test(file.name || '') || file.type === 'application/pdf' ? 'pdf'
  : /^image\/(png|jpe?g|webp)$/i.test(file.type || '') ? 'image' : '';

/** A name no file in the box has: every pasted picture is called image.png, so the second is image 2.png. */
function freeName(name, files) {
  const [, stem, end] = /^(.*?)(\.\w+)?$/s.exec(name);
  let number = 2, free = name;
  while (files.some(item => item.name === free)) free = `${stem} ${number++}${end || ''}`;
  return free;
}

/** The box's files with `rows` added. The same picture again, or a STEP file of the same name, takes the place of the one there; another
 *  picture of the same name is kept beside it under a name of its own (until 2026-12-13 a second pasted picture replaced the first).
 *  Pictures beyond `max` are not added: { files, dropped } names them, so the panel can say so instead of one disappearing when the
 *  message is sent (audit CU-011). */
export function addRows(current = [], rows = [], max = MAX_IMAGES) {
  let files = current;
  const dropped = [];
  for (const row of rows) {
    files = files.filter(item => item.kind === 'image' && row.kind === 'image' ? item.url !== row.url : item.name !== row.name);
    if (row.kind === 'image' && files.filter(item => item.kind === 'image').length >= max) dropped.push(row.name);
    else files = [...files, { ...row, name: freeName(row.name, files) }];
  }
  return { files, dropped };
}

export const droppedText = dropped => `Only ${MAX_IMAGES} pictures go with one message: ${dropped.join(', ')} ${dropped.length === 1 ? 'was' : 'were'} not added.`;

/** The line under an answer that also looked at pictures of earlier messages (the server's `earlier_pictures`), or ''. */
export function earlierPictures(turn) {
  const { used = 0, left_out: left = 0, unseen = 0 } = turn.earlier_pictures || {}, many = (n, word) => `${n} ${word}picture${n === 1 ? '' : 's'}`;
  if (unseen) return `This model cannot see the ${unseen === 1 ? 'picture' : 'pictures'} sent earlier. It answered from the words only.`;
  return [used ? `Also looked at ${many(used, 'earlier ')}.` : '', left ? `${many(left, 'older ')} ${left === 1 ? 'was' : 'were'} left out to keep the message small. Attach ${left === 1 ? 'it' : 'one'} again to ask about it.` : ''].filter(Boolean).join(' ');
}

/** A file's bytes as a data URL (a PDF goes to the Studio, which sends back its pages as pictures). */
export const fileData = file => new Promise((resolve, reject) => {
  const reader = new FileReader();
  reader.onload = () => resolve(reader.result);
  reader.onerror = () => reject(reader.error);
  reader.readAsDataURL(file);
});

/** A picture as a JPEG data URL no larger than the model can use (a phone photo is 8 MB; the request must stay small). */
export async function pictureData(file) {
  const bitmap = await createImageBitmap(file);
  const scale = Math.min(1, LONG_SIDE / Math.max(bitmap.width, bitmap.height));
  const canvas = document.createElement('canvas');
  canvas.width = Math.round(bitmap.width * scale); canvas.height = Math.round(bitmap.height * scale);
  const context = canvas.getContext('2d');
  context.fillStyle = '#fff'; context.fillRect(0, 0, canvas.width, canvas.height);   // a see-through drawing is read on white
  context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  bitmap.close?.();
  return canvas.toDataURL('image/jpeg', 0.9);
}
