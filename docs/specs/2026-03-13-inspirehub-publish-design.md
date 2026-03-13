# InspireHub Publish — Design Spec

## Overview

A two-part project: (1) build an API key auth system + REST API in `inspirehub-next`, (2) create an `inspirehub-publish` Claude Code skill that uploads and publishes local HTML files to InspireHub via that API.

**Target user**: InspireHub users and potential users.
**Auth method**: API key (`ih_live_<32-char-random>`), stored hashed in DB.

---

## Part 1: API Key System (inspirehub-next)

### Database: `api_keys` table

| Column | Type | Description |
|--------|------|-------------|
| `id` | uuid (PK) | gen_random_uuid() |
| `user_id` | uuid (FK → auth.users) | Key owner |
| `key_hash` | text | SHA-256 of full key |
| `key_prefix` | varchar(8) | First 8 chars for display (e.g. `ih_live_`) |
| `name` | varchar(100) | User label ("My laptop") |
| `scopes` | text[] | Permissions: `['works:write', 'works:read']` |
| `last_used_at` | timestamptz | Updated on each use |
| `expires_at` | timestamptz | Optional expiry |
| `is_active` | boolean | Soft revoke, default true |
| `created_at` | timestamptz | now() |

### Key format

`ih_live_<32-char-random-hex>` — identifiable prefix, grep-friendly.

### Auth flow

Request header: `Authorization: Bearer ih_live_xxx`
→ API route hashes the key with SHA-256
→ Looks up `api_keys` where `key_hash` matches AND `is_active = true` AND (`expires_at IS NULL OR expires_at > now()`)
→ Resolves `user_id`
→ Updates `last_used_at`
→ Proceeds as that user

---

## Part 2: REST API Endpoints (inspirehub-next)

Base path: `/api/v1`
Auth: All endpoints require `Authorization: Bearer ih_live_xxx`.

### `POST /api/v1/works/upload`

Upload HTML file and create a work record.

- **Input**: `multipart/form-data` — `file` (HTML, required), `title` (optional), `prompt` (optional description)
- **Process**: Validate API key → validate HTML (must contain `<!DOCTYPE` or `<html`) → inject watermark slot → upload to Supabase Storage (`user-html` bucket, path `{userId}/{uuid}.html`) → create work record (status: `draft`)
- **Response**: `{ success: true, work_id, file_url, status: "draft" }`
- **Errors**: 401 unauthorized, 400 invalid file, 413 file too large

### `POST /api/v1/works/:id/publish`

Publish a draft work to a subdomain.

- **Input**: JSON — `subdomain_id` (optional, defaults to primary), `path` (slug, optional, auto-generated from title), `seo_title`, `seo_description` (optional)
- **Process**: Validate ownership → check path availability → set status to `pending`, assign subdomain + path, set `published_at`
- **Response**: `{ success: true, work_id, status: "pending", preview_url }`
- **Errors**: 401 unauthorized, 404 work not found, 403 not owner, 409 path taken

### `GET /api/v1/works/:id`

Check work status.

- **Response**: `{ work_id, status, file_url, preview_url, published_at, review_note }`

### `GET /api/v1/subdomains`

List user's available subdomains.

- **Response**: `{ subdomains: [{ id, subdomain, domain_suffix, is_primary }] }`

---

## Part 3: Skill (`inspirehub-publish`)

Located at: `skills/inspirehub-publish/SKILL.md`

### Config resolution (priority order)

1. `INSPIREHUB_API_KEY` environment variable
2. `~/.inspirehub/config.json` → `{ "api_key": "...", "default_subdomain_id": "...", "api_url": "..." }`

### Skill workflow

1. Read API key from env or config. Error with setup instructions if missing.
2. Read the HTML file from disk. Validate it contains `<!DOCTYPE` or `<html`.
3. `POST /api/v1/works/upload` — upload file with title/prompt.
4. If publishing (default yes):
   - `GET /api/v1/subdomains` — fetch available subdomains.
   - Auto-select primary subdomain (or user picks).
   - Generate slug from title or filename.
   - `POST /api/v1/works/:id/publish` — publish with subdomain + path.
5. Report: work ID, status (`pending`), preview URL.

### Helper script

`scripts/publish.py` — handles HTTP calls (upload, publish, status check, list subdomains). Skill instructions delegate execution to this script.

### API base URL

Default: `https://inspirehub.ai/api/v1`
Override: `INSPIREHUB_API_URL` env var or `api_url` in config file.

---

## Part 4: Integration with `inspirehub-create`

No tight coupling. The skills are independent and composable:

- `inspirehub-create` generates HTML → saves to disk
- `inspirehub-publish` uploads any HTML file → publishes to InspireHub

Combined flow example:
```
User: "Create a landing page for my coffee shop and publish it"
→ inspirehub-create → workspace/outputs/coffee-shop.html
→ inspirehub-publish → uploads, publishes
→ "Pending review at https://daniel.inspirehub.ai/coffee-shop"
```

---

## Scope Summary

| Component | Location | Work |
|-----------|----------|------|
| `api_keys` table | inspirehub-next / supabase migration | New table + RLS policies |
| API key auth middleware | inspirehub-next / lib | New utility function |
| REST endpoints (4) | inspirehub-next / app/api/v1/ | New API routes |
| `inspirehub-publish` skill | skills repo / skills/ | New SKILL.md + scripts/publish.py |
| API key management UI | inspirehub-next / web | Out of scope (future) |
