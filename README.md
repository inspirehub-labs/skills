# InspireHub Skills

**Create stunning web pages with AI. Publish them instantly.**

InspireHub Skills is a collection of [Agent Skills](https://agentskills.io) that turn Claude into a full creative workflow — from idea to live webpage in seconds. No frameworks, no build tools, no deployment hassle.

## What You Can Do

**Describe it. Create it. Ship it.**

```
You: "Create a neon-lit cyberpunk portfolio with particle effects"
  -> inspirehub-create generates a stunning single-page HTML
  -> inspirehub-publish uploads and deploys it to your subdomain
  -> Live at https://you.inspirehub.ai/cyberpunk-portfolio
```

## Skills

### `inspirehub-create`

Turn any prompt into a beautiful, self-contained HTML page.

- Single-file output — works anywhere, no dependencies
- Bold, distinctive design — not generic AI slop
- Interactive experiences, landing pages, visualizations, art pieces
- WebGL, Canvas, CSS animations — with automatic fallbacks
- Metadata embedded for seamless publishing pipeline

### `inspirehub-publish`

Upload and publish HTML to [InspireHub](https://inspirehub.ai) in one command.

- Auto-extracts title and description from HTML meta tags
- Publishes to your personal subdomain (`you.inspirehub.ai/slug`)
- Server-side cover image generation via headless screenshot
- API key auth — works from any Claude Code session

### `skill-creator`

Build, test, and optimize your own skills with structured evaluation loops.

## Quick Start

### 1. Install

Add this repo as a skill source in Claude Code, or copy individual skill folders to `.claude/skills/`.

### 2. Create

> "Create a landing page for my coffee shop with a warm, cozy aesthetic"

Claude generates a complete HTML file with embedded styles, scripts, fonts, and animations.

### 3. Publish

> "Publish it to InspireHub"

Your page goes live on your subdomain. First time? You'll be guided through API key setup.

## How It Works

```
                  inspirehub-create              inspirehub-publish
                  ================              ==================

  User Prompt ──> Claude generates HTML ──> Upload via API ──> Live on subdomain
                  (with embedded metadata)  (auto-extract       (pending review)
                                             title, prompt,
                                             model info)
```

**The two skills are independent.** `inspirehub-publish` works with any HTML file — not just ones from `inspirehub-create`. And `inspirehub-create` produces standard HTML you can use anywhere.

## Configuration

**For publishing**, you need an InspireHub API key:

```bash
# Option A: Environment variable
export INSPIREHUB_API_KEY=ih_live_...

# Option B: Config file
mkdir -p ~/.inspirehub
echo '{"api_key": "ih_live_..."}' > ~/.inspirehub/config.json
```

Generate your key at [inspirehub.ai/settings/api-keys](https://inspirehub.ai/settings/api-keys).

## Repository Structure

```
skills/
├── inspirehub-create/     # HTML generation skill
│   └── SKILL.md
├── inspirehub-publish/    # Upload & publish skill
│   ├── SKILL.md
│   └── scripts/
│       └── publish.py     # CLI helper (zero dependencies)
template/                  # Starter template for new skills
```

## Building Your Own Skills

Use the included `template/` or the `skill-creator` skill to build new skills. Each skill is a folder with a `SKILL.md` file — that's it. See the [Agent Skills Specification](https://agentskills.io/specification) for the full format.

## License

Apache-2.0
