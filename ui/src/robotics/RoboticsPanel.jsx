import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Home, RefreshCw, Square, X } from 'lucide-react';
import { t } from '../i18n/index.js';
import { api } from '../model.js';
import { call, fire, fixed, job, overlay, showPose, stationLayers, stopJob, targetLabels } from './roboticsApi.js';
import { Note, Pick } from './parts.jsx';
import { PAGES } from './pages.js';
import '../forming/forming.css';
import './robotics.css';
import { useFloatingPanel } from '../floatingPanel.jsx';
import { publishWorkspaceTab } from '../workspaceTabs.js';

// The Robotics panel: one card beside the 3D view, one page per ribbon button (pages.js). The open model is read as a robot once (its parts and
// joints, the same ones Simulation > Motion finds) and every page works on that robot and on its station: the tool point, limits, poses,
// targets, scene, programs and sensors saved beside the model. Only the picture moves: the model itself is never changed from here, and closing
// the panel puts the picture back.
const PAGE_LAYERS = { lines: null, cloud: null, cells: null, map: null, ring: null };

export default function RoboticsPanel({ path, page, option, onPage, onClose }) {
  const float = useFloatingPanel('robotics');   // moved by its header, folded to it (floatingPanel.jsx)
  const [robot, setRobot] = useState(null), [station, setStation] = useState(null);
  const [state, setState] = useState({ phase: 'idle', stage: '', error: '' });
  const [arm, setArm] = useState(''), [values, setValues] = useState({});
  const [marks, setMarks] = useState({});      // target name -> reached (true / false), from the last check
  const live = useRef(0), valuesRef = useRef(values);
  valuesRef.current = values;
  const spec = PAGES[page] || PAGES.overview, Page = spec.component;
  const [top, setTop] = useState(null);      // the card starts under the ribbon, however tall the ribbon is (it covered the group names and Kinematics buttons at 150 px)

  useEffect(() => {
    const shown = selector => [...document.querySelectorAll(selector)].find(el => el.offsetParent && el.getBoundingClientRect().height > 0);   // other views keep ribbons of their own, hidden
    const watch = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(() => place()) : null;
    const watched = new Set();
    let retry = 0, timer = 0;
    const place = () => {
      const ribbon = shown('.ribbon') || shown('.ribbon-hidden-bar');
      if (ribbon && !watched.has(ribbon)) { watched.add(ribbon); watch?.observe(ribbon); }
      if (!ribbon && retry++ < 40) timer = window.setTimeout(place, 250);   // the tree mounts with the app, before the ribbon is drawn
      setTop(Math.max(48, Math.round((ribbon?.getBoundingClientRect().bottom || 0) + 8)));
    };
    place();
    window.addEventListener('resize', place); window.addEventListener('mt-workspace-change', place);
    return () => { watch?.disconnect(); window.clearTimeout(timer); window.removeEventListener('resize', place); window.removeEventListener('mt-workspace-change', place); };
  }, []);

  const read = useCallback(async (refresh = false) => {
    const mine = ++live.current;
    if (!path) { setRobot(null); setStation(null); setState({ phase: 'none', stage: '', error: '' }); return; }
    setState({ phase: 'reading', stage: '', error: '' });
    try {
      const ready = refresh ? { ready: false, available: true } : await api(`/api/robotics/ready?source_path=${encodeURIComponent(path)}`, {}, true);
      if (mine !== live.current) return;
      if (!ready.available) { setRobot(null); setState({ phase: 'failed', stage: '', error: ready.needs || t('The robot model cannot be built on this computer.') }); return; }
      if (!ready.ready) setState({ phase: 'reading', stage: t('Building the parts and finding the joints: about a minute the first time.'), error: '' });
      const made = await job('robot', { source_path: path, refresh }, stage => { if (mine === live.current && stage) setState(old => ({ ...old, stage })); }, () => mine === live.current);
      if (mine !== live.current) return;
      setRobot(made); setStation(made.station);
      setArm(old => (made.arms.some(row => row.name === old) ? old : made.arms[0]?.name || ''));
      setValues(Object.fromEntries(made.joints.map(joint => [joint.name, joint.value])));
      setState({ phase: 'ready', stage: '', error: '' });
    } catch (failure) {
      if (mine !== live.current || failure.message === 'replaced') return;
      setRobot(null); setState({ phase: 'failed', stage: '', error: failure.message });
    }
  }, [path]);
  useEffect(() => { read(false); return () => { live.current += 1; }; }, [read]);

  // What leaves with the panel: a run still going, the pose and everything drawn over the model.
  useEffect(() => () => { stopJob(); fire('mt-body-pose', { poses: null }); overlay(null); call('live/stop', {}).catch(() => {}); }, []);

  // The station drawn over the model: redrawn when it changes, and a page's own layers go when the page does.
  // What the Browser's eyes say (its Robot cell tab): a target or sensor shown or hidden by hand; unset, targets show and sensors show on the Sensing pages.
  const [seen, setSeen] = useState({});
  const shownOf = useCallback((kind, name) => seen[`${kind}:${name}`] ?? (kind === 'target' || spec.tab === 'sense'), [seen, spec.tab]);
  useEffect(() => {
    const drawn = station && { ...station, targets: (station.targets || []).filter(row => shownOf('target', row.name)), sensors: (station.sensors || []).filter(row => shownOf('sensor', row.name)) };
    overlay({ ...PAGE_LAYERS, ...stationLayers(drawn, { marks, sensors: true }) });
  }, [station, page, marks, shownOf]);

  const ctx = useMemo(() => {
    const base = { source_path: path, arm: arm || undefined };
    return {
      path, robot, station, arm, values, marks, option,
      base,
      open: onPage,
      setMarks,
      draw: overlay,
      /** Put the robot in a pose the server already worked out ({ values, poses, bodies }). */
      setPose(result) { if (result?.values) setValues(old => ({ ...old, ...result.values })); if (result?.poses) showPose(result.bodies || robot?.moving, result.poses); },
      /** Work a pose out from joint values and show it. Returns the forward kinematics answer. */
      async pose(next) {
        const out = await call('fk', { ...base, values: next });
        setValues(old => ({ ...old, ...out.values })); showPose(out.bodies, out.poses);
        return out;
      },
      home() { setValues(Object.fromEntries((robot?.joints || []).map(joint => [joint.name, joint.value]))); fire('mt-body-pose', { poses: null }); },
      /** Save part of the station and take the saved one back. */
      async save(changes) {
        const saved = await call('station/save', { source_path: path, changes });
        setStation(saved);
        return saved;
      },
      setStation,
      reread: () => read(true),
      current: () => valuesRef.current,
    };
  }, [path, robot, station, arm, values, marks, option, onPage, read]);

  const title = t(spec.title);
  // The Robot cell tab of the Browser (workspaceTabs.js, BrowserTree.jsx): published while the workspace is open, with or without a page.
  useEffect(() => {
    publishWorkspaceTab('robotics', cellTab({ path, robot, station, state, page, arm, values, marks, shownOf,
      onPage, onArm: setArm, onPose: pose => ctx.pose(pose.values).catch(() => {}), onSeen: (kind, name, shown) => setSeen(old => ({ ...old, [`${kind}:${name}`]: shown })) }));
  }, [path, robot, station, state, page, arm, values, marks, shownOf, onPage, ctx]);
  useEffect(() => () => publishWorkspaceTab('robotics', null), []);
  if (!page) return null;      // in the workspace with no page open: only the Browser's Robot cell tab
  const needsArm = spec.needs === 'arm' && robot && !robot.arms.length;
  const needsJoints = (spec.needs === 'joints' || spec.needs === 'arm') && robot && !robot.joints.length;      // 'parts' pages (the floor map, the sensors) also work on a hall with nothing that moves
  return <aside ref={float.ref} className={`fold-player robo-panel ${float.className}`} aria-label={t('Robotics: {page}', { page: title })} data-page={page} style={{ ...(top === null ? {} : { '--robo-top': `${top}px` }), ...float.style }}
    onKeyDown={event => { if (event.key === 'Escape' && !event.defaultPrevented && !event.target.closest?.('select')) { event.stopPropagation(); onClose(); } }}>   {/* Escape closes it, as the other floating panels' menus do (UI audit RUI-07) */}
    <header {...float.grip}>
      <b>{title}</b>
      <span title={path}>{path ? path.split('/').pop().replace(/\.mt$/, '') : ''}</span>
      {state.phase === 'ready' && <button type="button" onClick={ctx.home} title={t('Put the picture back as the model is drawn')} aria-label={t('Put the picture back as the model is drawn')}><Home size={14} /></button>}
      {state.phase === 'ready' && <button type="button" onClick={() => read(true)} title={t('Read the model again (after it was saved with changes)')} aria-label={t('Read the model again')}><RefreshCw size={14} /></button>}
      {float.foldButton}
      <button type="button" onClick={onClose} title={t('Close the panel: the picture goes back as it was')} aria-label={t('Close')}><X size={15} /></button>
    </header>
    <div className="fold-body robo-body">
      {spec.needs === 'none' ? <Page ctx={ctx} />
        : state.phase === 'none' ? <Note>{t('Open a saved model first. Robotics reads the parts and joints of the model that is open.')}</Note>
        : state.phase === 'reading' ? <div className="robo-reading" aria-live="polite">
            <progress />
            <p>{t('Reading the robot…')}</p>{state.stage ? <small>{state.stage}</small> : null}
            <button type="button" onClick={() => { live.current += 1; stopJob(); setState({ phase: 'failed', stage: '', error: t('Stopped. Read the model again when you are ready.') }); }}><Square size={12} /> {t('Stop')}</button>
          </div>
        : state.phase === 'failed' ? <><Note tone="bad">{state.error}</Note><button type="button" onClick={() => read(false)}>{t('Try again')}</button></>
        : !robot ? null
        : needsJoints ? <><Note>{t('This model has no joints, so there is nothing to move. A joint is a joint step, or a turn or move step bound to an angle or length parameter. Open a robot such as UR10e (Library > User Library > Robotics), or add joints on Assemble.')}</Note>
            <div className="robo-links"><button type="button" onClick={() => onPage('overview')}>{t('Robot overview')}</button><button type="button" onClick={() => onPage('map')}>{t('Floor map')}</button><button type="button" onClick={() => onPage('sensors')}>{t('Sensors')}</button></div></>
        : needsArm ? <Note>{t('This model has joints but no arm: an arm is a chain of joints that ends in a free end. The pages of this tab need one.')}</Note>
        : <>
            {robot.arms.length > 1 && spec.needs === 'arm' && <Pick label={t('Arm')} value={arm} onChange={setArm} options={robot.arms.map(row => row.name)} />}
            <Page ctx={ctx} key={`${page}:${arm}`} />
          </>}
    </div>
  </aside>;
}

