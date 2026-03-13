# InspireHub Publish Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build an API key auth system + REST API in inspirehub-next, then create an `inspirehub-publish` skill that uploads and publishes local HTML files to InspireHub.

**Architecture:** New `api_keys` table in Supabase with SHA-256 hashed keys. Four new REST endpoints under `/api/v1/` authenticated via `Authorization: Bearer` header. A Claude Code skill with a Python helper script that calls these endpoints.

**Tech Stack:** Next.js 16 API routes, Supabase (PostgreSQL + Storage), TypeScript, Python 3

**Spec:** `docs/specs/2026-03-13-inspirehub-publish-design.md`

---

## Chunk 1: API Key Infrastructure (inspirehub-next)

### Task 1: Database Migration — `api_keys` table

**Files:**
- Create: `inspirehub-next/supabase/migrations/20260313_api_keys.sql`

- [ ] **Step 1: Write the migration SQL**

```sql
-- API Keys table for external API authentication
CREATE TABLE public.api_keys (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  key_hash text NOT NULL,
  key_prefix varchar(8) NOT NULL,
  name varchar(100) NOT NULL DEFAULT 'Default',
  scopes text[] NOT NULL DEFAULT ARRAY['works:read', 'works:write'],
  last_used_at timestamptz,
  expires_at timestamptz,
  is_active boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now()
);

-- Index for fast key lookup (auth flow hashes key then queries)
CREATE UNIQUE INDEX idx_api_keys_key_hash ON public.api_keys (key_hash);
CREATE INDEX idx_api_keys_user_id ON public.api_keys (user_id);

-- RLS: users can only see/manage their own keys
ALTER TABLE public.api_keys ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can view own api_keys"
  ON public.api_keys FOR SELECT
  USING (auth.uid() = user_id);

CREATE POLICY "Users can insert own api_keys"
  ON public.api_keys FOR INSERT
  WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can update own api_keys"
  ON public.api_keys FOR UPDATE
  USING (auth.uid() = user_id);

CREATE POLICY "Users can delete own api_keys"
  ON public.api_keys FOR DELETE
  USING (auth.uid() = user_id);

-- Service role bypasses RLS, used by API key auth middleware
```

- [ ] **Step 2: Apply migration**

Run: `cd inspirehub-next && npx supabase migration up` (or apply via Supabase dashboard for remote)
Expected: Table created with indexes and RLS policies

- [ ] **Step 3: Commit**

```bash
cd inspirehub-next
git add supabase/migrations/20260313_api_keys.sql
git commit -m "feat: add api_keys table for external API authentication"
```

---

### Task 2: API Key Auth Utility

**Files:**
- Create: `inspirehub-next/apps/web/src/lib/apiKeyAuth.ts`

- [ ] **Step 1: Create the auth utility**

