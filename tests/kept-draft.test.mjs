import test from 'node:test';
import assert from 'node:assert/strict';
import { forget, keep, land, rebase, takeKept } from '../client/src/pages/deck/kept.js';

const store = new Map();
globalThis.window = Object.assign(new EventTarget(), { localStorage: {
  get length() { return store.size; }, key: (i) => [...store.keys()][i],
  getItem: (k) => store.get(k) ?? null, setItem: (k, v) => { store.set(k, v); }, removeItem: (k) => { store.delete(k); },
} });
const text = (id, value) => ({ id, type: 'text', text: value });
const base = { title: 'Uno', notes: '', blocks: [text('a', 'a'), text('b', 'b'), text('c', 'c')] };

test('what was written goes over the latest version without undoing what the other window did', () => {
  const draft = { ...base, title: 'Mine', blocks: [text('a', 'mine'), text('b', 'b'), text('c', 'c'), { type: 'text', text: 'new' }] };
  const now = { title: 'Theirs', notes: 'theirs', blocks: [text('a', 'theirs'), text('b', 'theirs'), text('d', 'added')] };
  assert.deepEqual(rebase({ base, draft }, now), { title: 'Mine', notes: 'theirs',
    blocks: [text('a', 'mine'), text('b', 'theirs'), { type: 'text', text: 'new' }, text('d', 'added')] });
  assert.deepEqual(rebase({ base, draft: base }, now), now);
});

test('a kept draft comes back once, to its own place, and not while its save is under way', () => {
  const id = keep('deck', 'slide', base, { ...base, title: 'A' }, { saving: true });
  keep('deck', 'slide', base, { ...base, title: 'B' });
  keep('deck', 'other', base, { ...base, title: 'C' });
  assert.deepEqual(takeKept('deck', 'slide').map((x) => x.draft.title), ['B']);
  land(id);
  assert.deepEqual(takeKept('deck', 'slide').map((x) => x.draft.title), ['A']);
  assert.deepEqual(takeKept('deck', 'slide'), []);
  forget([...store.keys()][0]);
  assert.equal(store.size, 0);
});

test('without browser storage it is kept in memory', () => {
  const full = window.localStorage.setItem;
  window.localStorage.setItem = () => { throw new Error('full'); };
  keep('deck', 'slide', base, { ...base, title: 'A' });
  window.localStorage.setItem = full;
  assert.deepEqual(takeKept('deck', 'slide').map((x) => x.draft.title), ['A']);
});