const valueText = (joint, value) => (Number.isFinite(Number(value)) ? `${fixed(value, joint.unit === 'deg' ? 1 : 3)}${joint.unit === 'deg' ? '°' : ` ${joint.unit || ''}`.trimEnd()}` : '');

/** The robots of a cell (model.py robots_of): each with its arms, joints and the poses that move only it. A server from before gives none: one robot, as it was. */
function robotsOf(robot, name) {
  if (robot.robots) return robot.robots;
  return robot.joints.length ? [{ name, kind: '', arms: robot.arms.map(row => row.name), joints: robot.joints.map(row => row.name) }] : [];
}

/** The Robot cell tab of the Browser (workspaceTabs.js): each robot with its arms, tool, joints as they stand and poses, then the cell they share
 * (the scene, targets, programs, sensors), each row opening its page, with the Browser's colours (browserColours.js kind keys), eyes and right-click menus. */
function cellTab({ path, robot, station, state, page, arm, values, marks, shownOf, onPage, onArm, onPose, onSeen }) {
  const name = path ? path.split('/').pop().replace(/\.mt$/, '') : '';
  const status = !path ? t('Open a saved model first. Robotics reads the parts and joints of the model that is open.')
    : state.phase === 'reading' ? `${t('Reading the robot…')}${state.stage ? ` ${state.stage}` : ''}`
    : state.phase === 'failed' ? state.error : '';
  const tab = { label: t('Robot cell'), icon: 'Bot', name, status, sections: [] };
  if (!robot) return tab;
  const item = (id, label, icon, run) => ({ id, label, icon, run });
  const open = target => () => onPage(target);
  const named = targetLabels(station?.targets);
  const robots = robotsOf(robot, name);
  tab.chip = robots.length > 1 ? t('{n} robots', { n: robots.length }) : robot.arms.length > 1 ? t('{n} arms', { n: robot.arms.length }) : robot.arms.length ? t('Arm') : robot.joints.length ? t('Mechanism') : t('Site');   // not 'Place', which is the verb Placera in Swedish (RUI-11)
  // the pages work on one arm: a row of another arm chooses that arm first
  const openFor = (arms, target) => () => { if (arms.length && !arms.includes(arm)) onArm(arms[0]); onPage(target); };
  const overview = (arms, detail) => ({ key: 'overview', label: t('Robot overview'), icon: 'Info', tone: 'output', detail, active: page === 'overview' && (!arms.length || arms.includes(arm)), onPick: openFor(arms, 'overview') });
  const toolRow = arms => ({ key: 'tool', label: t('Tool point'), icon: 'Wrench', tone: 'output', active: page === 'tool' && arms.includes(arm), onPick: openFor(arms, 'tool') });
  const jointRows = (names, arms) => robot.joints.filter(joint => names.includes(joint.name)).map(joint => ({ key: joint.name, label: joint.name,
    icon: joint.kind === 'revolute' ? 'Turn' : 'Slide', tone: 'sketch', detail: valueText(joint, values[joint.name] ?? joint.value), title: t('Jog joints'), onPick: openFor(arms, 'jog'),
    menu: [item('jog', t('Jog joints'), 'Move3d', openFor(arms, 'jog')), item('limits', t('Joint limits'), 'Ruler', openFor(arms, 'limits'))] }));
  const poseRows = list => list.map(pose => ({ key: pose.name, label: pose.name, icon: 'Pose', tone: 'pattern', title: t('Move the robot to this pose'), onPick: () => onPose(pose),
        menu: [item('go', t('Move the robot to this pose'), 'Move3d', () => onPose(pose)), item('open', t('Open the Poses page'), 'ListTree', open('poses'))] }));
  const poses = (station?.poses || []).map(pose => {      // a pose that moves joints of more than one robot is the cell's
    const moved = Object.keys(pose.values || {});
    return { pose, of: robots.find(row => moved.every(joint => row.joints.includes(joint))) || null };
  });
  const shared = poses.filter(row => !row.of).map(row => row.pose);

  const robotSection = row => {
    const arms = robot.arms.filter(one => row.arms.includes(one.name)), id = `robot:${row.name}`;
    const inArms = arms.flatMap(one => [...one.joints, ...one.gripper]), rest = row.joints.filter(joint => !inArms.includes(joint));
    return { key: id, label: row.name, icon: 'Bot', tone: 'layout', count: false, detail: row.kind && row.kind !== row.name ? row.kind : undefined,
      rows: [overview(row.arms, t('{n} joints', { n: row.joints.length })), arms.length === 1 ? toolRow(row.arms) : null,
        row.joints.length ? { key: 'limits', label: t('Joint limits'), icon: 'Limits', tone: 'output', active: page === 'limits' && (!row.arms.length || row.arms.includes(arm)), onPick: openFor(row.arms, 'limits') } : null].filter(Boolean),
      sections: [
        ...(arms.length > 1 ? arms.map(one => ({ key: `${id}/arm:${one.name}`, label: t('Arm {name}', { name: one.name }), icon: 'Bot', tone: 'layout', count: false,
          rows: [{ key: 'work', label: t('Work with this arm'), icon: 'Pose', tone: 'layout', active: one.name === arm, onPick: () => onArm(one.name) }, toolRow([one.name]), ...jointRows([...one.joints, ...one.gripper], [one.name])] })) : []),
        arms.length <= 1 && row.joints.length > 0 && { key: `${id}/joints`, label: t('Joints'), icon: 'Turn', tone: 'sketch', rows: jointRows(row.joints, row.arms) },
        arms.length > 1 && rest.length > 0 && { key: `${id}/joints`, label: t('Other joints'), icon: 'Turn', tone: 'sketch', rows: jointRows(rest, []) },
        row.joints.length > 0 && { key: `${id}/poses`, label: t('Poses'), icon: 'Pose', tone: 'pattern', empty: t('Named joint positions: save one on the Poses page.'),
          rows: poseRows(poses.filter(entry => entry.of === row).map(entry => entry.pose)) },
      ].filter(Boolean) };
  };

  tab.sections = [
    ...robots.map(robotSection),
    // a place with no joints (a hall): its work is the floor, so the tab leads there (UI audit RUI-10)
    !robot.joints.length && { key: 'floor', label: t('Floor'), icon: 'Map', tone: 'layout', count: false, rows: [
      { key: 'map', label: t('Floor map'), icon: 'Map', tone: 'layout', active: page === 'map', onPick: open('map') },
      { key: 'route', label: t('Floor route'), icon: 'Route', tone: 'layout', active: page === 'route', onPick: open('route') },
      { key: 'navexport', label: t('Nav2 files'), icon: 'Download', tone: 'output', active: page === 'navexport', onPick: open('navexport') }] },
    { key: 'cell', label: t('Cell'), icon: 'Scene', tone: 'layout', count: false, rows: [
      robots.length ? null : overview([], t('no joints')),
      { key: 'scene', label: t('Scene'), icon: 'Scene', tone: 'output', detail: String(station?.scene?.objects?.length || 0), active: page === 'scene', onPick: open('scene') },
    ].filter(Boolean), sections: [
      shared.length > 0 && { key: 'poses', label: t('Poses of several robots'), icon: 'Pose', tone: 'pattern', rows: poseRows(shared) },
      robot.arms.length > 0 && { key: 'targets', label: t('Targets'), icon: 'Target', tone: 'cut', empty: t('Points for the tool to reach: add them on the Targets page.'),
        rows: (station?.targets || []).map(target => {
          const mark = marks[target.name] === true ? 'good' : marks[target.name] === false ? 'bad' : undefined;
          const shown = shownOf('target', target.name);
          return { key: target.name, label: named(target.name), title: target.name, icon: mark === 'good' ? 'Reached' : mark === 'bad' ? 'Missed' : 'Target', tone: 'cut', mark,
            detail: mark === 'good' ? t('reached') : mark === 'bad' ? t('not reached') : undefined, onPick: open('targets'),
            eye: { shown, toggle: () => onSeen('target', target.name, !shown) },
            menu: [item('open', t('Open the Targets page'), 'ListTree', open('targets')), item('reach', t('Reach a point'), 'Crosshair', open('reach')), { rule: true },
              item('eye', shown ? t('Hide {label}', { label: named(target.name) }) : t('Show {label}', { label: named(target.name) }), shown ? 'EyeOff' : 'Eye', () => onSeen('target', target.name, !shown))] };
        }) },
      robot.arms.length > 0 && { key: 'programs', label: t('Programs'), icon: 'Program', tone: 'reference', empty: t('Moves in order: write one on the Program page.'),
        rows: (station?.programs || []).map(program => ({ key: program.name, label: program.name, icon: 'Play', tone: 'reference', detail: [t('{n} steps', { n: (program.steps || []).length }), robots.length > 1 && robots.find(row => row.arms.includes(program.arm))?.name].filter(Boolean).join(' · '), onPick: open('program'),
          menu: [item('open', t('Open the Program page'), 'ListTree', open('program')), item('timing', t('Timing'), 'History', open('timing')), item('code', t('Robot code'), 'Download', open('code'))] })) },
      { key: 'sensors', label: t('Sensors'), icon: 'Radar', tone: 'material', empty: t('Cameras, lidar and other sensors: place them on the Sensors page.'),
        rows: (station?.sensors || []).map(sensor => {
          const shown = shownOf('sensor', sensor.name), kind = String(sensor.kind || '');
          const page = /lidar|laser|scan/.test(kind) ? 'lidar' : /depth/.test(kind) ? 'depth' : /imu|inertial/.test(kind) ? 'imu' : 'sensors';
          return { key: sensor.name, label: sensor.name, icon: page === 'lidar' ? 'Scan' : page === 'imu' ? 'Gauge' : 'Camera', tone: 'material', detail: kind || undefined, onPick: open(page),
            eye: { shown, toggle: () => onSeen('sensor', sensor.name, !shown) },
            menu: [item('open', t('Open the Sensors page'), 'ListTree', open('sensors')), page !== 'sensors' ? item('see', t('What it senses'), 'ScanEye', open(page)) : null, { rule: true },
              item('eye', shown ? t('Hide {label}', { label: sensor.name }) : t('Show {label}', { label: sensor.name }), shown ? 'EyeOff' : 'Eye', () => onSeen('sensor', sensor.name, !shown))].filter(Boolean) };
        }) },
    ].filter(Boolean) },
  ].filter(Boolean);
  return tab;
}
