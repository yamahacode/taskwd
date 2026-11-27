import test from 'node:test';
import assert from 'node:assert/strict';
import { retryable } from './retryLoader.mjs';
test('a successful import is loaded once and shared', async () => {
  let calls = 0; const load = retryable(async () => ({ default: ++calls }));
  const [a, b] = await Promise.all([load(), load()]);
  assert.equal(calls, 1); assert.strictEqual(a, b);
});
test('a failed import is not cached, so a later attempt can succeed', async () => {
  let calls = 0; const load = retryable(async () => { if (++calls === 1) throw new Error('network'); return { default: 'ok' }; });
  await assert.rejects(load(), /network/);
  assert.deepEqual(await load(), { default: 'ok' }); assert.equal(calls, 2);
});
