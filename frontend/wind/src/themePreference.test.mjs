import test from 'node:test';
import assert from 'node:assert/strict';
import { readTheme, saveTheme, applyTheme, normalizeTheme, THEME_KEY } from './themePreference.mjs';
const memory = () => { const m = new Map(); return { getItem: k => m.get(k) ?? null, setItem: (k, v) => m.set(k, v) }; };
test('unknown or missing values normalize to light', () => {
  assert.equal(normalizeTheme('purple'), 'light'); assert.equal(normalizeTheme(null), 'light');
  assert.equal(readTheme(memory()), 'light');
});
test('saves and reads under the legacy-compatible key', () => {
  const s = memory(); assert.equal(saveTheme(s, 'dark'), 'dark');
  assert.equal(s.getItem(THEME_KEY), 'dark'); assert.equal(readTheme(s), 'dark');
});
test('throwing storage never breaks the app', () => {
  const broken = { getItem() { throw new Error('blocked'); }, setItem() { throw new Error('blocked'); } };
  assert.equal(readTheme(broken), 'light'); assert.equal(saveTheme(broken, 'dark'), 'dark');
});
test('applyTheme toggles Apollo dark/light classes', () => {
  const classes = new Set(); const root = { dataset: {}, classList: { toggle: (c, on) => on ? classes.add(c) : classes.delete(c) } };
  applyTheme(root, 'dark'); assert.ok(classes.has('dark') && !classes.has('light')); assert.equal(root.dataset.theme, 'dark');
  applyTheme(root, 'light'); assert.ok(classes.has('light') && !classes.has('dark'));
});
test('applyTheme also styles additional elements such as body', () => {
  const mk = () => { const c = new Set(); return { c, dataset: {}, classList: { toggle: (k, on) => on ? c.add(k) : c.delete(k) } }; };
  const root = mk(), body = mk(); applyTheme(root, 'dark', body);
  assert.ok(root.c.has('dark') && body.c.has('dark'));
});

test('storage getter blocked by browser policy does not crash startup or Settings', () => {
  const original = Object.getOwnPropertyDescriptor(globalThis, 'window');
  Object.defineProperty(globalThis, 'window', { configurable: true, get() { throw new Error('SecurityError: storage disabled'); } });
  try {
    assert.equal(readTheme(), 'light');
    assert.equal(saveTheme(undefined, 'dark'), 'dark');
  } finally {
    if (original) Object.defineProperty(globalThis, 'window', original);
    else delete globalThis.window;
  }
});
