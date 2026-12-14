import { useSyncExternalStore } from 'react';
import { getValues, subscribe } from './settings.js';

// All settings, re-rendering the caller when any change.
export const useSettings = () => useSyncExternalStore(subscribe, getValues, getValues);

// One setting by id: `const labels = useSetting('layout.toolbarLabels')`.
export function useSetting(id) {
  return useSyncExternalStore(subscribe, () => getValues()[id], () => getValues()[id]);
}
