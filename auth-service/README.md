# Better Auth Service

Authentication and session management service using Better Auth.

## Features

- Email/password authentication
- Session management stored in PostgreSQL
- Session verification endpoint for FastAPI backend
- OAuth support (can be added)
- CORS configured for frontend

## Local Development

```bash
# Install dependencies
npm install

# Copy environment template
cp .env.example .env.local

# Run in development mode (with hot reload)
npm run dev

# Run in production mode
npm start
```

The service will start on `http://localhost:3001`

## API Endpoints

### Better Auth Routes
All standard Better Auth routes are available under `/api/auth/*`:

- `POST /api/auth/sign-up` - User registration
- `POST /api/auth/sign-in` - User login
- `POST /api/auth/sign-out` - User logout
- `GET /api/auth/session` - Get current session
- And more...

### Custom Endpoints

#### POST /api/verify-session
Verify a session token (used by FastAPI backend)

Request:
```json
{
  "sessionToken": "token_here"
}
```

Response (success):
```json
{
  "valid": true,
  "user": { ... },
  "session": { ... }
}
```

#### GET /health
Health check endpoint

## Database Schema

Better Auth automatically creates and manages these tables:
- `user` - User accounts
- `session` - Active sessions
- `account` - OAuth accounts (if enabled)
- `verification` - Email verification tokens

## Environment Variables

See `.env.example` for all required configuration.

## Deployment to Google Cloud Run

```bash
# Build and deploy
gcloud run deploy ptaskman-auth \
  --source=. \
  --region=us-central1 \
  --platform=managed \
  --allow-unauthenticated \
  --set-secrets='DATABASE_URL=DATABASE_URL:latest,BETTER_AUTH_SECRET=BETTER_AUTH_SECRET:latest'
```

## Integration with Frontend

```typescript
import { createAuthClient } from "better-auth/client";

export const authClient = createAuthClient({
  baseURL: "http://localhost:3001", // or your production URL
});

// Sign up
await authClient.signUp({
  email: "user@example.com",
  password: "password123",
});

// Sign in
await authClient.signIn({
  email: "user@example.com",
  password: "password123",
});
```
