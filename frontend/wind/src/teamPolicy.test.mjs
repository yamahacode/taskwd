import test from 'node:test';
import assert from 'node:assert/strict';
import { canChangeMemberRole, canRemoveMember, assignableRoles } from './teamPolicy.mjs';
test('owner can manage others but cannot modify their own membership',()=>{
 assert.equal(canChangeMemberRole('owner',{id:2,role:'admin'},1,'owner'),true);
 assert.equal(canChangeMemberRole('owner',{id:1,role:'owner'},1,'member'),false);
 assert.equal(canRemoveMember('owner',{id:1,role:'owner'},1,2),false);
 assert.equal(canRemoveMember('owner',{id:2,role:'owner'},1,1),false);
});
test('admins cannot promote users or change existing owner/admin roles',()=>{
 assert.deepEqual(assignableRoles('admin'),['member','viewer']);
 assert.equal(canChangeMemberRole('admin',{id:4,role:'member'},1,'viewer'),true);
 assert.equal(canChangeMemberRole('admin',{id:4,role:'member'},1,'admin'),false);
 assert.equal(canChangeMemberRole('admin',{id:4,role:'admin'},1,'member'),false);
 assert.equal(canRemoveMember('admin',{id:3,role:'admin'},1,1),false);
});
test('regular roles never get membership modification controls',()=>{
 assert.deepEqual(assignableRoles('member'),[]);
 assert.equal(canRemoveMember('member',{id:2,role:'member'},1,1),false);
 assert.equal(canChangeMemberRole('viewer',{id:2,role:'member'},1,'viewer'),false);
});
