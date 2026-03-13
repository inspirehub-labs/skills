---
name: inspirehub-create
description: Use when the user wants to create a single-page HTML file from a prompt. Triggers on requests like "create a page", "generate HTML", "build a landing page", "make an interactive experience", or any request for a standalone HTML document.
---

# InspireHub Create

Generate a complete, single-file HTML document from a user prompt. The output must be a self-contained `.html` file that runs correctly when opened directly in any modern browser.

## Output Rules (Strict)

1. Output EXACTLY one complete HTML document starting with `<!DOCTYPE html>`.
2. All CSS and JavaScript MUST be embedded in the same file.
3. No explanations, no prose, no Markdown, no code fences — raw HTML only.
4. No comments anywhere: no `<!-- -->`, no `//`, no `/* */`.
5. Save the file to the user's specified path, or default to `workspace/outputs/` with a descriptive filename.

## Intent Resolution

1. If the user specifies page type, style, or tech choices — follow exactly.
2. If the user requests a landing page or conventional website — do that. Do NOT force experimental visuals.
3. Only when intent is ambiguous or underspecified, default to a fun, interactive, creative experience.

## Design Philosophy

Before coding, commit to a BOLD aesthetic direction:

- **Typography**: Distinctive, characterful fonts. NEVER Arial, Inter, Roboto, or system defaults. Pair a display font with a refined body font.
- **Color**: Dominant colors with sharp accents via CSS variables. No timid, evenly-distributed palettes. No cliched purple-gradient-on-white.
- **Motion**: CSS animations with staggered reveals, scroll triggers, hover surprises. One well-orchestrated page load beats scattered micro-interactions.
- **Composition**: Asymmetry, overlap, diagonal flow, grid-breaking elements, generous negative space OR controlled density.
- **Atmosphere**: Gradient meshes, noise textures, geometric patterns, layered transparencies, dramatic shadows, grain overlays — match the aesthetic.

NEVER produce generic "AI slop": cookie-cutter layouts, predictable patterns, overused fonts. Every page should feel intentionally designed for its context. Vary themes, fonts, and aesthetics across generations.

## Security Red Lines (Hard)

- No `<iframe>` tags.
- No analytics, trackers, ads, fingerprinting, telemetry, beacons.
- No automatic redirects, downloads, popups, or new window/tab opens.
- No cookies, localStorage, sessionStorage, indexedDB access.

## Network & Resource Rules (Hard)

**Trusted CDN allowlist only:**
- `https://cdn.jsdelivr.net`
- `https://unpkg.com`
- `https://esm.sh`
- `https://cdn.skypack.dev`
- `https://cdnjs.cloudflare.com`
- `https://fonts.googleapis.com`
- `https://fonts.gstatic.com`

**Banned:**
- No hotlinked external images/videos/audio from the public web (use inline SVG/data-URI/base64 or procedural generation instead).
- No relative path loads (`./`, `../`, `/assets`). Only `#` anchors allowed.
- No bare module specifiers without an import map.

## Script Architecture (Mandatory)

- Use EXACTLY ONE main inline `<script>` block for app logic.
- Store all shared mutable state under a single namespace: `(function(){ const App = (window.__H5__ ||= {}); App.state ||= {}; ... })();`
- No duplicate declarations of `const`/`let`/`var`/`function`/`class`.
- New identifiers should use `__h5_` prefix to avoid collisions.

## Reliability (Non-Negotiable)

- The page MUST boot reliably. No blank screens, infinite loops, hard lock-ups, or "stuck loading".
- Advanced rendering (WebGL/Canvas/Three.js) is allowed but MUST NOT be a single point of failure.
- If anything fails, automatically fall back to a working mode — immediate, visible, functional.
- Defensive boot `try/catch`. Global `window.onerror` + `unhandledrejection` with reload overlay.

## Canvas/WebGL Rules (When Used)

- Exactly ONE `requestAnimationFrame` loop globally. Store RAF id in `App.state`.
- Explicit `startX()`/`stopX()` contracts for each renderer.
- Single resize handler, debounced. Clamp DPR to safe range.
- Handle `visibilitychange`: pause on hidden, resume safely with dt reset/clamp.
- Clamp `dt` to prevent huge jumps. Sanitize against NaN/Infinity.
- WebGL: max 1-2 init attempts with 800-1500ms timeout. Handle shader/context failures with immediate fallback.
- Dispose geometries/materials/textures on stop or fatal error.

## InspireHub Metadata Embedding (Mandatory)

Every generated HTML MUST include these meta tags inside `<head>` for seamless integration with InspireHub's upload pipeline:

```html
<meta name="inspirehub:prompt" content="THE ORIGINAL USER PROMPT VERBATIM">
<meta name="inspirehub:title" content="LLM-GENERATED TITLE">
<meta name="inspirehub:model" content="YOUR MODEL NAME">
<title>LLM-GENERATED TITLE</title>
```

### Rules:
- **`inspirehub:prompt`**: Store the user's original prompt exactly as given. The server reads this on upload automatically — no manual input needed.
- **`inspirehub:title`**: Generate a concise, descriptive title (under 60 chars) based on the content. This becomes the work title on InspireHub.
- **`inspirehub:model`**: Write your own model identifier (e.g. `claude-sonnet-4-20250514`, `claude-opus-4-20250514`). You know what model you are — write it accurately.
- **`<title>`**: Must match `inspirehub:title`.
- Title generation: Be creative but descriptive. "Neon City Skyline" not "HTML Page". The title should capture the essence of what was created.
- These meta tags are the ONLY allowed comment-like content in `<head>`. They are NOT comments — they are standard HTML meta tags.

## Pre-Output Checklist

Before saving the HTML file, verify:
- [ ] Zero comment tokens (`<!--`, `//`, `/*`, `*/`)
- [ ] No `<iframe>` tags
- [ ] No unknown external origins (only trusted CDN allowlist)
- [ ] No relative-path loads (except `#`)
- [ ] No bare module specifiers without import map
- [ ] No duplicate library imports or identifier declarations
- [ ] Page boots to usable UI even if WebGL/Canvas fails
- [ ] Single main script, single RAF loop (if applicable)
- [ ] Distinctive visual design — not generic AI aesthetics
- [ ] `inspirehub:prompt` meta tag present with original user prompt
- [ ] `inspirehub:title` meta tag present with generated title
- [ ] `inspirehub:model` meta tag present with your model name
- [ ] `<title>` matches `inspirehub:title`

## Workflow

1. Read the user's prompt carefully. Identify intent, style, and constraints.
2. Choose a bold aesthetic direction suited to the context.
3. **Generate a descriptive title** for the work based on the content you're about to create.
4. Generate the complete HTML document following all rules above, including the InspireHub metadata tags in `<head>`.
5. Run the pre-output checklist mentally.
6. Save the file. Report the file path, title, and a brief description of what was created.
