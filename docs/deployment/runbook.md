# VPS deploy runbook

> **Progress tracker:** [`../devops-progress.md`](../devops-progress.md) — phase checklists (first-boot → CD → HTTPS → Bedrock) and skills ledger. This runbook owns commands only.  
> **Edge as code:** [`terraform-a.md`](terraform-a.md) — Terraform Level A adopt/import gates. App deploy commands stay in this runbook.  
> **Live API hostname:** [`edge-aisystem.md`](edge-aisystem.md) — `api.aisystem.world`, Cloudflare Full + origin `:443`, ownership map.  
> Platform steps **7P.5** (scripts) + **7P.8** (CD gate). Compose file: `docker-compose.prod.yml` only.  
> Storage contract: [`storage.md`](storage.md). Never commit a filled `.env` or `.env.production`.  
> **First-boot (no domain):** HTTP on the VPS public IPv4 is enough to prove the thin stack. That is **not** A7, **not** production-live, **not** hire-ready.  
> **Production-live:** still requires `GET https://<prod-api>/health` and HTTPS `smoke_prod.py` exit 0. GitHub CD HTTPS success is **not** required to close HTTP first-boot.

## 1. Prerequisites checklist

| Item | Expected |
|------|----------|
| VPS OS | Ubuntu 22.04+ (or equivalent Linux) |
| VPS size | AWS t3.small (~2 GB RAM / 30 GiB) or equivalent thin compute |
| Docker | Docker Engine + **Compose plugin** (`docker compose version`) |
| Hosted Postgres | `DATABASE_URL` reachable **from the VPS** |
| Hosted Redis | `REDIS_URL` reachable from the VPS (`ARQ_REDIS_URL` MAY be the same host if BLPOP works) |
| Qdrant Cloud | `QDRANT_URL` (+ key if required); soft at boot — see 7P.3 |
| Object storage | Cloudflare R2 (or S3-compatible) per [`storage.md`](storage.md) |
| DNS | Optional for first-boot. Required later for TLS / A7 (`api.<domain>`). |
| Secrets | Fill gitignored `.env.production` from `.env.production.example`, copy to VPS as `.env` |

**Compose law:** On the VPS always use `-f docker-compose.prod.yml`. Never run the local full-stack `docker-compose.yml` on the VPS (it starts in-box db/redis/qdrant and will OOM a 2 GB box). Sibling frontend stays off this VPS.

## 2. HTTP first-boot (no domain)

Current compute: **AWS t3.small (~2 GB RAM / 30 GiB disk)**. Hosted data plane stays off-box. Nginx publishes **:80** only; api `:8000` stays unpublished.

### 2.1 Edge / SSH

- AWS security group (and ufw if enabled): **22** from your IP; **80** from your IP (open to `0.0.0.0/0` only if you need a public probe).
- Do **not** publish or SG-open api **8000**. Do **not** open **443** until TLS exists.
- SSH in as the deploy user. Confirm public IPv4 (`curl -4 -s ifconfig.me` or the AWS console).

### 2.2 RAM rules (2 GB)

| Do | Do not |
|----|--------|
| `docker-compose.prod.yml` → api + worker + nginx | Local `docker-compose.yml` (db/redis/qdrant/prometheus) |
| 1–2 GiB swap (recommended before image build) | `--profile observability` / Prometheus on first boot |
| Hosted Postgres, Redis, Qdrant, R2 | Frontend / Node on this box |

Swap (once, if missing):

```bash
sudo fallocate -l 2G /swapfile || sudo dd if=/dev/zero of=/swapfile bs=1M count=2048
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
```

### 2.3 Env file

On the operator machine (not in git):

```bash
cp .env.production.example .env.production
# fill hosted URLs, R2, JWT, LLM keys — CORS_ORIGINS MUST NOT be "*"
scp .env.production user@<vps-ipv4>:/path/to/dashnotesystemv1/.env
```

On the VPS, probe hosted-plane reachability **before** `up` (use the real hosts/ports from `.env`):

```bash
# nc -vz <postgres-host> 6543
# nc -vz <redis-host> 6379
# curl -sS -o /dev/null -w "%{http_code}\n" "$QDRANT_URL"
```

TLS/auth failures can still prove the network path. Fix pooler port / SSL / IP allowlists here — do not change app code.

