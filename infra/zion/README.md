# ZION research infrastructure — initial staging configuration

This is an untested Docker Compose starter, not a deployed service.
Requires a Linux host with Docker Compose v2. No public service ports are configured.
Copy .env.example to .env and set unique strong secrets. Never commit .env.
Run docker compose config --quiet, docker compose pull, docker compose up -d, and docker compose ps.
Verify image tags and upstream documentation before production; replace floating tags with tested digests.
SearXNG requires local settings (including a unique secret and JSON output configuration) before API use.
PostgreSQL with pgvector and Valkey are internal services. Add an authenticated API layer before exposing anything remotely.
Crawl4AI provides browser-backed extraction. Restrict outbound network access to prevent SSRF and private-network access before accepting untrusted URLs.
Backups, monitoring, TLS, object storage (SeaweedFS or R2), full Supabase, Docling and automation are subsequent stages.
Scope: Zmart 360, Consumer Rights, SCAN Water Intelligence, Academy and ZION. JEICO and employment excluded.
