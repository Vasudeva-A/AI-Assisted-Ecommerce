# Google OAuth Setup

Google sign-in is already implemented in the backend (`GET /api/v1/auth/google/` and `GET /api/v1/auth/google/callback/`) and hidden automatically on the login page when `GOOGLE_CLIENT_ID` or `GOOGLE_CLIENT_SECRET` is empty in `.env`.

## Redirect URI to Register

In development, the callback goes through the Vite proxy so the OAuth `state` cookie and JWT cookies stay on the same origin (`http://localhost:5173`):

```text
http://localhost:5173/api/v1/auth/google/callback/
```

For production, add your HTTPS backend callback URL as well:

```text
https://your-api-domain.example/api/v1/auth/google/callback/
```

## Steps in Google Cloud Console

1. Open Google Cloud Console and create or select a project.
2. Go to **APIs & Services > OAuth consent screen**:
   - Choose **External**.
   - Fill in app name, user support email, and developer contact email.
   - Add scopes: `openid`, `email`, `profile`.
   - While in Testing mode, add your own Google account under **Test users**.
3. Go to **APIs & Services > Credentials > Create Credentials > OAuth client ID**:
   - Application type: **Web application**.
   - Authorized JavaScript origins: `http://localhost:5173`
   - Authorized redirect URIs: `http://localhost:5173/api/v1/auth/google/callback/`
4. Copy the generated Client ID and Client Secret into your local `.env`:

```env
GOOGLE_CLIENT_ID=your-client-id.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=your-client-secret
GOOGLE_REDIRECT_URI=http://localhost:5173/api/v1/auth/google/callback/
```

5. Restart the Django server. `GET /api/v1/auth/config/` will now return `{"googleOAuthEnabled": true}` and the **Continue with Google** button will appear on `/login` and `/register`.

## Security Notes

- The backend generates a cryptographic `state` value, stores it in an `httpOnly` cookie scoped to `/api/v1/auth/google/`, and verifies it in constant time on callback.
- Only Google accounts with `email_verified: true` are accepted.
- If a user already registered with the same email, their account is linked to Google's `sub` identifier. Deactivated accounts remain blocked.
