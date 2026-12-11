# Pixel Studio — Self-Hosted GitHub Profile Skin

A clean-room, watermark-free reimplementation of the GitSkins "Pixel Studio" template. Generates an animated pixel-art profile page from your public GitHub data — no external service, no subscription, no watermark.

![preview-dark](docs/preview-dark.png)

## Features

| Section | Description |
|---------|-------------|
| **Pixel Room** | Animated room: window with live weather, monitor scrolling recent commits, language bookshelf, plant, sleeping cat |
| **About** | Pixel avatar, name, bio, location, followers/repos/stats, links |
| **HUD** | Contributions this year, PRs (or public repos), stars, best streak — drawn as 3×5 pixel digits |
| **Projects** | Top non-fork repos by stars (max 4), with language color, stars, forks |
| **Contribution Log** | Last 26 weeks heatmap, current/best streak, year total |

- **Light & dark modes** via `<picture>` + `prefers-color-scheme`
- **Reduced motion** respected (`prefers-reduced-motion: reduce`)
- **Daily auto-refresh** via GitHub Action (cron `17 3 * * *`)
- **Zero dependencies** — stdlib only, runs in GitHub Actions without `pip install`
- **Cache-busted URLs** (`?v=YYYYMMDD`) so GitHub's camo proxy updates daily

## Quick Start

```bash
# 1. Clone your profile repo (must be named <username>/<username>)
git clone https://github.com/<username>/<username>.git
cd <username>

# 2. Copy this project's files into it (or fork this repo and rename)
#    Required files: scripts/generate.py, config.json, .github/workflows/update.yml

# 3. Edit config.json with your details
cat > config.json <<'EOF'
{
  "username": "your-github-username",
  "repo": "your-github-username/your-github-username",
  "branch": "main",
  "name": "Your Name",
  "bio": "One or two lines about you.",
  "location": "City, Country",
  "website": "https://example.com",
  "city": "Your City",
  "timezone": "Your/Timezone",
  "accent": "#4ade80",
  "max_projects": 4,
  "weeks": 26
}
EOF

# 4. Generate locally (optional, for testing)
python3 scripts/generate.py

# 5. Commit & push
git add -A
git commit -m "feat: add Pixel Studio profile skin"
git push -u origin main
```

The Action runs automatically every day at ~03:17 UTC and on every push to `main`.

## How It Works

```
┌─────────────────────────────────────────────────────────────┐
│                    GitHub Action (daily + push)              │
│  1. Checkout repo                                           │
│  2. Run: python3 scripts/generate.py                        │
│     ├─ Fetch profile, repos, languages (REST API)           │
│     ├─ Fetch contributions + PR count (GraphQL, if token)   │
│     ├─ Scrape contributions calendar (HTML fallback)        │
│     ├─ Fetch recent commits (public events + repo commits)  │
│     ├─ Fetch weather (Open-Meteo, no key)                   │
│     └─ Render 12 SVGs (6 sections × dark/light)             │
│  3. Write README.md + assets/*.svg + assets/data.json       │
│  4. Commit & push if changed                                │
└─────────────────────────────────────────────────────────────┘
```

### Data Sources

| Data | Source | Auth |
|------|--------|------|
| Profile, repos, languages | GitHub REST `/users/:u`, `/repos/:u/:r/languages` | Optional |
| Contributions (exact), PR count | GitHub GraphQL `contributionsCollection` | **Required** |
| Contributions (fallback) | Scrape `github.com/users/:u/contributions` | None |
| Recent commits | `/users/:u/events/public` + `/repos/:u/:r/commits` | Optional |
| Weather | Open-Meteo geocoding + forecast | None |

Without `GITHUB_TOKEN`, the script still works — it shows **PUBLIC REPOS** instead of **PULL REQUESTS** in the HUD.

## Auto-Update

The workflow `.github/workflows/update.yml` handles everything:

```yaml
on:
  schedule:
    - cron: "17 3 * * *"      # daily at 03:17 UTC
  workflow_dispatch:           # manual trigger
  push:
    branches: [main]
    paths:
      - config.json
      - scripts/**
```

- Runs `python3 scripts/generate.py` with `GITHUB_TOKEN`
- Commits with `github-actions[bot]` identity
- Only pushes if files actually changed
- `concurrency: cancel-in-progress` prevents queue buildup

### Manual Refresh

```bash
gh workflow run update.yml -R <username>/<username>
# or visit: https://github.com/<username>/<username>/actions/workflows/update.yml
```

### Instant Update on Push to Other Repos

Want your profile to refresh **immediately** when you push to Farmdesk (or any repo)?

1. **Create a PAT** with `repo` scope: https://github.com/settings/tokens/new
2. **Add it as a secret** named `PROFILE_UPDATE_TOKEN` in the **other repo** (e.g., Farmdesk) → Settings → Secrets → Actions
3. **Copy** `.github/workflows/trigger-profile-update.yml` from this repo to the other repo as `.github/workflows/update-profile.yml`

Now every push to `main`/`master` in Farmdesk triggers your profile rebuild instantly.

The profile workflow listens for `repository_dispatch` events of type `refresh-profile`.

## Customize

Edit `config.json`:

```json
{
  "username": "smj73053-glitch",
  "repo": "smj73053-glitch/smj73053-glitch",
  "branch": "main",
  "name": "Your Name",
  "bio": "TypeScript developer. Working on Farmdesk right now.",
  "location": "Maharashtra, India",
  "website": "",
  "city": "Pune",
  "timezone": "Asia/Kolkata",
  "accent": "#4ade80",
  "max_projects": 4,
  "weeks": 26
}
```

- `city` + `timezone` → weather window
- `accent` → highlight color (green default)
- `weeks` → contribution log width (default 26)
- `max_projects` → project cards shown (default 4)

## Project Structure

```
.
├── .github/workflows/
│   ├── update.yml                 # Daily generation workflow
│   └── trigger-profile-update.yml # Template: copy to OTHER repos for instant updates
├── assets/                        # Generated SVGs + data.json (committed)
│   ├── pixel-room-dark.svg
│   ├── pixel-room-light.svg
│   ├── studio-about-dark.svg
│   ├── studio-about-light.svg
│   ├── pixel-hud-dark.svg
│   ├── pixel-hud-light.svg
│   ├── pixel-header-dark.svg
│   ├── pixel-header-light.svg
│   ├── studio-log-dark.svg
│   ├── studio-log-light.svg
│   ├── pixel-card-0-dark.svg
│   ├── pixel-card-0-light.svg
│   └── data.json                  # Public data snapshot
├── config.json                    # Your settings
├── docs/
│   ├── REVERSE-ENGINEERING.md     # How the original was analyzed
│   ├── original-gitskins-README.md# Backup of old watermarked README
│   ├── preview-dark.png
│   └── preview-light.png
├── LICENSE
├── README.md                      # ← This is your PROFILE README (GitHub shows this)
├── PROJECT_README.md              # ← This file (project documentation)
└── scripts/generate.py            # Single-file generator (stdlib only)
```

## Legal

Independent clean-room reimplementation for personal use. The name "Pixel Studio" and original template belong to GitSkins. **No original assets were copied** — SVGs are generated from scratch using public GitHub data. Check local law before reverse engineering software you don't own.

MIT License — see `LICENSE`.

---

*Generated by `scripts/generate.py` • Updated daily via GitHub Actions*