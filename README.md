# Intelligent Research Assistant (IRA)

Desktop-first research workspace for master's students, doctoral students and researchers:
research question → discovery → library → reading → synthesis → writing → experiments.

**Status:** Phase 2 (foundation and identity) complete, awaiting owner approval. See [`docs/STATUS.md`](docs/STATUS.md).

## Quick start

```bash
cp .env.example .env            # set DJANGO_SECRET_KEY and POSTGRES_PASSWORD
docker compose -f infra/compose.yaml --env-file .env up --build -d   # Postgres, Redis, API on :8000, worker (set IRA_DB_PORT if 5432 is taken)
cd frontend && npm ci && npm run dev                                 # app on http://localhost:5173
```

| Document | Purpose |
|---|---|
| [MASTER_PLAN.md](docs/MASTER_PLAN.md) | Owner's specification v0.1 (source of truth for scope) |
| [STATUS.md](docs/STATUS.md) | Phase 0 audit, current gate, blockers |
| [PRODUCT.md](docs/PRODUCT.md) | Vision, users, releases |
| [REQUIREMENTS.md](docs/REQUIREMENTS.md) | Functional / non-functional requirements and acceptance tests |
| [COMPETITORS.md](docs/COMPETITORS.md) | Verified capability matrix with sources and dates |
| [ARCHITECTURE.md](docs/ARCHITECTURE.md) | Stack, versions, licenses, modules, dependency graph |
| [ERD.md](docs/ERD.md) | Logical data model (Mermaid) |
| [API.md](docs/API.md) | `/api/v1` contract outline |
| [DESIGN.md](docs/DESIGN.md) | Tokens, layout, screen inventory |
| [ROADMAP.md](docs/ROADMAP.md) | Phases, gates, Phase 1 scope |
| [DECISIONS.md](docs/DECISIONS.md) | Decision log (proposed vs approved) |