### 2.4 Image, migrate, up

```bash
git clone <repo-url> dashnotesystemv1   # or sync compose + nginx + scripts
cd dashnotesystemv1
chmod +x scripts/deploy/*.sh

# Preferred: pull a pre-built image (avoids OOM during docker build on 2 GB)
# export IMAGE=ghcr.io/<owner>/<repo>:<tag>
# docker pull "$IMAGE"

# Fallback: swap on, then build
# docker compose -f docker-compose.prod.yml build

./scripts/deploy/migrate.sh
./scripts/deploy/up.sh
./scripts/deploy/health-check.sh
```

Leave Prometheus **off**. Do not pass `--profile observability`.

### 2.5 HTTP-on-IP proof (first-boot only)

From your laptop (security group must allow your IP on :80):

```bash
curl -sS http://<vps-ipv4>/health
SMOKE_BASE_URL=http://<vps-ipv4> python scripts/smoke_prod.py
```

If laptop cannot reach :80, on the VPS:

```bash
python scripts/smoke_prod.py   # default http://127.0.0.1
```

and from the laptop still run `curl -sS http://<vps-ipv4>/health` so the public edge is proven.

**HTTP-IP PASS = first-boot evidence only.** It does **not** close A7 TLS, production-live, or job search. TLS stays a later decision (section 5) after a domain exists. GitHub CD is optional; do not wait on `deploy.yml` to finish first-boot.
## 3. Deploy sequence (every release)

From the repo root on the VPS:

```bash
git pull
# Or: docker pull "$IMAGE" when using a pre-built registry image + IMAGE= in .env

./scripts/deploy/migrate.sh
./scripts/deploy/up.sh
./scripts/deploy/health-check.sh
```

| Script | Role |
|--------|------|
| `scripts/deploy/migrate.sh` | One-shot `alembic upgrade head` via the `migrate` service |
| `scripts/deploy/up.sh` | Start `api`, wait for health, then `worker` + `nginx` |
| `scripts/deploy/health-check.sh` | `GET http://127.0.0.1/health` (nginx edge); exit non-zero on failure |

Scripts read credentials only via compose `env_file: .env`. They never embed secrets.

### 3.1 File indexing release (`c4d5e6f7a8b9`)

This release adds nullable `files.indexing_status` and `files.indexing_error`. Use the sequence in section 3: `migrate.sh` runs `alembic upgrade head` (including `c4d5e6f7a8b9`) **before** `up.sh` recreates `api` and `worker` together. Recreating those processes first makes them read columns the database does not have yet.

`GET /health` stays Postgres and Redis. Qdrant and the embedding provider stay soft (`GET /health/ai`).

Optional bounds (same numbers if a production `.env` omits them). Do not set them under `environment:` in `docker-compose.prod.yml`:

```
PDF_MAX_PAGES=30
PDF_PARSE_TIMEOUT_SECONDS=45
FILE_INDEX_MAX_CHARS=80000
EMBEDDING_BATCH_TIMEOUT_SECONDS=20
```

Files uploaded before this release that never landed in `files_chunks` are not backfilled. Re-upload them after the worker is on this image. `POST /ai/chat`, `POST /ai/chat/stream`, `POST /ai/agent`, and `POST /ai/agent/stream` stay separate. Clients do not send `workspace_id` on `/ai/*`.

Rollback: prefer a forward fix. Pinning the previous image is safe while the new columns remain. Do not downgrade `c4d5e6f7a8b9` while the new API or worker is running.

## 4. Rollback

1. Check out or pull the previous known-good commit **or** set `IMAGE` / retag to the previous image.
2. Rebuild or `docker compose -f docker-compose.prod.yml pull` as appropriate.
3. Re-run:

```bash
./scripts/deploy/migrate.sh   # only if you must re-apply forward migrations; prefer forward-fix when possible
./scripts/deploy/up.sh
./scripts/deploy/health-check.sh
```

If a bad image is running, prefer pinning `IMAGE=<previous_tag>` in `.env` and re-running `up.sh` rather than inventing ad-hoc `docker run` commands.

## 5. TLS and `api.aisystem.world` (A7)

