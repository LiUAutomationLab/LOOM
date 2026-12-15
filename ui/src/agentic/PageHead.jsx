import React, { createContext, useContext, useState } from 'react';
import { createPortal } from 'react-dom';
import InfoTip from '../InfoTip.jsx';

// The one header of every Agentic page: icon and title, one short line, and the page's own actions at the right. A page puts its project picker
// and buttons there with <PageActions>; used outside this workspace (Feedback opens from Learn), they stay where they are written.
const Slot = createContext(undefined);

export default function PageHead({ icon: Icon, title, text, info, badge, children }) {
  const [slot, setSlot] = useState(null);
  return <Slot.Provider value={slot}>
    <header className="ag-page-head">
      <div className="ag-page-title"><h2><Icon size={16} aria-hidden="true" />{title}{badge}</h2>
        <p className="ag-muted">{text}{info && <> <InfoTip about={title}>{info}</InfoTip></>}</p></div>
      <div className="ag-page-actions" ref={setSlot} /></header>
    {children}
  </Slot.Provider>;
}

export function PageActions({ children }) {
  const slot = useContext(Slot);
  if (slot === undefined) return <header className="ag-bar">{children}</header>;
  return slot ? createPortal(children, slot) : null;      // null: the header is drawn with this page, its place is there a moment later
}
