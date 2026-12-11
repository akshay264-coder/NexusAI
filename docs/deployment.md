# Deployment & Operations (`docs/deployment.md`)

---

## 1. Deployment Modes

1. **Zero-Config Local Mode (Verified):** FastAPI + Uvicorn serving SQLite (`nexusai.db`), local JSON knowledge graph persistence (`data/knowledge_graph.json`), local UUID upload storage (`data/uploads/`), and Vite React SPA.
2. **Containerized Docker Compose (Configured — Runtime Pending Host Engine):**
   - `backend/Dockerfile` builds a Python 3.11 non-root (`nexus`) image running `alembic upgrade head && uvicorn backend.app.main:app --host 0.0.0.0 --port 8000`.
   - `frontend/Dockerfile` builds Vite bundles on Node 20 and serves them via unprivileged `nginx:1.27-alpine` (`frontend/nginx.conf`, with `proxy_buffering off;` for Server-Sent Events on `/api/`).
   - `docker-compose.yml` isolates services on `nexusai-internal`, mounts persistent named volumes (`nexusai_data`, `nexusai_backups`, `nexusai_pgdata`), and offers an opt-in `--profile postgres` PostgreSQL 16 service.

---

## 2. Database Migrations & Persistence

- Schema revisions live in `backend/alembic/versions/` (`001_baseline.py`) driven by `alembic.ini`.
- Run `alembic upgrade head` prior to booting workers in staging/production.

---

## 3. Backup & Disaster Recovery

`scripts/backup_restore.py` automates checksummed archives:
```bash
# Backup SQLite database, knowledge_graph.json, data/uploads/, and experiment_runs JSON
python scripts/backup_restore.py backup --backup-dir backups --db nexusai.db --graph data/knowledge_graph.json --uploads data/uploads

# Verify SHA-256 manifest and restore cleanly
python scripts/backup_restore.py restore backups/nexusai_backup_<timestamp>.tar.gz --db nexusai.db --graph data/knowledge_graph.json --uploads data/uploads
```

See [DEPLOYMENT_GUIDE.md](file:///c:/Users/aksha/Downloads/NexusAI/DEPLOYMENT_GUIDE.md) for complete environment variable documentation and troubleshooting.