`docker-compose.prod.yml` publishes **HTTP :80** and **HTTPS :443** via nginx. Browser HTTPS terminates at **Cloudflare**; Cloudflare speaks HTTPS to the origin when SSL mode is **Full**.

### 5.1 Chosen path — Cloudflare Full + origin self-signed

See also [`edge-aisystem.md`](edge-aisystem.md) (ownership map).

| Step | Action |
|------|--------|
| DNS | Cloudflare → A record **Name** `api` → **IPv4** VPS public IP (e.g. `16.192.166.178`), **Proxied** (orange) |
| SSL/TLS | Overview → **Full** (not Full strict). Flexible alone returns **521** if origin has no `:443`. |
| Origin cert | On VPS under `/opt/dashnote/nginx/certs/` (gitignored): see commands below |
| Proof | `curl -sS https://api.aisystem.world/health` → hard health OK |
| Smoke | `SMOKE_BASE_URL=https://api.aisystem.world python scripts/smoke_prod.py` exit 0 |
| SSH | Always `ubuntu@<vps-ipv4>` with the `.pem` — **never** SSH to the Cloudflare-proxied hostname |

Generate origin cert once on the VPS (self-signed is enough for **Full**):

```bash
cd /opt/dashnote
mkdir -p nginx/certs
openssl req -x509 -nodes -newkey rsa:2048 -days 825 \
  -keyout nginx/certs/origin.key -out nginx/certs/origin.crt \
  -subj "/CN=api.aisystem.world" \
  -addext "subjectAltName=DNS:api.aisystem.world"
docker compose -f docker-compose.prod.yml up -d --force-recreate nginx
```

CORS on the VPS `.env` (restart api after edit):

```bash
# MUST NOT be "*"
CORS_ORIGINS=["https://aisystem.world","http://localhost:3000","http://127.0.0.1:3000"]
```

### 5.2 Other TLS options (still available)

| Option | Notes |
|--------|--------|
| **Cloudflare Flexible** | HTTPS to clients; HTTP to origin `:80` only. Use if you intentionally drop origin `:443`. |
| **Cloudflare Full (strict)** | Needs a trusted origin cert (Cloudflare origin CA or Let’s Encrypt). |
| **Caddy** | Sit in front of or replace nginx; automatic Let’s Encrypt. |
| **Certbot + nginx** | Public CA on the host; replace the self-signed files when ready. |

First-boot HTTP-on-IP remains valid evidence for A4 only. **A7 / production-live** requires the HTTPS hostname proof above.

## 6. Optional observability profile

**MUST stay off on first-boot** of a 2 GB VPS (Prometheus is ~256 MB you do not have to spare). Enable only after RAM headroom is proven:

```bash
docker compose -f docker-compose.prod.yml --profile observability up -d prometheus
```

Grafana stays off-VPS (e.g. Grafana Cloud remote_write). See compose comments on the `prometheus` service.

### 6.1 Langfuse + LLM model lines on the VPS

Product defaults prefer NVIDIA NIM Lightning, then Gemini Flash (see `.env.production.example`). Langfuse is soft: deploy succeeds without keys, but hosted traces need them.

On the VPS compose `.env` (gitignored; never commit):

1. Set `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, and `LANGFUSE_BASE_URL` (or `LANGFUSE_HOST`) to the cloud project.
2. Set `LLM_MODEL=nvidia_nim/nvidia/nemotron-3.5-lightning-30b-a3b` and `LLM_MODEL_FALLBACKS=gemini/gemini-2.5-flash` (or an explicit Super pin if you choose quality over speed).
3. **Recreate** `api` and `worker` so env reloads (a plain restart can keep the old process cache):

```bash
docker compose -f docker-compose.prod.yml up -d --force-recreate --no-deps api worker
```

4. Confirm soft AI health (does not gate deploy):

```bash
curl -sS https://api.aisystem.world/health/ai
# expect langfuse.enabled=true, configured_model=Lightning (or your pin)
```

5. Send one chat on the hosted app; in Langfuse filter `environment=production`, service `dashnote-api`, parent `rag.answer` or `agent.turn`.

**Credentials:** deploy uses GitHub Actions `VPS_*` SSH secrets and the host `.env`. `infra/tf.env` IAM lines are placeholders (`REPLACE_ME_…`) and are **not** deploy credentials. Do not put live AWS access keys in git.

## 7. Post-deploy smoke (7P.6)

After `health-check.sh` (or against a public URL), run the lean hard gate:

```bash
# First-boot (no domain) — laptop against public IPv4
SMOKE_BASE_URL=http://<vps-ipv4> python scripts/smoke_prod.py

