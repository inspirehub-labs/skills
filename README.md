# InspireHub Skills

Agent Skills for Claude — folders of instructions, scripts, and resources that Claude loads dynamically to improve performance on specialized tasks.

## Repository Structure

```
skills/                    # Skill implementations
├── <skill-name>/
│   ├── SKILL.md           # Required: metadata + instructions
│   ├── scripts/           # Optional: executable code
│   ├── references/        # Optional: documentation
│   └── assets/            # Optional: templates, resources
spec/                      # Agent Skills specification reference
template/                  # Skill template for creating new skills
```

## Creating a Skill

1. Copy `template/` to `skills/<your-skill-name>/`
2. Edit `SKILL.md` with your skill's metadata and instructions
3. Add scripts, references, or assets as needed

### SKILL.md Format

```markdown
---
name: my-skill-name
description: What this skill does and when to use it.
---

# Instructions

Step-by-step instructions for Claude to follow.
```

### Frontmatter Fields

| Field           | Required | Description                                      |
| --------------- | -------- | ------------------------------------------------ |
| `name`          | Yes      | Lowercase, hyphens only. Max 64 chars.           |
| `description`   | Yes      | What the skill does + when to use it. Max 1024.  |
| `license`       | No       | License name or reference.                       |
| `compatibility` | No       | Environment requirements. Max 500 chars.         |
| `metadata`      | No       | Arbitrary key-value pairs.                       |
| `allowed-tools` | No       | Space-delimited pre-approved tools.              |

### Progressive Disclosure

1. **Metadata** (~100 tokens): `name` and `description` loaded at startup
2. **Instructions** (< 5000 tokens): Full `SKILL.md` body loaded on activation
3. **Resources** (as needed): Files in `scripts/`, `references/`, `assets/` loaded on demand

Keep `SKILL.md` under 500 lines. Move detailed reference material to separate files.

## Naming Rules

- Lowercase letters, numbers, and hyphens only
- Must not start/end with a hyphen
- No consecutive hyphens
- Directory name must match `name` field

## License

Apache-2.0
