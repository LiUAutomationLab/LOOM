// Files a person can add to a Chat message: pictures go to the model with the message; a STEP file is imported and rebuilt by the Studio.
export const ACCEPT = '.png,.jpg,.jpeg,.webp,.pdf,.step,.stp';
export const MAX_IMAGES = 3;
const LONG_SIDE = 2000;

export const kindOf = file => /\.(step|stp)$/i.test(file.name || '') ? 'step' : /\.pdf$/i.test(file.name || '') || file.type === 'application/pdf' ? 'pdf'
  : /^image\/(png|jpe?g|webp)$/i.test(file.type || '') ? 'image' : '';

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
