// Gap audit TR-048 (2026-12-14): a tab and slot of an assembly is offered to the two part files.
import test from 'node:test';
import assert from 'node:assert/strict';
import { tabSlotItems } from './src/tabSlotParts.js';

const joint = { name: 'joint', class: 'Geometry.SheetMetal.TabAndSlot', bindings: { tabPart: 'block.solid', slotPart: 'plate.solid' } };
const modules = [{ name: 'block', class: 'Asm.Block' }, { name: 'plate', class: 'Asm.Plate' }, joint];

test('a joint of two part files can be written into them', () => {
  const file = module => (module ? `User Library/Asm/${module.class.split('.')[1]}.mt` : '');
  assert.deepEqual(tabSlotItems(joint, modules, file).map(item => item.id), ['tabSlotParts']);
  assert.deepEqual(tabSlotItems(joint, modules, module => (module?.name === 'block' ? 'User Library/Asm/Block.mt' : '')), []);   // the plate is made here
  assert.deepEqual(tabSlotItems(modules[0], modules, file), []);
  assert.deepEqual(tabSlotItems({ ...joint, suppressed: true }, modules, file), []);
});