# Fallback on the VPS (plus laptop curl to the public IP)
SMOKE_BASE_URL=http://127.0.0.1 python scripts/smoke_prod.py

# Production-live (after domain + TLS) — required for A7
SMOKE_BASE_URL=https://api.example.com python scripts/smoke_prod.py
```

**Hard gate (must exit 0):** `GET /health` → auth register (or login) → notebook + note create.

| Env / flag | Purpose |
|------------|---------|
| `SMOKE_BASE_URL` / `--base-url` | API edge (default `http://127.0.0.1`) |
| `SMOKE_EMAIL` + `SMOKE_PASSWORD` | Login instead of ephemeral register |
| `--with-ai` / `SMOKE_SOFT_AI=1` | Soft checks only: `GET /health/ai` (incl. checkpointer), agent create-note → `approval_required`, optional file upload poll — **never** fails the hard exit |

Do **not** commit real credentials. Soft AI / Qdrant / checkpointer is **not** part of the deploy hard gate (`GET /health/ai` is informational).

### Agent checkpointer diagnosis (hosted)

LangGraph HITL note mutations need a live checkpointer (psycopg3 against the same Postgres as `DATABASE_URL`). If the agent UI says mutations are blocked / stream errors after `create_note`:

1. On the VPS: `docker compose -f docker-compose.prod.yml logs api 2>&1 | grep -i checkpointer`  
   Look for `Checkpointer init failed` or `LangGraph checkpointer ready`.
2. Confirm soft health: `curl -sS https://api.aisystem.world/health/ai | jq .dependencies.checkpointer`  
   Expect `"reachable": true` when mutations should work. LLM/Qdrant can be ok while checkpointer is down.
3. Ensure VPS `.env` `DATABASE_URL` works for **both** asyncpg and psycopg (Supabase: include SSL; API adapts `ssl` → `sslmode=require`). Do **not** overwrite a good VPS `.env` with a stale laptop `.env.production` that still has placeholders.
4. Soft verify after redeploy:
   ```bash
   SMOKE_BASE_URL=https://api.aisystem.world python scripts/smoke_prod.py --with-ai
   ```
   Soft section should report `checkpointer ready` and ideally `approval_required` for the agent create-note step.
5. Ship path: green PR CI (`.github/workflows/ci.yml`) → tag `v*` or Actions `workflow_dispatch` on `deploy.yml` → hard smoke PASS → soft AI verify above. Frontend (DashNotes) deploys separately on Vercel when client changes land.

### Joint release (API then FE)

1. **Backend first:** merge/push intended commit to `production` → Actions **deploy** `workflow_dispatch` (or tag `v*`) → wait for migrate/roll/smoke PASS. Record image tag (e.g. `dispatch-<run_id>`) for rollback.
2. **Frontend second:** push `dashnotes` `production` (Vercel Production Branch auto-deploy) **or** `vercel deploy --prod --scope rudrapramaniks-projects`. Confirm `https://www.aisystem.world` (apex 308 → www) and browser calls hit `https://api.aisystem.world`.
3. **Rollback:** re-dispatch prior BE image tag via `workflow_dispatch` `image_tag=…`; Vercel → prior production deployment. Do **not** change `api` DNS for FE rollback.

Broader local E2E (optional): `python scripts/e2e_docker_smoke.py`.

## 8. CD workflow (7P.8)

Automated deploy lives at [`.github/workflows/deploy.yml`](../../.github/workflows/deploy.yml).

### Triggers (explicit only)

| Event | Deploys? |
|-------|----------|
| `workflow_dispatch` (Actions UI / API) | Yes |
| Push tag matching `v*` (e.g. `v0.1.0`) | Yes |
| Push / merge to `main`, `production`, or any branch | **No** |

### GitHub Secrets / vars

Configure under the repo **Settings → Secrets and variables → Actions**. Never put these in git.

