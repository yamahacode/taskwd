// Evidence for docs/M5_APOLLO_CONTRAST_DECISION.md. Reads the official Apollo Core token CSS (no local colours)
// and checks that an official, WCAG-AA-capable alternative exists for each measured failure.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const css = readFileSync(new URL('../node_modules/@uipath/apollo-core/dist/tokens/css/theme-variables.css', import.meta.url), 'utf8');
const lum = hex => { const n = hex.replace('#', ''); const [r, g, b] = [0, 2, 4].map(i => parseInt(n.slice(i, i + 2), 16) / 255)
  .map(v => v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)]; return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
const values = name => [...css.matchAll(new RegExp(name + ':\\s*(#[0-9a-fA-F]{6})', 'g'))].map(m => m[1].toLowerCase());

test('Future Light brand accent with on-accent text is below AA (measured failure)', () => {
  assert.ok(values('--color-primary').includes('#0092b8'));
  assert.ok(ratio('#fafafa', '#0092b8') < 4.5);
});
test('official --color-primary-darker for Future Light would give AA for button text', () => {
  assert.ok(values('--color-primary-darker').includes('#005f78'));
  assert.ok(ratio('#fafafa', '#005f78') >= 4.5);
});
test('Future Light de-emphasis text is below AA on the zinc-100 card surface; the standard Light theme token passes', () => {
  assert.ok(values('--color-foreground-de-emp').includes('#71717b'));
  assert.ok(ratio('#71717b', '#f4f4f5') < 4.5);
  assert.ok(values('--color-foreground-de-emp').includes('#526069'));
  assert.ok(ratio('#526069', '#f4f4f5') >= 4.5);
});
