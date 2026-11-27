// Regression for the M5 formal acceptance finding: screen-reader users had no navigation landmark.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const app = readFileSync(new URL('./App.tsx', import.meta.url), 'utf8');
test('primary navigation is a labelled <nav> landmark inside the sidebar', () => {
  assert.match(app, /<nav className="wind-nav-scroll" aria-label="Main navigation">/);
  assert.match(app, /<aside[^>]*aria-label="Workspace sidebar"/);
  assert.doesNotMatch(app, /<aside[^>]*aria-label="Main navigation"/, 'an aside must not be labelled as the navigation');
  assert.equal((app.match(/<nav\b/g) || []).length, (app.match(/<\/nav>/g) || []).length, 'balanced nav tags');
});