```typescript
/**
 * API Key authentication utility.
 * Validates Bearer token from Authorization header,
 * resolves to user_id via api_keys table.
 */

import { createHash } from 'crypto';
import { supabaseAdmin } from '@/lib/supabase';

export interface ApiKeyUser {
  id: string;        // user_id from api_keys
  key_id: string;    // api_keys.id
  scopes: string[];  // api_keys.scopes
}

/**
 * Extract and validate API key from request Authorization header.
 * Returns the resolved user or null if invalid.
 *
 * Flow:
 * 1. Extract Bearer token from Authorization header
 * 2. Validate prefix format (ih_live_)
 * 3. SHA-256 hash the key
 * 4. Look up in api_keys table (active, not expired)
 * 5. Update last_used_at
 * 6. Return user info
 */
export async function authenticateApiKey(
  request: Request
): Promise<ApiKeyUser | null> {
  const authHeader = request.headers.get('authorization');
  if (!authHeader?.startsWith('Bearer ')) return null;

  const apiKey = authHeader.slice(7).trim();
  if (!apiKey.startsWith('ih_live_')) return null;

  const keyHash = createHash('sha256').update(apiKey).digest('hex');

  const { data, error } = await supabaseAdmin
    .from('api_keys')
    .select('id, user_id, scopes')
    .eq('key_hash', keyHash)
    .eq('is_active', true)
    .single();

  if (error || !data) return null;

  // Check expiry
  // (expires_at is nullable — null means no expiry)
  // We already filtered is_active=true; expiry check via a separate query
  // would be cleaner but for simplicity we check here
  const { data: fullRow } = await supabaseAdmin
    .from('api_keys')
    .select('expires_at')
    .eq('id', data.id)
    .single();

  if (fullRow?.expires_at && new Date(fullRow.expires_at) < new Date()) {
    return null;
  }

  // Update last_used_at (fire-and-forget)
  supabaseAdmin
    .from('api_keys')
    .update({ last_used_at: new Date().toISOString() })
    .eq('id', data.id)
    .then();

  return {
    id: data.user_id,
    key_id: data.id,
    scopes: data.scopes,
  };
}

/**
 * Generate a new API key.
 * Returns the plaintext key (show once to user) and the key_prefix.
 * Stores only the hash in the database.
 */
export async function generateApiKey(
  userId: string,
  name: string = 'Default'
): Promise<{ api_key: string; key_prefix: string; key_id: string }> {
  const { randomBytes } = await import('crypto');
  const random = randomBytes(16).toString('hex'); // 32 hex chars
  const apiKey = `ih_live_${random}`;
  const keyPrefix = apiKey.slice(0, 8);
  const keyHash = createHash('sha256').update(apiKey).digest('hex');

  const { data, error } = await supabaseAdmin
    .from('api_keys')
    .insert({
      user_id: userId,
      key_hash: keyHash,
      key_prefix: keyPrefix,
      name,
    })
    .select('id')
    .single();

  if (error) throw new Error(`Failed to create API key: ${error.message}`);

  return {
    api_key: apiKey,   // plaintext — show once, never stored
    key_prefix: keyPrefix,
    key_id: data.id,
  };
}
```

- [ ] **Step 2: Verify it compiles**

Run: `cd inspirehub-next/apps/web && npx tsc --noEmit src/lib/apiKeyAuth.ts`
Expected: No type errors

- [ ] **Step 3: Commit**

```bash
cd inspirehub-next
git add apps/web/src/lib/apiKeyAuth.ts
git commit -m "feat: add API key auth utility with generate and validate"
```

---

### Task 3: API Key Management Endpoint

**Files:**
- Create: `inspirehub-next/apps/web/src/app/api/v1/api-keys/route.ts`

- [ ] **Step 1: Create the endpoint**

```typescript
/**
 * POST /api/v1/api-keys — Generate a new API key (requires session auth)
 * GET  /api/v1/api-keys — List user's API keys (requires session auth)
 */

import { NextRequest, NextResponse } from 'next/server';
import { createServerSupabaseClient } from '@/lib/supabase/server';
import { generateApiKey } from '@/lib/apiKeyAuth';
import { supabaseAdmin } from '@/lib/supabase';

export async function POST(request: NextRequest) {
  try {
    const supabase = await createServerSupabaseClient();
    const { data: { user }, error } = await supabase.auth.getUser();
    if (error || !user) {
      return NextResponse.json({ error: 'Unauthorized' }, { status: 401 });
    }

    const body = await request.json().catch(() => ({}));
    const name = body.name || 'Default';

    const result = await generateApiKey(user.id, name);

    return NextResponse.json({
      success: true,
      api_key: result.api_key,       // shown once
      key_prefix: result.key_prefix,
      key_id: result.key_id,
      message: 'Save this key — it cannot be retrieved again.',
    });
  } catch (e: any) {
    console.error('API key creation error:', e);
    return NextResponse.json({ error: 'Server error' }, { status: 500 });
  }
}

export async function GET(_request: NextRequest) {
  try {
    const supabase = await createServerSupabaseClient();
    const { data: { user }, error } = await supabase.auth.getUser();
    if (error || !user) {
      return NextResponse.json({ error: 'Unauthorized' }, { status: 401 });
    }

    const { data: keys, error: listError } = await supabaseAdmin
      .from('api_keys')
      .select('id, key_prefix, name, scopes, last_used_at, expires_at, is_active, created_at')
      .eq('user_id', user.id)
      .order('created_at', { ascending: false });

    if (listError) throw listError;

    return NextResponse.json({ success: true, api_keys: keys || [] });
  } catch (e: any) {
    console.error('API key list error:', e);
    return NextResponse.json({ error: 'Server error' }, { status: 500 });
  }
}
```

- [ ] **Step 2: Commit**

