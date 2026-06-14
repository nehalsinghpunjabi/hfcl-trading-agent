# Security

Do not commit secrets.

Keep these values only in your local `.env` file or in your cloud provider's secret manager:

- `GMAIL_APP_PASSWORD`
- `ANGELONE_API_KEY`
- `ANGELONE_CLIENT_CODE`
- `ANGELONE_PIN`
- `ANGELONE_TOTP_SECRET`

If a secret is accidentally committed or shared:

1. Revoke it immediately.
2. Generate a fresh credential.
3. Remove the secret from git history before making the repository public.

This repository intentionally does not implement live order placement. Angel One support is read-only by default.
