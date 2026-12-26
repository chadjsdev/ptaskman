/**
 * Better Auth configuration for schema generation
 */
import dotenv from 'dotenv';
import pkg from 'pg';
import { createAuth } from './src/auth.js';
const { Pool } = pkg;

// Load environment variables
dotenv.config({ path: '.env.local' });

// Database connection
const pool = new Pool({
  connectionString: process.env.DATABASE_URL,
});

// Export Better Auth configuration
export const auth = createAuth(pool);
