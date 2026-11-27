import test from 'node:test';
import assert from 'node:assert/strict';
import { parseFieldMapping } from './integrationModel.mjs';
test('valid mapping is accepted and empty text means no mapping',()=>{
 assert.deepEqual(parseFieldMapping('{"title":"t"}'),{title:'t'});
 assert.deepEqual(parseFieldMapping(''),{});
});
test('malformed or wrongly shaped mapping yields a readable error, not a JSON.parse message',()=>{
 assert.throws(()=>parseFieldMapping('{title:'),/valid JSON/);
 assert.throws(()=>parseFieldMapping('[1]'),/Map destination/);
 assert.throws(()=>parseFieldMapping('{"title":3}'),/source key/);
 assert.throws(()=>parseFieldMapping('null'),/Map destination/);
});