| Name | Required | Purpose |
|------|----------|---------|
| `VPS_HOST` | Yes | VPS **public IP** for SSH (prefer IP, not the Cloudflare-proxied hostname) |
| `VPS_USER` | Yes | SSH user |
| `VPS_SSH_KEY` | Yes | Private key (PEM) for that user |
| `SMOKE_BASE_URL` | Yes | After A7: `https://api.aisystem.world`. First-boot only: `http://<vps-ip>` |
| `SMOKE_EMAIL` | No | Stable smoke login (otherwise ephemeral register) |
| `SMOKE_PASSWORD` | No | Password for `SMOKE_EMAIL` |
| `GHCR_TOKEN` | No | PAT / token with `read:packages` so the VPS can `docker login ghcr.io` when the image is private |
| `VPS_APP_DIR` (Actions **variable**) | No | Absolute path to the repo on the VPS (default `/opt/dashnote`) |

GHCR **push** from Actions uses `GITHUB_TOKEN` with `packages: write` (no extra secret required for push).

### GHCR pull on the VPS

CD sets `IMAGE=ghcr.io/<owner>/<repo>:<tag>` (lowercase) and runs `docker pull` before migrate/up.

1. First-time: clone or sync repo files to `VPS_APP_DIR` (compose, nginx, scripts, `.env`).
2. If the GHCR package is **private**, either:
   - set `GHCR_TOKEN` so the workflow logs the VPS into `ghcr.io`, or
   - once on the VPS: `echo "$TOKEN" | docker login ghcr.io -u USER --password-stdin`
3. Prefer keeping the package private and using a read token over embedding credentials in `.env`.

Manual equivalent:

```bash
export IMAGE=ghcr.io/<owner>/<repo>:v0.1.0
docker pull "$IMAGE"
./scripts/deploy/migrate.sh
./scripts/deploy/up.sh
./scripts/deploy/health-check.sh
SMOKE_BASE_URL=https://api.example.com python scripts/smoke_prod.py
```

### First-boot checklist (HTTP-on-IP — not production-live)

- [ ] `./scripts/deploy/health-check.sh` → success
- [ ] `curl -sS http://<vps-ipv4>/health` → hard deps (Postgres + Redis)
- [ ] `SMOKE_BASE_URL=http://<vps-ipv4> python scripts/smoke_prod.py` → exit 0
- [ ] `docker compose -f docker-compose.prod.yml ps` — api/worker/nginx up; **no** db/redis/qdrant containers; Prometheus profile off
- [ ] Record as first-boot only in `goal.md` — leave A7 unchecked

GitHub CD HTTPS is **not** required to tick this list.

### Production-live checklist (HTTPS — A7)

Complete **all** before claiming production-live or hire-ready:

- [ ] `GET https://<prod-api>/health` → success
- [ ] `SMOKE_BASE_URL=https://<prod-api> python scripts/smoke_prod.py` → exit 0
- [ ] Worker logs: no crash loop (`docker compose -f docker-compose.prod.yml logs worker --tail 100`)
- [ ] Qdrant Cloud shows collections (soft — informational)
- [ ] After a test upload, R2 (or configured object store) has objects (soft — informational)

CD fails the GitHub Actions job if SSH health-check or runner smoke exits non-zero. A green CD workflow is not a substitute for HTTPS smoke on a real URL.

## Windows / PowerShell notes (local operators)

Deploy **scripts are bash for the Linux VPS**. On Windows:

- Prefer WSL2 or SSH into the VPS and run the bash helpers there.
- For local full-stack development, keep using `docker compose up -d --build` (default `docker-compose.yml`) — not these prod scripts.
- Manual prod-compose validation from PowerShell (no secrets required for config parse):

```powershell
docker compose -f docker-compose.prod.yml config
```

Ensure shell scripts keep **LF** line endings (see `.gitattributes` for `scripts/deploy/*.sh`). After clone on Linux: `chmod +x scripts/deploy/*.sh`.

## 8. CD deploy (image + compose sync)

Production CD: `.github/workflows/deploy.yml` on `workflow_dispatch` or tag `v*`.

1. Merge/push to `production` (compose + `scripts/deploy/*` must be on that branch).
2. Actions → **deploy** → Run workflow (optional image tag).
3. Job builds/pushes GHCR, SSH: `git pull` on `/opt/dashnote`, sets `IMAGE=` in `.env`, `migrate.sh` → `up.sh` → `health-check.sh`, then runner `smoke_prod.py`.

