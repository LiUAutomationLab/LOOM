// Couplings take their driver by name (Audit AS-019, 2026-12-08). A gear, rack and pinion, cam or motion link turns with a driver joint when its
// driver input reads the same parameter as that joint (`gear.driverAngle = inputs.crank;`); that binding was typed by hand. The panel now lists
// the model's joints whose value is a parameter (position.list: joint_parameters in mtstudio/motion/assembly_study.py) as "Driven by" choices,
// and choosing one writes the binding.

// The driver inputs of each coupling class, by the class's own name.
export const DRIVER_PORTS = {
  GearCoupling: ['driverAngle'], RackPinion: ['driverAngle', 'driverOffset'], CamFollower: ['camAngle'], MotionLink: ['driverAngle', 'driverLength'],
};

export const isDriverPort = (className, port) => Boolean(DRIVER_PORTS[String(className || '').split('.').pop()]?.includes(port));

// The joints a driver input of this type can follow: [{ value: 'inputs.crank', label: 'crank: hinge' }]. `self` (the coupling being edited) is
// left out of the users, so a coupling already bound does not name itself as the joint.
export function driverChoices(joints = [], type = 'Angle', self = '') {
  return (joints || []).filter(row => row?.name && (!row.type || row.type === type)).map(row => {
    const users = (row.users || []).filter(user => user !== self);
    return { value: `inputs.${row.name}`, label: users.length ? `${row.name}: ${users.join(', ')}` : row.name };
  });
}
