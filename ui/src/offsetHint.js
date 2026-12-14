// Offset plane: which way a distance goes. The built-in planes have known normals (XZ looks toward -Y, as X x Z), so the panel can say where
// "110 mm" lands before the plane exists, and Flip turns the distance round, as a negative value does.
const NORMALS = { 'Origin.XY': '+Z', 'Origin.XZ': '-Y', 'Origin.YZ': '+X' };
const OPPOSITE = { '+Z': '-Z', '-Z': '+Z', '+Y': '-Y', '-Y': '+Y', '+X': '-X', '-X': '+X' };
const NUMBER = /^\s*(-?)\s*(\d*\.?\d+(?:e[+-]?\d+)?)\s*([a-z]*)\s*$/i;

export function offsetHint(planeText, distanceText) {
  const normal = NORMALS[String(planeText || '').trim().replace(/^Origin\./i, 'Origin.').replace(/^origin\.(\w+)$/i, (_, name) => `Origin.${name.toUpperCase()}`)];
  const parsed = NUMBER.exec(String(distanceText || ''));
  if (!normal) return 'A positive distance moves the plane along the chosen plane’s normal; a negative one moves it the other way. Flip turns it round.';
  if (!parsed) return `A positive distance moves the plane toward ${normal} (the normal of ${planeText.trim()}); a negative one toward ${OPPOSITE[normal]}.`;
  const negative = parsed[1] === '-', unit = parsed[3] ? ` ${parsed[3]}` : '';
  return `${negative ? '-' : ''}${parsed[2]}${unit} moves the plane toward ${negative ? OPPOSITE[normal] : normal}. Flip turns it round.`;
}

export function flipSign(text) {
  const value = String(text ?? '').trim();
  if (!value) return '-';
  if (value.startsWith('-(') && value.endsWith(')')) return value.slice(2, -1);
  if (value.startsWith('-')) return value.slice(1).trim();
  return NUMBER.test(value) || /^[\w.]+$/.test(value) ? `-${value}` : `-(${value})`;
}