On-box Postgres recovery: set `ONBOX_DB=1` (and `POSTGRES_*` matching `DATABASE_URL`) in the VPS `.env` so deploy starts profile `onbox-db`. Prefer moving back to hosted Postgres when a project is available. Volume `dashnote_pgdata` is external — do not delete it casually.

If VPS `git pull` fails on local edits, stash or back up `nginx/certs` / `.env` first; never commit secrets.

## 9. Hosted Redis cutover (Redis Cloud)

Production recovery default: **one Redis Cloud database** for both cache/rate-limit and ARQ (`BLPOP`). Free Essentials is typically **30 MB / 30 connections / 100 ops/sec** — stop worker crash-loops before pointing traffic at a new DB. Do **not** commit secrets; never paste DSNs into git.

**Not for this cutover:** Layerbase Free (hibernates after idle; free plan expects weekly sleep — conflicts with worker + 30s healthcheck). Momento / Vercel KV are not ARQ backends. No extra keep-alive is required for Redis Cloud’s “inactive after ~14 days” rule beyond normal `/health` while the stack is up.

```bash
# On VPS — halt the ARQ restart storm first
cd /opt/dashnote   # or your compose root
docker compose -f docker-compose.prod.yml stop worker

# Edit .env only (gitignored). Same DSN for both when using one free Redis Cloud DB:
# REDIS_URL=redis://default:<PASSWORD>@<host>.db.redis.io:<port>
# ARQ_REDIS_URL=redis://default:<PASSWORD>@<host>.db.redis.io:<port>
# Verify redis:// vs rediss:// with a one-shot PING from the VPS before recreate.

docker compose -f docker-compose.prod.yml up -d api worker
# Prefer an image that fail-opens on Redis rate-limit errors (see core.security.rate_limit).

curl -sS https://api.aisystem.world/health
# Redis dependency should ping when the DSN is correct.
# If status is still unavailable, diagnose Postgres/Supabase tenant separately — Redis alone is not enough.
```

App settings remain `REDIS_URL` / `ARQ_REDIS_URL` only. Operator notepad fields (`REDIS_PUBLIC_ENDPOINT`, `LAYERBASE_*`, etc.) are not runtime env keys.

## Failure-mode notes (demo / ops talk track)

| Symptom | Likely cause | What to do / say |
|---------|--------------|------------------|
| Chat answers “I could not find relevant information…” | Empty retrieval (threshold / no embeds / wrong workspace) | Check note was embedded (worker logs); wait for embed lag; confirm JWT workspace; Langfuse may show `empty_retrieval` score |
| `503` on `/ai/chat*` or `/ai/agent*` | LLM provider down / keys / rate limit | Message is user-safe; retry; FE shows AI-unavailable copy; use `/health` (hard) vs AI soft deps |
| Search misses a note just created | Embed lag (ARQ worker queue) | Wait `wait_embed_sec`-class delay; worker healthy; Qdrant soft boot does not block API but search needs indexer |
| Agent returns `approval_required` | HITL before `create_note` / `update_note` | Call `POST /ai/agent/resume` or `/ai/agent/reject` with same `thread_id`; FE polish optional — see `scripts/smoke_hitl.py` |
| `/health` returns **500** with Redis “rate-limited” in logs | Global limiter used to fail closed on Redis errors; or Upstash quota + healthcheck/worker storm | Stop worker; cut over to Redis Cloud (§9); deploy fail-open limiter; `/health` / `/health/ai` skip global limiter |

Also linked from [`../interview-talk-track.md`](../interview-talk-track.md).

## Related

- [`storage.md`](storage.md) — R2 / object storage contract (7P.4)
- [`../documentation/production.md`](../documentation/production.md) — platform tracker
- [`.github/workflows/deploy.yml`](../../.github/workflows/deploy.yml) — CD (7P.8)
- `docker-compose.prod.yml` — api, worker, migrate, nginx, optional prometheus (`IMAGE=` for registry pulls)
- [`scripts/smoke_hitl.py`](../../scripts/smoke_hitl.py) — local HITL approve/reject smoke
