// node guard.test.mjs
import assert from 'node:assert/strict';
import { check, sessionOf } from './guard.mjs';

assert.equal(check('npm run build'), null);
assert.equal(sessionOf('agent-browser --session v open x'), 'v');
// Session limit (the list is passed in so the CLI is not launched)
assert.equal(check('agent-browser --session a open http://x', ['a', 'b']), null, 'session already open: reused');
assert.equal(check('agent-browser --session c open http://x', ['a']), null, 'below the limit');
assert.match(check('agent-browser --session c open http://x', ['a', 'b']), /the limit is 2/);
assert.equal(check('agent-browser --session c screenshot x.png', ['a', 'b']), null, 'only opening is limited');
assert.equal(check('agent-browser close --all', ['a', 'b']), null);
// Loops
const loop = 'for p in $pages; do\n agent-browser open "http://x$p"\ndone';
assert.match(check(loop, []), /outside the queue/);
assert.match(check(loop, []), /queue\.py --name/);
assert.equal(check("python ~/.claude/skills/cpu-memory-guard/scripts/queue.py -- bash -c '" + loop + "'", []), null);
assert.match(check('for p in a b; do agent-browser open $p; done', []), /outside the queue/);
console.log('guard ok');
