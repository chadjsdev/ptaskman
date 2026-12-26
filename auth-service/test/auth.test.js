import assert from 'node:assert/strict';
import { test } from 'node:test';
import { memoryAdapter } from 'better-auth/adapters/memory';
import { createApp } from '../src/app.js';
import { createAuth } from '../src/auth.js';
import { getAuthSecret } from '../src/secret.js';

const user = { name: 'Test', email: 'user@example.com', password: 'password123' };

async function start(t, overrides = {}) {
  const env = { BETTER_AUTH_SECRET: 'test-only-secret-at-least-32-characters', ...overrides };
  const db = { user: [], session: [], account: [], verification: [] };
  const server = createApp(createAuth(memoryAdapter(db), env), env).listen(0);
  await new Promise((resolve) => server.once('listening', resolve));
  t.after(() => server.close());
  const post = (path, body, headers = {}) =>
    fetch(`http://localhost:${server.address().port}${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Origin: 'http://localhost:5173', ...headers },
      body: JSON.stringify(body),
    });
  return { db, post };
}

test('a signed-in user can be verified until they sign out', async (t) => {
  const { post } = await start(t, { ALLOW_SIGN_UP: 'true' });
  assert.equal((await post('/api/auth/sign-up/email', user)).status, 200);

  const signIn = await post('/api/auth/sign-in/email', user);
  const sessionToken = signIn.headers.get('set-auth-token');
  assert.ok(sessionToken);

  const verified = await post('/api/verify-session', { sessionToken });
  assert.equal(verified.status, 200);
  assert.equal((await verified.json()).user.email, user.email);

  const signOut = await post('/api/auth/sign-out', {}, { Authorization: `Bearer ${sessionToken}` });
  assert.equal(signOut.status, 200);
  assert.equal((await post('/api/verify-session', { sessionToken })).status, 401);
});

test('invalid, unsigned and missing tokens are rejected', async (t) => {
  const { db, post } = await start(t, { ALLOW_SIGN_UP: 'true' });
  await post('/api/auth/sign-up/email', user);

  for (const sessionToken of ['nope', 'nope.nope', db.session[0].token]) {
    assert.equal((await post('/api/verify-session', { sessionToken })).status, 401);
  }
  assert.equal((await post('/api/verify-session', {})).status, 400);
});

test('sign-up is closed by default', async (t) => {
  const { db, post } = await start(t);
  assert.equal((await post('/api/auth/sign-up/email', user)).status, 400);
  assert.equal(db.user.length, 0);
});

test('production refuses a missing or public secret', () => {
  assert.throws(() => getAuthSecret({ ENVIRONMENT: 'production' }));
  assert.throws(() => getAuthSecret({ K_SERVICE: 'auth', BETTER_AUTH_SECRET: 'your_secret_key_here' }));
});
