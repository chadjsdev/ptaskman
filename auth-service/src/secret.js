/**
 * Resolve the Better Auth signing secret.
 * Fails closed in production so sessions are never signed with a public value.
 */
const DEV_SECRET = 'default-dev-secret-change-in-production';

// Values committed to this repo, so unsafe to sign with
const PUBLIC_SECRETS = new Set([
  DEV_SECRET,
  'your-minimum-32-character-secret-key-here-change-in-production',
  'your_random_secret_key_min_32_chars',
  'your_secret_key_here',
]);

export function getAuthSecret(env = process.env) {
  const secret = env.BETTER_AUTH_SECRET;
  // K_SERVICE is set by Cloud Run, even if ENVIRONMENT was not configured
  const isProduction = env.ENVIRONMENT === 'production' || Boolean(env.K_SERVICE);

  if (isProduction && (!secret || PUBLIC_SECRETS.has(secret))) {
    throw new Error('BETTER_AUTH_SECRET must be set to a private value in production');
  }

  return secret || DEV_SECRET;
}
