// node guard.test.mjs
import assert from 'node:assert/strict';
import { check, sessionOf } from './guard.mjs';

assert.equal(check('npm run build'), null);
assert.equal(sessionOf('agent-browser --session v open x'), 'v');
// Límite de sesiones (se le pasa la lista para no lanzar el CLI)
assert.equal(check('agent-browser --session a open http://x', ['a', 'b']), null, 'sesión ya abierta: se reutiliza');
assert.equal(check('agent-browser --session c open http://x', ['a']), null, 'hay hueco');
assert.match(check('agent-browser --session c open http://x', ['a', 'b']), /límite es 2/);
assert.equal(check('agent-browser --session c screenshot x.png', ['a', 'b']), null, 'solo bloquea al abrir');
assert.equal(check('agent-browser close --all', ['a', 'b']), null);
// Bucles
const loop = 'for p in $pages; do\n agent-browser open "http://x$p"\ndone';
assert.match(check(loop, []), /fuera de la cola/);
assert.equal(check('python ~/.claude/skills/recursos-maquina/scripts/cola.py -- bash -c \'' + loop + '\'', []), null);
assert.match(check('for p in a b; do agent-browser open $p; done', []), /fuera de la cola/);
console.log('guard ok');