```bash
cd inspirehub-next
git add apps/web/src/app/api/v1/api-keys/route.ts
git commit -m "feat: add API key management endpoint (create + list)"
```

---

## Chunk 2: REST API Endpoints (inspirehub-next)

### Task 4: `POST /api/v1/works/upload`

**Files:**
- Create: `inspirehub-next/apps/web/src/app/api/v1/works/upload/route.ts`

- [ ] **Step 1: Create the upload endpoint**

```typescript
/**
 * POST /api/v1/works/upload
 * Upload an HTML file and create a work record.
 * Auth: API key via Authorization header.
 */

import { NextRequest, NextResponse } from 'next/server';
import { randomUUID } from 'crypto';
import { authenticateApiKey } from '@/lib/apiKeyAuth';
import { supabaseAdmin, BUCKET_USER_HTML, getPublicFileUrl } from '@/lib/supabase';

function injectWatermarkSlot(html: string): string {
  const slot = '\n<!-- INSPIREHUB_WATERMARK_SLOT -->\n';
  if (html.includes('</body>')) return html.replace('</body>', `${slot}</body>`);
  if (html.includes('</html>')) return html.replace('</html>', `${slot}</html>`);
  return html + slot;
}

export async function POST(request: NextRequest) {
  try {
    const apiUser = await authenticateApiKey(request);
    if (!apiUser) {
      return NextResponse.json({ error: 'Invalid or missing API key' }, { status: 401 });
    }
    if (!apiUser.scopes.includes('works:write')) {
      return NextResponse.json({ error: 'Insufficient scope: works:write required' }, { status: 403 });
    }

    const formData = await request.formData();
    const file = formData.get('file') as File | null;
    const title = (formData.get('title') as string) || null;
    const prompt = (formData.get('prompt') as string) || null;

    if (!file) {
      return NextResponse.json({ error: 'Missing file field' }, { status: 400 });
    }

    const arrayBuffer = await file.arrayBuffer();
    let htmlContent = Buffer.from(arrayBuffer).toString('utf-8');

    // Validate HTML
    if (!htmlContent.includes('<!DOCTYPE') && !htmlContent.includes('<html')) {
      return NextResponse.json({ error: 'Invalid HTML: must contain <!DOCTYPE or <html>' }, { status: 400 });
    }

    // Inject watermark slot
    htmlContent = injectWatermarkSlot(htmlContent);
    const buffer = Buffer.from(htmlContent, 'utf-8');

    // Upload to storage
    const fileId = randomUUID();
    const objectPath = `${apiUser.id}/${fileId}.html`;

    const { error: uploadError } = await supabaseAdmin.storage
      .from(BUCKET_USER_HTML)
      .upload(objectPath, buffer, {
        contentType: 'text/html',
        cacheControl: '3600',
        upsert: false,
      });

    if (uploadError) {
      console.error('Storage upload error:', uploadError);
      return NextResponse.json({ error: 'Upload failed' }, { status: 500 });
    }

    const fileUrl = getPublicFileUrl(BUCKET_USER_HTML, objectPath);

    // Create work record
    const { data: work, error: workError } = await supabaseAdmin
      .from('works')
      .insert({
        user_id: apiUser.id,
        file_url: fileUrl,
        file_path: objectPath,
        title: title || file.name?.replace(/\.html?$/i, '') || `Work ${Date.now()}`,
        prompt: prompt,
        status: 'draft',
        progress: 100,
      })
      .select('id, status, file_url, title')
      .single();

    if (workError) {
      console.error('Work creation error:', workError);
      return NextResponse.json({ error: 'Failed to create work record' }, { status: 500 });
    }

    return NextResponse.json({
      success: true,
      work_id: work.id,
      file_url: work.file_url,
      title: work.title,
      status: work.status,
    });
  } catch (e: any) {
    console.error('Upload handler error:', e);
    return NextResponse.json({ error: 'Server error' }, { status: 500 });
  }
}
```

- [ ] **Step 2: Commit**

```bash
cd inspirehub-next
git add apps/web/src/app/api/v1/works/upload/route.ts
git commit -m "feat: add POST /api/v1/works/upload endpoint"
```

---

### Task 5: `POST /api/v1/works/:id/publish`

**Files:**
- Create: `inspirehub-next/apps/web/src/app/api/v1/works/[id]/publish/route.ts`

- [ ] **Step 1: Create the publish endpoint**

