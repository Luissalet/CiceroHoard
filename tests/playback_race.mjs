// Pending plays with a promise the test decides: a refusal that arrives after the talk moved on must not show anything.
import { mediaPlayer } from '../client/show/media.js';

async function scenario(action, errorName) {
  let current = true, refusals = 0, shown = false, reject, plays = 0;
  const media = { play() { plays += 1; return new Promise((_, no) => { reject = no; }); } };
  const player = mediaPlayer({ isCurrent: m => current && m === media, refuse: () => { refusals += 1; shown = true; }, clear: () => { shown = false; } });
  player.play(media);
  if (action === 'navigate') current = false;
  if (action !== 'stay') player.forget();
  reject({ name: errorName });
  await new Promise(resolve => setImmediate(resolve));
  const expected = action === 'stay' && errorName === 'NotAllowedError';
  player.retry();
  return { action, errorName, shown, plays, passed: shown === expected && refusals === Number(expected) && plays === (expected ? 2 : 1) };
}
const results = [];
for (const action of ['navigate', 'pause', 'stay']) for (const name of ['AbortError', 'NotAllowedError']) results.push(await scenario(action, name));
console.log(JSON.stringify(results));
process.exitCode = results.every(r => r.passed) ? 0 : 1;
