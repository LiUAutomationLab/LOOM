import React, { useState } from 'react';

// A number box for a value that follows while it is typed. The box keeps the typed text until Enter or leaving it, and gives on every number on the
// way: "-" and "12." are not numbers yet, and writing the old value back over them lost the sign and the decimals (-60 became 60). Left empty or
// unreadable, it shows the last value again. The owner holds the value to its limits; min, max and step are the browser's, for the arrows.
//
// A comma is a decimal sign, never a thousands separator: "12,5" is 12.5 in any browser language, and "1,234.5" is not taken at all.

const insert = text => window.document.execCommand('insertText', false, text);      // as typed: over the selection, and undo still works

/** Pasted text as this box reads it: a decimal comma as a point and a typographic minus as "-"; null when its commas cannot be read. */
export function pastedNumber(text) {
  const plain = String(text).trim().replace(/\u2212/g, '-');
  if (!plain.includes(',')) return plain;
  return /^[+-]?\d*,\d*$/.test(plain) ? plain.replace(',', '.') : null;
}

export default function NumberInput({ value, onNumber, ...input }) {
  const [typed, setTyped] = useState(null);
  const settle = () => setTyped(null);
  return <input {...input} type="number" value={typed ?? value} onBlur={settle}
    onChange={event => { const text = event.target.value; setTyped(text); if (text !== '' && Number.isFinite(Number(text))) onNumber(Number(text)); }}
    onKeyDown={event => {
      if (event.key === 'Enter') settle();
      else if (event.key === ',' && !event.ctrlKey && !event.metaKey && !event.altKey) { event.preventDefault(); insert('.'); }
    }}
    onPaste={event => {
      const text = event.clipboardData.getData('text'), read = pastedNumber(text);
      if (read !== text) { event.preventDefault(); if (read !== null) insert(read); }
    }} />;
}
