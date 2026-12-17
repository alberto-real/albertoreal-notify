# albertoreal-notify

Web Push notification service for `*.albertoreal.com`. Stores one subscription per device
(linked to a Keycloak user) and sends notifications on request from n8n now and from game
backends later. Design: `albertoreal-infra/docs/superpowers/specs/2026-12-17-web-push-notifications-design.md`.

## API

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/health` | none | liveness |
| GET | `/vapid-public-key` | none | `{"publicKey": "..."}` for `PushManager.subscribe` |
| PUT | `/subscriptions` | user token | store this device (`{endpoint, keys:{p256dh,auth}, label?}`) |
| DELETE | `/subscriptions` | user token | remove this device (`{endpoint}`) |
| POST | `/notifications` | service token (`notify:send`) | `{title, body?, url?, target:{user:<sub>} \| {all:true}}` → `{sent, pruned, failed}` |

## Local development

```bash
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt
docker run --rm -d --name notify-test-pg -p 55432:5432 -e POSTGRES_PASSWORD=test postgres:17-alpine
TEST_DATABASE_URL=postgresql://postgres:test@localhost:55432/postgres .venv/bin/python -m pytest
```

Without `TEST_DATABASE_URL` the database tests are skipped. Set `AUTH_DISABLED=true` only for local runs.

## Deployment (OCI VM)

1. Generate VAPID keys: `python scripts/generate_vapid.py`. Put both lines, plus
   `NOTIFY_DB_PASSWORD`, in `/home/ubuntu/albertoreal-notify/.env.prod` on the VM. Never commit them.
2. Keycloak (manual, admin console at https://auth.albertoreal.com, then re-export the realm per
   `albertoreal-infra/realm-config/README.md`):
   - Realm role `notify:send`.
   - Client `notify-sender`: confidential, **Client authentication on**, **Service accounts roles on**,
     standard/implicit/direct flows off. Assign realm role `notify:send` to its service account.
   - Confirm the SPA clients `portfolio-spa-prod` and `portfolio-spa-local` exist (they are not in
     the current realm export). Their access tokens must carry `azp` = the client id.
3. DNS: create the `notify.albertoreal.com` record, then merge the tunnel route in `albertoreal-infra`.
4. Push to `main` deploys via `.github/workflows/deploy.yml` (needs secrets `VM_HOST`, `VM_USER`,
   `VM_SSH_PRIVATE_KEY`); clone the repo to `/home/ubuntu/albertoreal-notify` once.

## Sending from n8n

Two HTTP Request nodes after the trigger:

1. **Get token** — POST `https://auth.albertoreal.com/realms/albertoreal/protocol/openid-connect/token`,
   body content type `Form Urlencoded`: `grant_type=client_credentials`, `client_id=notify-sender`,
   `client_secret=<n8n credential>`. Output field: `access_token`.
2. **Send** — POST `https://notify.albertoreal.com/notifications`, header
   `Authorization: Bearer {{ $json.access_token }}`, JSON body:

```json
{"title": "Test", "body": "Hola", "url": "/", "target": {"all": true}}
```

Expected response: `{"sent": 1, "pruned": 0, "failed": 0}`. Use `{"user": "<keycloak sub>"}` to target one user.
