// Work the Chat runs in the background (the step agent's build), so the panel's header can show it while the person keeps chatting.
// STEP imports and conversions have their own store (stepRebuild.js); this one is for cards that follow a job of their own.
let tasks = [];
const listeners = new Set();
const tell = () => listeners.forEach(listener => listener());
export const getTasks = () => tasks;
export const subscribe = listener => { listeners.add(listener); return () => listeners.delete(listener); };

/** Say what a running job is doing ({ label, detail }); the card carries data-task={id} so the header can scroll to it. */
export function report(id, row) {
  const old = tasks.find(task => task.id === id);
  if (old && old.label === row.label && old.detail === row.detail) return;
  tasks = old ? tasks.map(task => task.id === id ? { id, ...row } : task) : [...tasks, { id, ...row }];
  tell();
}

export function finish(id) {
  if (!tasks.some(task => task.id === id)) return;
  tasks = tasks.filter(task => task.id !== id);
  tell();
}

/** The STEP store's jobs that are still working, as rows of the same shape. */
export function stepTasks(jobs) {
  return jobs.flatMap(job => job.state === 'working' ? [{ id: job.id, label: `Importing ${job.name}`, detail: job.message }]
    : job.parts.filter(part => part.state === 'working' || part.measuring).map(part => ({ id: job.id,
      label: `${part.measuring ? 'Measuring' : 'Converting'} ${part.slug.replace(/_Px$/, '')}`, detail: part.measuring ? '' : part.message })));
}
