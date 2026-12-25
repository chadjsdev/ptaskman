/**
 * Better Auth configuration for schema generation
 */
import dotenv from 'dotenv';
import { betterAuth } from 'better-auth';
import pkg from 'pg';
import { getAuthSecret } from './src/secret.js';
const { Pool } = pkg;

// Load environment variables
dotenv.config({ path: '.env.local' });

// Database connection
const pool = new Pool({
  connectionString: process.env.DATABASE_URL,
});

// Export Better Auth configuration
export const auth = betterAuth({
  database: pool,
  emailAndPassword: {
    enabled: true,
  },
  trustedOrigins: (process.env.TRUSTED_ORIGINS || 'http://localhost:5173').split(','),
  secret: getAuthSecret(),
  baseURL: process.env.BETTER_AUTH_URL || 'http://localhost:3001',
});
