import React, { useEffect, useState } from 'react';
import { api } from './model.js';
import './versionBadge.css';

export default function VersionBadge() {
  const [release, setRelease] = useState(null);
  useEffect(() => {
    let active = true;
    api('/api/version').then(value => { if (active) setRelease(value); }).catch(() => {});
    return () => { active = false; };
  }, []);
  if (!release) return null;
  const label = release.channel === 'experimental' ? 'Experimental' : 'Main';
  return <span className={`release-version ${release.channel}`} aria-label="Application version"
    title={[`v${release.version}`, label, release.branch, release.commit].filter(Boolean).join(' · ')}>
    <span className="release-number">v{release.version}</span><span className="release-channel">{label}</span>
  </span>;
}