```typescript
/**
 * POST /api/v1/works/:id/publish
 * Publish a draft work to a subdomain.
 * Auth: API key via Authorization header.
 */

import { NextRequest, NextResponse } from 'next/server';
import { authenticateApiKey } from '@/lib/apiKeyAuth';
import { supabaseAdmin } from '@/lib/supabase';

export async function POST(
  request: NextRequest,
  { params }: { params: Promise<{ id: string }> }
) {
  try {
    const apiUser = await authenticateApiKey(request);
    if (!apiUser) {
      return NextResponse.json({ error: 'Invalid or missing API key' }, { status: 401 });
    }
    if (!apiUser.scopes.includes('works:write')) {
      return NextResponse.json({ error: 'Insufficient scope' }, { status: 403 });
    }

    const { id: workId } = await params;
    const body = await request.json().catch(() => ({}));

    // Verify work exists and belongs to user
    const { data: work, error: workError } = await supabaseAdmin
      .from('works')
      .select('id, user_id, status, title')
      .eq('id', workId)
      .single();

    if (workError || !work) {
      return NextResponse.json({ error: 'Work not found' }, { status: 404 });
    }
    if (work.user_id !== apiUser.id) {
      return NextResponse.json({ error: 'Forbidden' }, { status: 403 });
    }

    // Resolve subdomain
    let subdomainId = body.subdomain_id;
    if (!subdomainId) {
      // Use primary subdomain
      const { data: primarySub } = await supabaseAdmin
        .from('subdomains')
        .select('id')
        .eq('user_id', apiUser.id)
        .eq('is_primary', true)
        .eq('is_active', true)
        .single();

      if (!primarySub) {
        return NextResponse.json({
          error: 'No subdomain available. Create one at inspirehub.ai first.',
        }, { status: 400 });
      }
      subdomainId = primarySub.id;
    }

    // Resolve path (slug)
    const path = body.path || slugify(work.title || `work-${workId}`);

    // Check path availability
    const { data: existing } = await supabaseAdmin
      .from('works')
      .select('id')
      .eq('subdomain_id', subdomainId)
      .eq('path', path)
      .neq('status', 'removed')
      .neq('id', workId);

    if (existing && existing.length > 0) {
      return NextResponse.json({
        error: `Path "${path}" is already in use on this subdomain`,
      }, { status: 409 });
    }

    // Build metadata
    const metadata: Record<string, any> = {};
    if (body.seo_title || body.seo_description) {
      metadata.seo = {
        title: body.seo_title || work.title,
        description: body.seo_description || '',
      };
      metadata.og = {
        title: body.seo_title || work.title,
        description: body.seo_description || '',
      };
    }

    // Update work to pending
    const updateData: Record<string, any> = {
      status: 'pending',
      published_at: new Date().toISOString(),
      subdomain_id: subdomainId,
      path,
      review_note: null,
      reviewed_at: null,
    };
    if (Object.keys(metadata).length > 0) {
      updateData.metadata = metadata;
    }

    const { data: updated, error: updateError } = await supabaseAdmin
      .from('works')
      .update(updateData)
      .eq('id', workId)
      .select('id, status, path, subdomain_id')
      .single();

    if (updateError) {
      console.error('Publish error:', updateError);
      return NextResponse.json({ error: 'Failed to publish' }, { status: 500 });
    }

    // Build preview URL
    const { data: subdomain } = await supabaseAdmin
      .from('subdomains')
      .select('subdomain, domain_suffix')
      .eq('id', subdomainId)
      .single();

    const previewUrl = subdomain
      ? `https://${subdomain.subdomain}.${subdomain.domain_suffix}/${path}`
      : null;

    return NextResponse.json({
      success: true,
      work_id: updated.id,
      status: updated.status,
      path: updated.path,
      preview_url: previewUrl,
    });
  } catch (e: any) {
    console.error('Publish handler error:', e);
    return NextResponse.json({ error: 'Server error' }, { status: 500 });
  }
}

