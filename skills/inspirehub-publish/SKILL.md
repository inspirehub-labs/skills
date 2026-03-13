---
name: inspirehub-publish
description: Upload and publish HTML files to InspireHub. Use when the user wants to publish an HTML file to InspireHub, deploy a page, upload to their site, or put content live on their subdomain.
---

# InspireHub Publish

Upload a local HTML file to InspireHub and publish it to the user's subdomain.

## Prerequisites

The user needs an InspireHub API key. Check for it in:
1. `INSPIREHUB_API_KEY` environment variable
2. `~/.inspirehub/config.json` → `{ "api_key": "ih_live_..." }`

If no key is found, tell the user:
> You need an InspireHub API key. Generate one at https://inspirehub.ai/settings/api-keys, then either:
> - Set it as an env var: `export INSPIREHUB_API_KEY=ih_live_...`
> - Or save it to `~/.inspirehub/config.json`: `{"api_key": "ih_live_..."}`

## Metadata Auto-Extraction

The server automatically extracts title and prompt from HTML meta tags embedded by `inspirehub-create`:

```html
<meta name="inspirehub:title" content="...">   → title
<meta name="inspirehub:prompt" content="...">   → prompt/description
<title>...</title>                              → title fallback
<meta name="description" content="...">         → prompt fallback
```

No `--title` or `--prompt` flags needed if the HTML was created by `inspirehub-create`. You can still override with explicit flags.

## Workflow

1. **Validate** the HTML file exists and contains `<!DOCTYPE` or `<html>`.
2. **Upload and publish** — title and prompt are auto-extracted from HTML:

```bash
python3 scripts/publish.py upload-and-publish <file>
```

3. **Report** the result to the user: work ID, title (auto-extracted), status (pending), and preview URL.

## Script Commands

Upload only (draft):
```bash
python3 scripts/publish.py upload <file>
```

Publish an existing draft:
```bash
python3 scripts/publish.py publish <work_id> --path "my-page"
```

Upload and publish in one step:
```bash
python3 scripts/publish.py upload-and-publish <file>
```

Override auto-extracted values:
```bash
python3 scripts/publish.py upload-and-publish <file> --title "Custom Title" --prompt "Custom desc"
```

Check status:
```bash
python3 scripts/publish.py status <work_id>
```

List subdomains:
```bash
python3 scripts/publish.py subdomains
```

## Cover Image

The cover/thumbnail is generated **server-side** using headless browser screenshot after upload. No local action needed — the server handles it automatically.

## Notes

- Published works enter `pending` status for moderation review.
- Once approved, the page is live at `https://<subdomain>.inspirehub.ai/<path>`.
- The path/slug is auto-generated from the title if not specified.
- API base URL defaults to `https://inspirehub.ai`. Override with `INSPIREHUB_API_URL` env var or `api_url` in config.
