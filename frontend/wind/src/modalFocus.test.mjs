import test from 'node:test';
import assert from 'node:assert/strict';
import { nextFocusIndex } from './modalFocus.mjs';
test('Tab wraps from last to first and Shift+Tab from first to last', () => {
  assert.equal(nextFocusIndex(3, 2, false), 0);
  assert.equal(nextFocusIndex(3, 0, true), 2);
  assert.equal(nextFocusIndex(3, 1, false), 2);
  assert.equal(nextFocusIndex(3, 1, true), 0);
});
test('focus outside the dialog is pulled back in; empty dialog has no target', () => {
  assert.equal(nextFocusIndex(3, -1, false), 0);
  assert.equal(nextFocusIndex(3, -1, true), 2);
  assert.equal(nextFocusIndex(0, -1, false), -1);
});
