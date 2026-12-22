// The rules of a live talk in the browser, against the same script the server's rules pass (test_show.py).
import { readFileSync } from 'node:fs';
import { createState, reduce, elapsedOf, dwellOf, forecast, fitLeft, ahead } from '../client/show/state.js';

const { slides, short, plan, steps, fits } = JSON.parse(readFileSync(new URL('./fixtures/show_vectors.json', import.meta.url), 'utf8'));
let state = createState({ slides, short, target_seconds: 300 }), failed = 0;
const same = (name, got, want) => { if (JSON.stringify(got) !== JSON.stringify(want)) { failed += 1; console.log(name, 'got', JSON.stringify(got), 'want', JSON.stringify(want)); } };
steps.forEach(({ at, command, want }, i) => {
  state = reduce(state, command, at);
  const dwell = Object.fromEntries(Object.entries(dwellOf(state, at)).map(([k, v]) => [k, Math.round(v * 10) / 10]));
  const all = { slide: slides[state.slide_index].id, step: state.fragment_index, elapsed: elapsedOf(state, at), dwell, route: state.route, short: state.short, blackout: state.blackout, ink: Object.fromEntries(Object.entries(state.ink).map(([k, v]) => [k, v.map(s => s.id)])), depth: state.stack.length, marks: state.marks.map(m => [m.at, m.slide_id, m.step]) };
  for (const [key, value] of Object.entries(want)) same(`${i} ${command.action} ${key}`, all[key], value);
});
for (const { from, seconds, held, dropped, want } of fits) same('fit ' + seconds, fitLeft({ ...createState({ slides }), slide_index: from }, plan.seconds, plan.order, seconds, { held, dropped }).slides, want);
const f = forecast({ ...createState({ slides, target_seconds: 100 }), slide_index: 1, elapsed: 30, dwell: { b: 5 } }, plan.seconds, 0);
same('forecast', [f.left, f.end, f.margin], [plan.seconds.b - 5 + plan.seconds.c + plan.seconds.d, 30 + plan.seconds.b - 5 + plan.seconds.c + plan.seconds.d, 100 - (30 + plan.seconds.b - 5 + plan.seconds.c + plan.seconds.d)]);
same('ahead', ahead({ ...createState({ slides, short: ['a', 'd'], route: 'short' }) }), { index: 3, step: -1 });
process.exitCode = failed ? 1 : 0;
