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

## Workflow

1. **Validate** the HTML file exists and contains `<!DOCTYPE` or `<html>`.
2. **Upload and publish** using the helper script:

```bash
python3 scripts/publish.py upload-and-publish <file> --title "Page Title"
```

3. **Report** the result to the user: work ID, status (pending), and preview URL.

## Script Commands

Upload only (draft):
```bash
python3 scripts/publish.py upload <file> --title "Title" --prompt "Description"
```

Publish an existing draft:
```bash
python3 scripts/publish.py publish <work_id> --path "my-page"
```

Upload and publish in one step:
```bash
python3 scripts/publish.py upload-and-publish <file> --title "Title" --path "custom-slug"
```

Check status:
```bash
python3 scripts/publish.py status <work_id>
```

List subdomains:
```bash
python3 scripts/publish.py subdomains
```

## Notes

- Published works enter `pending` status for moderation review.
- Once approved, the page is live at `https://<subdomain>.inspirehub.ai/<path>`.
- The path/slug is auto-generated from the title if not specified.
- API base URL defaults to `https://inspirehub.ai`. Override with `INSPIREHUB_API_URL` env var or `api_url` in config.
