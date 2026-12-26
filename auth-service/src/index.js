/**
 * Better Auth Service for PTaskMan
 * Handles user authentication and session management
 */

import dotenv from 'dotenv';
import pkg from 'pg';
import { createApp } from './app.js';
import { createAuth } from './auth.js';
const { Pool } = pkg;

// Load environment variables
dotenv.config({ path: '.env.local' });

const PORT = process.env.AUTH_PORT || 3001;

// Database connection
const pool = new Pool({
  connectionString: process.env.DATABASE_URL,
});

const app = createApp(createAuth(pool));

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
