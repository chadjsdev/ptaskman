/**
 * Express app for the auth service
 */
import express from 'express';
import cors from 'cors';
import { toNodeHandler } from 'better-auth/node';
import { getTrustedOrigins } from './auth.js';

export function createApp(auth, env = process.env) {
  const app = express();

  app.use(cors({
    origin: getTrustedOrigins(env),
    credentials: true,
    exposedHeaders: ['set-auth-token'],
  }));

  app.get('/health', (req, res) => {
    res.json({ status: 'healthy', service: 'auth' });
  });

  // Must be mounted before express.json(): Better Auth reads the raw body itself
  app.all('/api/auth/*', toNodeHandler(auth));

  app.use(express.json());

  // Session verification endpoint (for FastAPI to verify sessions)
  app.post('/api/verify-session', async (req, res) => {
    const sessionToken = req.body?.sessionToken;

    if (typeof sessionToken !== 'string' || !sessionToken) {
      return res.status(400).json({ error: 'Session token required' });
    }

    try {
      const session = await auth.api.getSession({
        headers: new Headers({ authorization: `Bearer ${sessionToken}` }),
      });

      if (!session) {
        return res.status(401).json({ error: 'Invalid session' });
      }

      res.json({ valid: true, user: session.user, session: session.session });
    } catch (error) {
      console.error('Session verification error:', error);
      res.status(500).json({ error: 'Session verification failed' });
    }
  });

  return app;
}
