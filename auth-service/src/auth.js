/**
 * Better Auth configuration, shared by the server and the schema CLI
 */
import { betterAuth } from 'better-auth';
import { bearer } from 'better-auth/plugins';
import { getAuthSecret } from './secret.js';

export function getTrustedOrigins(env = process.env) {
  return (env.TRUSTED_ORIGINS || 'http://localhost:5173').split(',').map((o) => o.trim());
}

export function createAuth(database, env = process.env) {
  return betterAuth({
    database,
    emailAndPassword: {
      enabled: true,
      // Any account can use the API, so sign-up is closed unless explicitly opened
      disableSignUp: env.ALLOW_SIGN_UP !== 'true',
    },
    // The API is on another domain, so clients send the signed token as a bearer token
    plugins: [bearer({ requireSignature: true })],
    trustedOrigins: getTrustedOrigins(env),
    secret: getAuthSecret(env),
    baseURL: env.BETTER_AUTH_URL || 'http://localhost:3001',
  });
}
