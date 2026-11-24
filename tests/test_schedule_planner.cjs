const assert = require('node:assert/strict');
const { generate } = require('../web/schedule_planner.js');
const start = '2026-11-01T09:00';
assert.deepEqual(generate({start, mode:'interval', interval:1, unit:'days'}, 3), [
 '2026-11-01T09:00','2026-11-02T09:00','2026-11-03T09:00'
]);
assert.deepEqual(generate({start, mode:'interval', interval:2, unit:'hours'}, 2), [
 '2026-11-01T09:00','2026-11-01T11:00'
]);
assert.deepEqual(generate({start, mode:'groups', interval:1, groupSize:2, groupGap:2, groupDays:1}, 4), [
 '2026-11-01T09:00','2026-11-01T11:00','2026-11-02T09:00','2026-11-02T11:00'
]);
assert.deepEqual(generate({start, mode:'slots', interval:1, slots:'08:00, 12:00, 18:00'}, 4), [
 '2026-11-01T12:00','2026-11-01T18:00','2026-11-02T08:00','2026-11-02T12:00'
]);
assert.throws(()=>generate({start, mode:'slots', interval:1, slots:'25:00'}, 1));
assert.throws(()=>generate({start, mode:'groups', interval:1, groupSize:0, groupGap:2, groupDays:1}, 1));
assert.throws(()=>generate({start:'bad', mode:'interval', interval:1}, 1));
console.log('Schedule planner: 7 cases PASS');
