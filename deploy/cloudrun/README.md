# Cloud Run deployment

The manifests are production templates. Replace `PROJECT_ID`, `REGION`, image names, and the
frontend backend URL. Create the named Secret Manager secrets before deploying. PostgreSQL must
be a reachable Cloud SQL instance and Redis should be a private Memorystore endpoint or another
TLS-enabled Redis service.

The backend container includes the prebuilt `backend/data/index` files so knowledge retrieval
works on Cloud Run without mounting the source datasets.

Keep `COMMUNICATION_MODE=mock` for public demonstrations. Enable `live` only in a private,
authenticated environment after configuring provider credentials and recipient allowlists.

## Current deployment

- Project: `pixel3dify`
- Region: `me-central1` (Doha)
- Cloud Run services: `enterprise-ai-backend`, `enterprise-ai-frontend`
- Cloud SQL: PostgreSQL 17, `enterprise-ai-db`, shared-core `db-f1-micro`
- Artifact Registry: `enterprise-ai`
- Redis: deliberately omitted; the application uses its graceful cache fallback
- Communication: `mock`
- Minimum Cloud Run instances: `0`

The public frontend talks to the backend through its server-side Next.js proxy. Cloud Run injects
the database URL and provider keys from Secret Manager. The backend connects to Cloud SQL through
the managed Unix socket rather than exposing a database password or public database connection in
the container image.