function slugify(text: string): string {
  return text
    .toLowerCase()
    .replace(/[^a-z0-9\u4e00-\u9fff]+/g, '-')
    .replace(/^-|-$/g, '')
    .slice(0, 60) || 'untitled';
}
```

- [ ] **Step 2: Commit**

```bash
cd inspirehub-next
git add apps/web/src/app/api/v1/works/\[id\]/publish/route.ts
git commit -m "feat: add POST /api/v1/works/:id/publish endpoint"
```

---

### Task 6: `GET /api/v1/works/:id` and `GET /api/v1/subdomains`

**Files:**
- Create: `inspirehub-next/apps/web/src/app/api/v1/works/[id]/route.ts`
- Create: `inspirehub-next/apps/web/src/app/api/v1/subdomains/route.ts`

- [ ] **Step 1: Create the work status endpoint**

```typescript
// apps/web/src/app/api/v1/works/[id]/route.ts
/**
 * GET /api/v1/works/:id — Check work status
 * Auth: API key
 */

import { NextRequest, NextResponse } from 'next/server';
import { authenticateApiKey } from '@/lib/apiKeyAuth';
import { supabaseAdmin } from '@/lib/supabase';

export async function GET(
  request: NextRequest,
  { params }: { params: Promise<{ id: string }> }
) {
  try {
    const apiUser = await authenticateApiKey(request);
    if (!apiUser) {
      return NextResponse.json({ error: 'Invalid or missing API key' }, { status: 401 });
    }

    const { id: workId } = await params;

    const { data: work, error } = await supabaseAdmin
      .from('works')
      .select('id, status, file_url, title, path, subdomain_id, published_at, review_note, created_at')
      .eq('id', workId)
      .eq('user_id', apiUser.id)
      .single();

    if (error || !work) {
      return NextResponse.json({ error: 'Work not found' }, { status: 404 });
    }

    // Build preview URL if published
    let preview_url = null;
    if (work.subdomain_id && work.path) {
      const { data: sub } = await supabaseAdmin
        .from('subdomains')
        .select('subdomain, domain_suffix')
        .eq('id', work.subdomain_id)
        .single();
      if (sub) {
        preview_url = `https://${sub.subdomain}.${sub.domain_suffix}/${work.path}`;
      }
    }

    return NextResponse.json({
      work_id: work.id,
      status: work.status,
      title: work.title,
      file_url: work.file_url,
      preview_url,
      published_at: work.published_at,
      review_note: work.review_note,
      created_at: work.created_at,
    });
  } catch (e: any) {
    console.error('Work status error:', e);
    return NextResponse.json({ error: 'Server error' }, { status: 500 });
  }
}
```

- [ ] **Step 2: Create the subdomains endpoint**

```typescript
// apps/web/src/app/api/v1/subdomains/route.ts
/**
 * GET /api/v1/subdomains — List user's subdomains
 * Auth: API key
 */

import { NextRequest, NextResponse } from 'next/server';
import { authenticateApiKey } from '@/lib/apiKeyAuth';
import { supabaseAdmin } from '@/lib/supabase';

export async function GET(request: NextRequest) {
  try {
    const apiUser = await authenticateApiKey(request);
    if (!apiUser) {
      return NextResponse.json({ error: 'Invalid or missing API key' }, { status: 401 });
    }

    const { data: subdomains, error } = await supabaseAdmin
      .from('subdomains')
      .select('id, subdomain, domain_suffix, name, is_primary, is_active')
      .eq('user_id', apiUser.id)
      .eq('is_active', true)
      .order('is_primary', { ascending: false });

    if (error) throw error;

    return NextResponse.json({
      success: true,
      subdomains: subdomains || [],
    });
  } catch (e: any) {
    console.error('Subdomains list error:', e);
    return NextResponse.json({ error: 'Server error' }, { status: 500 });
  }
}
```

- [ ] **Step 3: Commit**

```bash
cd inspirehub-next
git add apps/web/src/app/api/v1/works/\[id\]/route.ts apps/web/src/app/api/v1/subdomains/route.ts
git commit -m "feat: add GET /api/v1/works/:id and GET /api/v1/subdomains endpoints"
```

---

## Chunk 3: The Skill (skills repo)

### Task 7: `scripts/publish.py` helper

**Files:**
- Create: `skills/skills/inspirehub-publish/scripts/publish.py`

- [ ] **Step 1: Create the publish script**

```python
#!/usr/bin/env python3
"""InspireHub publish helper — upload and publish HTML files via API."""

import argparse
import json
import os
import sys
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from urllib.parse import urljoin
import mimetypes


