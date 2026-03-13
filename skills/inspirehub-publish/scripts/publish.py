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
import uuid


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
    up.add_argument("--title", help="Work title (auto-extracted from HTML if omitted)")
    up.add_argument("--prompt", help="Work description (auto-extracted from HTML if omitted)")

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
    uap.add_argument("--title", help="Work title (auto-extracted from HTML if omitted)")
    uap.add_argument("--prompt", help="Work description (auto-extracted from HTML if omitted)")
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
                              subdomain_id=getattr(args, 'subdomain_id', None),
                              seo_title=getattr(args, 'seo_title', None),
                              seo_description=getattr(args, 'seo_description', None))
        print(json.dumps(result, indent=2))

    elif args.command == "upload-and-publish":
        up_result = upload_file(args.file, config, title=args.title, prompt=args.prompt)
        print(f"Uploaded: {up_result['work_id']}")
        pub_result = publish_work(up_result["work_id"], config,
                                  path=args.path,
                                  subdomain_id=getattr(args, 'subdomain_id', None))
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
