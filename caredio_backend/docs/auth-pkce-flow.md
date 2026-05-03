# Auth PKCE Flow Test

## Swagger endpoints

- `GET /api/v1/auth/authorize-url`
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/refresh`
- `GET /api/v1/auth/me`
- `GET /api/v1/auth/doctor-only`
- `GET /api/v1/auth/patient-only`

## Authorization URL

Call:

```text
GET /api/v1/auth/authorize-url?redirect_uri=http://127.0.0.1:49152/callback&code_challenge=test_challenge&state=test_state
```

The response URL should include:

- `response_type=code`
- `client_id=oceansbio-windows`
- `redirect_uri`
- `scope=openid+email+profile`
- `code_challenge=test_challenge`
- `code_challenge_method=S256`
- `state=test_state`

## Login

`POST /api/v1/auth/login` exchanges an authorization code for tokens.
It does not accept a username or password.

1. Generate a PKCE `code_verifier`.
2. Generate a S256 `code_challenge` from that verifier.
3. Call `/api/v1/auth/authorize-url` with the redirect URI and code challenge.
4. Open the returned authorization URL in a browser.
5. Log in on Keycloak.
6. Copy the `code` query parameter from the callback URL.
7. Call `/api/v1/auth/login`:

```json
{
  "code": "authorization_code_from_keycloak",
  "code_verifier": "original_pkce_code_verifier",
  "redirect_uri": "http://127.0.0.1:49152/callback"
}
```

The login response contains tokens and either `doctor` or `patient` profile data.

## Refresh

Call `POST /api/v1/auth/refresh` with a refresh token:

```json
{
  "refresh_token": "refresh_token_from_login"
}
```

The response uses the same `status`, `message`, `data` wrapper and returns refreshed token data.
