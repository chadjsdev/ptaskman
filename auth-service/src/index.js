/**
 * Better Auth Service for PTaskMan
 * Handles user authentication and session management
 */

import express from 'express';
import cors from 'cors';
import dotenv from 'dotenv';
import { betterAuth } from 'better-auth';
import pkg from 'pg';
import { getAuthSecret } from './secret.js';
const { Pool } = pkg;

// Load environment variables
dotenv.config({ path: '.env.local' });

const app = express();
const PORT = process.env.AUTH_PORT || 3001;

// Database connection
const pool = new Pool({
  connectionString: process.env.DATABASE_URL,
});

// Initialize Better Auth (with direct pg.Pool support in v1.4+)
const auth = betterAuth({
  database: pool,
  emailAndPassword: {
    enabled: true,
  },
  trustedOrigins: (process.env.TRUSTED_ORIGINS || 'http://localhost:5173').split(','),
  secret: getAuthSecret(),
  baseURL: process.env.BETTER_AUTH_URL || 'http://localhost:3001',
});

// Middleware
app.use(cors({
  origin: (process.env.TRUSTED_ORIGINS || 'http://localhost:5173').split(','),
  credentials: true,
}));

app.use(express.json());

// Health check
app.get('/health', (req, res) => {
  res.json({ status: 'healthy', service: 'auth' });
});

// Mount Better Auth routes
app.use('/api/auth/*', async (req, res) => {
  return await auth.handler(req, res);
});

// Session verification endpoint (for FastAPI to verify sessions)
app.post('/api/verify-session', async (req, res) => {
  try {
    const { sessionToken } = req.body;

    if (!sessionToken) {
      return res.status(400).json({ error: 'Session token required' });
    }

    const session = await auth.api.getSession({
      headers: {
        cookie: `better-auth.session_token=${sessionToken}`,
      },
    });

    if (!session) {
      return res.status(401).json({ error: 'Invalid session' });
    }

    res.json({
      valid: true,
      user: session.user,
      session: session.session,
    });
  } catch (error) {
    console.error('Session verification error:', error);
    res.status(401).json({ error: 'Session verification failed' });
  }
});

// Start server
app.listen(PORT, () => {
  console.log(`✅ Better Auth service running on http://localhost:${PORT}`);
  console.log(`Environment: ${process.env.ENVIRONMENT || 'development'}`);
  console.log(`Database: ${process.env.DATABASE_URL ? 'Connected' : 'Not configured'}`);
});

// Graceful shutdown
process.on('SIGTERM', async () => {
  console.log('SIGTERM received, closing gracefully...');
  await pool.end();
  process.exit(0);
});

process.on('SIGINT', async () => {
  console.log('SIGINT received, closing gracefully...');
  await pool.end();
  process.exit(0);
});