def load_config() -> dict:
    """Load config from env vars and ~/.inspirehub/config.json."""
    config = {"api_url": "https://inspirehub.ai"}

    config_path = Path.home() / ".inspirehub" / "config.json"
    if config_path.exists():
        with open(config_path) as f:
            file_config = json.load(f)
            config.update(file_config)

    # Env vars override file config
    if os.environ.get("INSPIREHUB_API_KEY"):
        config["api_key"] = os.environ["INSPIREHUB_API_KEY"]
    if os.environ.get("INSPIREHUB_API_URL"):
        config["api_url"] = os.environ["INSPIREHUB_API_URL"]

    return config


def api_request(method: str, path: str, config: dict, *,
                data: bytes | None = None,
                json_body: dict | None = None,
                content_type: str | None = None) -> dict:
    """Make an authenticated API request."""
    url = urljoin(config["api_url"].rstrip("/") + "/", path.lstrip("/"))
    headers = {"Authorization": f"Bearer {config['api_key']}"}

    if json_body is not None:
        data = json.dumps(json_body).encode()
        headers["Content-Type"] = "application/json"
    elif content_type:
        headers["Content-Type"] = content_type

    req = Request(url, data=data, headers=headers, method=method)
    try:
        with urlopen(req, timeout=60) as resp:
            return json.loads(resp.read())
    except HTTPError as e:
        body = e.read().decode()
        try:
            err = json.loads(body)
        except json.JSONDecodeError:
            err = {"error": body}
        print(f"Error {e.code}: {err.get('error', body)}", file=sys.stderr)
        sys.exit(1)


def upload_file(file_path: str, config: dict, *,
                title: str | None = None,
                prompt: str | None = None) -> dict:
    """Upload an HTML file via multipart/form-data."""
    import uuid
    boundary = uuid.uuid4().hex
    path = Path(file_path)

    if not path.exists():
        print(f"Error: File not found: {file_path}", file=sys.stderr)
        sys.exit(1)

    html_content = path.read_bytes()

    # Validate HTML
    text = html_content.decode("utf-8", errors="ignore")
    if "<!DOCTYPE" not in text and "<html" not in text:
        print("Error: File does not appear to be valid HTML", file=sys.stderr)
        sys.exit(1)

    # Build multipart body
    parts = []

    parts.append(
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{path.name}"\r\n'
        f"Content-Type: text/html\r\n\r\n"
    )
    parts.append(html_content)
    parts.append(b"\r\n")

    if title:
        parts.append(
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="title"\r\n\r\n'
            f"{title}\r\n"
        )

    if prompt:
        parts.append(
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="prompt"\r\n\r\n'
            f"{prompt}\r\n"
        )

    parts.append(f"--{boundary}--\r\n")

    body = b""
    for part in parts:
        body += part.encode() if isinstance(part, str) else part

    url = urljoin(config["api_url"].rstrip("/") + "/", "api/v1/works/upload")
    headers = {
        "Authorization": f"Bearer {config['api_key']}",
        "Content-Type": f"multipart/form-data; boundary={boundary}",
    }

    req = Request(url, data=body, headers=headers, method="POST")
    try:
        with urlopen(req, timeout=120) as resp:
            return json.loads(resp.read())
    except HTTPError as e:
        err_body = e.read().decode()
        print(f"Upload error {e.code}: {err_body}", file=sys.stderr)
        sys.exit(1)


def publish_work(work_id: str, config: dict, **kwargs) -> dict:
    """Publish a work to a subdomain."""
    body = {k: v for k, v in kwargs.items() if v is not None}
    return api_request("POST", f"api/v1/works/{work_id}/publish",
                       config, json_body=body)


def get_subdomains(config: dict) -> list:
    """List user's subdomains."""
    result = api_request("GET", "api/v1/subdomains", config)
    return result.get("subdomains", [])


def get_work_status(work_id: str, config: dict) -> dict:
    """Check work status."""
    return api_request("GET", f"api/v1/works/{work_id}", config)


