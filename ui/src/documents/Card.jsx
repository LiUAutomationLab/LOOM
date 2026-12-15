import React from 'react';
import { ChevronDown } from 'lucide-react';

// The folding cards of the Inspect tab, and the name and value rows in them.
export function Card({ title, count, tone, open = true, children }) {
  return <details className="dc-fold" open={open}><summary><ChevronDown size={13} aria-hidden="true" />{title}{count !== undefined && count !== '' && <span className={tone ? `dc-fold-count ${tone}` : 'dc-fold-count'}>{count}</span>}</summary><div>{children}</div></details>;
}
export const Rows = ({ rows }) => <dl>{rows.filter(([, value]) => value !== undefined && value !== '' && value !== null && value !== false).map(([key, value]) => <React.Fragment key={key}><dt>{key}</dt><dd>{value}</dd></React.Fragment>)}</dl>;
