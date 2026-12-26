// The pages of the Robotics panel: one for every button of the workspace's ribbon (commandMap.js, actions `robot:<page>[:<option>]`).
// `tab` is the ribbon tab a page belongs to; `needs` says what the open model must have: 'arm' (a chain of joints with a free end),
// 'joints', 'parts' (any saved model, a hall with nothing that moves too), or 'none' for a page that works without a model.
import { Describe, Import, Limits, Overview, Pairs, Scene, ToolPoint } from './pagesSetup.jsx';
import { Envelope, Grasps, Jog, PathAround, PickPlace, Plane, Poses, Reach, Straight, Targets } from './pagesMove.jsx';
import { BasePlace, Code, Program, Safety, Timing } from './pagesProgram.jsx';
import { Depth, FloorMap, HandEye, Holding, Imu, Lidar, NavExport, Route, Sensors, Track } from './pagesWorld.jsx';
import { Episodes, Gym, LiveLink, Ros } from './pagesLink.jsx';

export const PAGES = {
  overview: { title: 'Robot overview', tab: 'robot', needs: 'parts', component: Overview },
  tool: { title: 'Tool point', tab: 'robot', needs: 'arm', component: ToolPoint },
  limits: { title: 'Joint limits', tab: 'robot', needs: 'joints', component: Limits },
  scene: { title: 'Scene', tab: 'robot', needs: 'parts', component: Scene },
  pairs: { title: 'Collision pairs', tab: 'robot', needs: 'joints', component: Pairs },
  describe: { title: 'Robot description', tab: 'robot', needs: 'joints', component: Describe },
  import: { title: 'Bring a robot in', tab: 'robot', needs: 'none', component: Import },
  jog: { title: 'Jog joints', tab: 'kinematics', needs: 'joints', component: Jog },
  reach: { title: 'Reach a point', tab: 'kinematics', needs: 'arm', component: Reach },
  poses: { title: 'Poses', tab: 'kinematics', needs: 'joints', component: Poses },
  envelope: { title: 'Reach envelope', tab: 'kinematics', needs: 'arm', component: Envelope },
  plane: { title: 'Reach on a surface', tab: 'kinematics', needs: 'arm', component: Plane },
  targets: { title: 'Targets', tab: 'manipulation', needs: 'arm', component: Targets },
  path: { title: 'Path around', tab: 'manipulation', needs: 'arm', component: PathAround },
  linear: { title: 'Straight move', tab: 'manipulation', needs: 'arm', component: Straight },
  pick: { title: 'Pick and place', tab: 'manipulation', needs: 'arm', component: PickPlace },
  grasps: { title: 'Grasps', tab: 'manipulation', needs: 'arm', component: Grasps },
  program: { title: 'Program', tab: 'programs', needs: 'arm', component: Program },
  timing: { title: 'Timing', tab: 'programs', needs: 'joints', component: Timing },
  code: { title: 'Robot code', tab: 'programs', needs: 'arm', component: Code },
  base: { title: 'Base placement', tab: 'programs', needs: 'arm', component: BasePlace },
  safety: { title: 'Safety distance', tab: 'programs', needs: 'joints', component: Safety },
  map: { title: 'Floor map', tab: 'navigation', needs: 'parts', component: FloorMap },
  route: { title: 'Floor route', tab: 'navigation', needs: 'parts', component: Route },
  navexport: { title: 'Nav2 files', tab: 'navigation', needs: 'parts', component: NavExport },
  holding: { title: 'Holding loads', tab: 'control', needs: 'joints', component: Holding },
  track: { title: 'Tracking', tab: 'control', needs: 'arm', component: Track },
  sensors: { title: 'Sensors', tab: 'sense', needs: 'parts', component: Sensors },
  lidar: { title: 'Laser scan', tab: 'sense', needs: 'parts', component: Lidar },
  depth: { title: 'Depth picture', tab: 'sense', needs: 'parts', component: Depth },
  imu: { title: 'Inertial unit', tab: 'sense', needs: 'arm', component: Imu },
  handeye: { title: 'Hand-eye calibration', tab: 'sense', needs: 'none', component: HandEye },
  live: { title: 'Live link', tab: 'twin', needs: 'joints', component: LiveLink },
  ros: { title: 'ROS 2 bridge', tab: 'twin', needs: 'joints', component: Ros },
  episodes: { title: 'Record episodes', tab: 'learning', needs: 'arm', component: Episodes },
  gym: { title: 'Training environment', tab: 'learning', needs: 'arm', component: Gym },
};

/** A ribbon action's page and option: "robot:describe:urdf" -> ['describe', 'urdf']; an unknown page is the overview. */
export function pageOf(command) {
  const [page, ...rest] = String(command || '').split(':');
  return [PAGES[page] ? page : 'overview', rest.join(':')];
}
