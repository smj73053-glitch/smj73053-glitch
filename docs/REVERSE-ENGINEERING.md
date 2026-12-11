# Reverse engineering notes — GitSkins "Pixel Studio"

Source page: <https://www.gitskins.com/templates/pixel-studio>
Target profile: `smj73053-glitch`

These notes record what the original template does and how this repository
rebuilds it. **No GitSkins asset is copied.** The SVGs in `assets/` are drawn
from scratch by `scripts/generate.py`; the original artwork was used only as a
reference for layout and behaviour.

## What the original is

GitSkins README Studio is a Next.js (vinext RSC) app. The public template page
exposes a live preview with `@antfu`, and the builder fetches pre-rendered
markdown:

```
GET /api/onboarding/templates?username=<u>&template=pixel-studio
```

The returned markdown is GitHub-flavoured Markdown plus `<picture>` blocks.
Each section is an animated SVG served by:

```
GET /api/section/<section-id>?username=<u>&mode=light|dark&v=<date>
```

Template facts (observed 2026-12-11):

| Field | Value |
| --- | --- |
| id | `pixel-studio` |
| label | Pixel Studio |
| pricing | Pro / paid |
| animated | true |
| theme | github-dark |
| sections | `pixel-room` (header), `studio-about`, `pixel-hud`, `pixel-header`, `pixel-card`, `studio-log` |
| sizes | room 880×448, about 880×230, hud 880×84, header 880×44, card 430×168, log 880×264 |

Every preview SVG contains a semi-transparent overlay:

```
aria-label="Pro preview: unlock this template at gitskins.com"
```

The published `smj73053-glitch/smj73053-glitch` README was built from those
watermarked preview URLs. The original is preserved at
`docs/original-gitskins-README.md`.

## What this rebuild does

A clean-room implementation with the same section contract and a similar
pixel-room idea, but original geometry, palette and code:

- `pixel-room-dark/light.svg` — pixel room: window with live weather, monitor
  scrolling recent commits, language bookshelf, plant, sleeping cat.
- `studio-about-dark/light.svg` — generated pixel avatar, name, bio, meta.
- `pixel-hud-dark/light.svg` — contributions / PRs (or repos) / stars / streak
  as hand-drawn 3×5 pixel digits.
- `pixel-header-dark/light.svg` — section heading (currently `> Projects`).
- `pixel-card-<n>-dark/light.svg` — one card per top repository.
- `studio-log-dark/light.svg` — last 26 weeks of contributions, current and
  best streak, year total.

Light and dark variants are emitted; the README selects them with
`<picture><source media="(prefers-color-scheme: light)">`, so GitHub switches
without JavaScript. All animation is CSS inside the SVG, with
`prefers-reduced-motion: reduce` support.

## Data sources (all public)

| Data | Source | Token |
| --- | --- | --- |
| profile, repos, stars, followers | GitHub REST | optional |
| exact PR count + contribution calendar | GitHub GraphQL | yes |
| contribution calendar (fallback) | `github.com/users/<u>/contributions` HTML | no |
| language breakdown | GitHub REST `/languages` | optional |
| recent commit messages | public events, then repo commits | optional |
| weather | Open-Meteo geocoding + forecast | no |

`GITHUB_TOKEN` is supplied by the workflow. Without it, the script still runs:
it scrapes the public contribution calendar and shows `PUBLIC REPOS` instead of
`PULL REQUESTS`.

## Design tokens

```text
dark      bg #05070a   panel #151b23   border #262c36   text #f0f6fc
muted     #9198a1      accent #4ade80  green  #3fb950
light     bg #f6f8fa   panel #ffffff   border #d0d7de   text #1f2328
muted     #59636e      accent #1a7f37
```

Pixel type: the numeric HUD is drawn as rectangles (3×5 glyphs), because
GitHub renders README SVGs in an image sandbox that blocks webfonts. Body text
uses the system UI font, labels use the system monospace stack.

## Limits and gotchas

- GitHub proxies README images through camo and caches by URL. The README adds
  `?v=YYYYMMDD`, regenerated daily, to bust the cache.
- The contribution HTML fallback is a scrape; it can change. The GraphQL path
  in the Action is the stable one.
- Weather is fetched at generation time, not live. The workflow refreshes it
  once a day (cron `17 3 * * *`). Run the workflow manually for a refresh.
- SVG animations do not run in every client (for example, some markdown
  renderers and email clients). The static frame remains readable.
- The profile repository must be public and named exactly like the username
  for the README to appear on the profile.

## Customize

Edit `config.json`:

```json
{
  "username": "smj73053-glitch",
  "repo": "smj73053-glitch/smj73053-glitch",
  "branch": "main",
  "name": "Your Name",
  "bio": "One or two lines.",
  "location": "Pune, India",
  "website": "https://example.com",
  "city": "Pune",
  "accent": "#4ade80",
  "max_projects": 4,
  "weeks": 26
}
```

Then run:

```bash
python3 scripts/generate.py
```

Commit `README.md` and `assets/`. The workflow keeps them fresh.

## Legal

This is an independent reimplementation for personal use. The name
"Pixel Studio" and the original template belong to GitSkins. Do not copy the
original SVGs or strip their watermark; this repository does neither. Check
local law and the target project's licence before reverse engineering software
you do not own.