def main():
    parser = argparse.ArgumentParser(description="Upload and publish HTML to InspireHub")
    sub = parser.add_subparsers(dest="command", required=True)

    # upload command
    up = sub.add_parser("upload", help="Upload an HTML file")
    up.add_argument("file", help="Path to HTML file")
    up.add_argument("--title", help="Work title")
    up.add_argument("--prompt", help="Work description")

    # publish command
    pub = sub.add_parser("publish", help="Publish a work")
    pub.add_argument("work_id", help="Work ID to publish")
    pub.add_argument("--path", help="URL path/slug")
    pub.add_argument("--subdomain-id", help="Subdomain ID")
    pub.add_argument("--seo-title", help="SEO title")
    pub.add_argument("--seo-description", help="SEO description")

    # upload-and-publish command
    uap = sub.add_parser("upload-and-publish", help="Upload and publish in one step")
    uap.add_argument("file", help="Path to HTML file")
    uap.add_argument("--title", help="Work title")
    uap.add_argument("--prompt", help="Work description")
    uap.add_argument("--path", help="URL path/slug")
    uap.add_argument("--subdomain-id", help="Subdomain ID")

    # status command
    st = sub.add_parser("status", help="Check work status")
    st.add_argument("work_id", help="Work ID")

    # subdomains command
    sub.add_parser("subdomains", help="List your subdomains")

    args = parser.parse_args()
    config = load_config()

    if "api_key" not in config:
        print("Error: No API key found.", file=sys.stderr)
        print("Set INSPIREHUB_API_KEY env var or create ~/.inspirehub/config.json", file=sys.stderr)
        print('  {"api_key": "ih_live_..."}', file=sys.stderr)
        sys.exit(1)

    if args.command == "upload":
        result = upload_file(args.file, config, title=args.title, prompt=args.prompt)
        print(json.dumps(result, indent=2))

    elif args.command == "publish":
        result = publish_work(args.work_id, config,
                              path=args.path,
                              subdomain_id=args.subdomain_id,
                              seo_title=args.seo_title,
                              seo_description=args.seo_description)
        print(json.dumps(result, indent=2))

    elif args.command == "upload-and-publish":
        up_result = upload_file(args.file, config, title=args.title, prompt=args.prompt)
        print(f"Uploaded: {up_result['work_id']}")
        pub_result = publish_work(up_result["work_id"], config,
                                  path=args.path,
                                  subdomain_id=args.subdomain_id)
        print(json.dumps(pub_result, indent=2))

    elif args.command == "status":
        result = get_work_status(args.work_id, config)
        print(json.dumps(result, indent=2))

    elif args.command == "subdomains":
        subs = get_subdomains(config)
        for s in subs:
            primary = " (primary)" if s.get("is_primary") else ""
            print(f"  {s['subdomain']}.{s['domain_suffix']}{primary}  id={s['id']}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Make it executable**

Run: `chmod +x skills/skills/inspirehub-publish/scripts/publish.py`

- [ ] **Step 3: Commit**

```bash
git add skills/inspirehub-publish/scripts/publish.py
git commit -m "feat: add publish.py helper script for InspireHub API"
```

---

### Task 8: `inspirehub-publish` SKILL.md

**Files:**
- Create: `skills/skills/inspirehub-publish/SKILL.md`

- [ ] **Step 1: Create the skill**

```markdown
---
name: inspirehub-publish
description: Use when the user wants to upload and publish an HTML file to InspireHub. Triggers on requests like "publish this to InspireHub", "upload to InspireHub", "deploy this page", or "put this live on my site".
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
```

- [ ] **Step 2: Commit**

```bash
git add skills/inspirehub-publish/
git commit -m "feat: add inspirehub-publish skill with SKILL.md and publish.py"
```

---

## Summary

| Task | Component | Location |
|------|-----------|----------|
| 1 | `api_keys` migration | `inspirehub-next/supabase/migrations/` |
| 2 | API key auth utility | `inspirehub-next/apps/web/src/lib/apiKeyAuth.ts` |
| 3 | Key management endpoint | `inspirehub-next/apps/web/src/app/api/v1/api-keys/route.ts` |
| 4 | Upload endpoint | `inspirehub-next/apps/web/src/app/api/v1/works/upload/route.ts` |
| 5 | Publish endpoint | `inspirehub-next/apps/web/src/app/api/v1/works/[id]/publish/route.ts` |
| 6 | Status + subdomains endpoints | `inspirehub-next/apps/web/src/app/api/v1/works/[id]/route.ts` + `subdomains/route.ts` |
| 7 | Publish helper script | `skills/skills/inspirehub-publish/scripts/publish.py` |
| 8 | Skill definition | `skills/skills/inspirehub-publish/SKILL.md` |
