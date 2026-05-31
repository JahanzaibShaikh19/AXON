# Axon Production Runbook

## 1. Overview
Axon is an AI Operations Gateway that sits between your applications and AI providers. It guarantees output quality, enforces compliance (PII masking), provides semantic caching, and reports spend per feature.

## 2. Services
| Service | Image | Port | Env vars (key) |
|---------|-------|------|----------------|
| `redis` | `redis:7-alpine` | 6379 | `REDIS_URL` (auto‑generated) |
| `postgres` | `postgres:16-alpine` | 5432 | `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` |
| `pgvector` | `ankane/pgvector:latest` | 5433 | Shares same DB credentials as Postgres |
| `gateway` | Built locally (`gateway/Dockerfile`) | 3000 | `AXON_KEY`, `REDIS_URL`, `DB_URL` |
| `router` | Built locally (`router/Dockerfile`) | 8000 | `REDIS_URL`, `DB_URL` |

## 3. Starting Services (Production)
```bash
# From repository root
docker compose -f docker-compose.prod.yml up -d
```
All containers will restart automatically on failure.

## 4. Environment Variables
Create a `.env.production` (or use your secret manager) with:
```
# Gateway
AXON_KEY=your-axon-api-key
REDIS_URL=redis://redis:6379
DB_URL=postgresql://axon:<password>@postgres:5432/axon

# Router (Python)
PYTHON_ENV=production
```
Do **not** commit this file.

## 5. Database Migrations
The first start creates required tables (`prompt_cache`, `quality_scores`). To add future migrations:
1. Connect to the DB: `docker exec -it axon-postgres-prod psql -U axon -d axon`
2. Run `CREATE EXTENSION IF NOT EXISTS vector;` if not present.
3. Apply new `ALTER TABLE` statements manually or via a migration tool (e.g., Alembic).

## 6. Monitoring & Logging
- **Gateway** logs to stdout (captured by Docker). Use `docker logs axon-gateway-prod`.
- **Router** logs similarly (`docker logs axon-router-prod`).
- **Metrics**: Both services expose OpenTelemetry endpoints (add `OTEL_EXPORTER_OTLP_ENDPOINT` if you have a collector).
- **Grafana** dashboards can be added by scraping Prometheus metrics from the containers.

## 7. Scaling
- **Horizontal scaling**: Increase replica count via Docker Swarm/Kubernetes. Ensure the `REDIS_URL` points to a shared Redis cluster and the DB is externalized.
- **Cache sizing**: Adjust Redis `maxmemory` in `docker-compose.prod.yml` if needed.

## 8. Deploying Dashboard on Vercel
1. Push the repo to GitHub.
2. In Vercel, import the repo and select the `dashboard/` folder as the project root.
3. Set the environment variable `NEXT_PUBLIC_API_URL` to the public endpoint of the gateway (e.g., `https://api.mycompany.com`).
4. Vercel will automatically run `npm install && npm run build` using the `dashboard/Dockerfile` as a reference.
5. After deployment, verify the UI loads and reports “System Status: healthy”.

## 9. Backups & Disaster Recovery
- **PostgreSQL**: Use `docker exec axon-postgres-prod pg_dumpall -U axon > backup.sql` daily and store off‑site.
- **Redis**: Enable RDB snapshots (`save 900 1`) in the Redis config if you need point‑in‑time restores.
- **pgVector** data lives in the same DB; backups include it automatically.

## 10. Incident Response Checklist
1. **Gateway down** – `docker logs axon-gateway-prod`; check DB connectivity, environment vars, and Redis health.
2. **Router errors** – Verify FastAPI logs, ensure `pgvector` extension is loaded, and that the model router can load the embedding model.
3. **Cache miss spikes** – Review Redis memory usage; consider increasing cache size or adjusting similarity threshold in `router/src/cache.py`.
4. **Quality score regressions** – Look at recent entries in `quality_scores` table; adjust `QUALITY_THRESHOLDS` if needed.
5. **PII leakage** – Audit `pii-sentinel` logs; they include `x-axon-pii-masked` header and detected PII counts.

---
*Prepared by Claude Code – production‑ready Axon stack.*