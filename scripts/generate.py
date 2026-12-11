#!/usr/bin/env python3
"""Pixel Studio — a self-hosted, watermark-free GitHub profile skin.

A clean-room reimplementation of the *idea* behind the GitSkins "Pixel Studio"
template: an animated pixel room, an about card, a stats HUD, project cards and
a contribution log. No GitSkins asset is copied; every SVG is drawn here from
public GitHub data.

Stdlib only, so the GitHub Action needs no pip install.

Usage:
    python3 scripts/generate.py
    python3 scripts/generate.py --check   # validate the generated files only
"""

from __future__ import annotations

import datetime as dt
import hashlib
import html
import json
import os
import random
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""
API = "https://api.github.com"

DEFAULTS = {
    "username": "",
    "repo": "",
    "branch": "main",
    "name": "",
    "bio": "",
    "location": "",
    "website": "",
    "city": "Pune",
    "timezone": "Asia/Kolkata",
    "accent": "#4ade80",
    "max_projects": 4,
    "weeks": 26,
}

LANG_COLORS = {
    "TypeScript": "#3178c6", "JavaScript": "#f1e05a", "Python": "#3572A5",
    "Rust": "#dea584", "Go": "#00ADD8", "Java": "#b07219", "C": "#555555",
    "C++": "#f34b7d", "C#": "#178600", "Ruby": "#701516", "PHP": "#4F5D95",
    "HTML": "#e34c26", "CSS": "#563d7c", "Shell": "#89e051", "Vue": "#41b883",
    "Svelte": "#ff3e00", "Dart": "#00B4AB", "Swift": "#F05138", "Kotlin": "#A97BFF",
    "Lua": "#000080", "MDX": "#fcb32c", "Astro": "#ff5a03", "Nix": "#7e7eff",
    "Zig": "#ec915c", "Elixir": "#6e4a7e", "Scala": "#c22d40", "R": "#198CE7",
    "Jupyter Notebook": "#DA5B0B", "Dockerfile": "#384d54", "Makefile": "#427819",
}

WMO = {
    0: ("Clear", "clear"), 1: ("Mostly clear", "clear"), 2: ("Partly cloudy", "cloud"),
    3: ("Overcast", "cloud"), 45: ("Fog", "fog"), 48: ("Rime fog", "fog"),
    51: ("Light drizzle", "rain"), 53: ("Drizzle", "rain"), 55: ("Heavy drizzle", "rain"),
    56: ("Freezing drizzle", "rain"), 57: ("Freezing drizzle", "rain"),
    61: ("Light rain", "rain"), 63: ("Rain", "rain"), 65: ("Heavy rain", "rain"),
    66: ("Freezing rain", "rain"), 67: ("Freezing rain", "rain"),
    71: ("Light snow", "snow"), 73: ("Snow", "snow"), 75: ("Heavy snow", "snow"),
    77: ("Snow grains", "snow"), 80: ("Showers", "rain"), 81: ("Showers", "rain"),
    82: ("Heavy showers", "rain"), 85: ("Snow showers", "snow"),
    86: ("Heavy snow showers", "snow"), 95: ("Thunderstorm", "thunder"),
    96: ("Thunderstorm", "thunder"), 99: ("Thunderstorm", "thunder"),
}

CSS = """
.cloud{animation:drift linear infinite}
@keyframes drift{from{transform:translateX(-14px)}to{transform:translateX(48px)}}
.scroll{animation:scroll 16s linear infinite}
@keyframes scroll{to{transform:translateY(var(--h,0px))}}
.flicker{animation:fl 3.2s ease-in-out infinite}
@keyframes fl{50%{opacity:.15}}
.tw{animation:tw 2.4s ease-in-out infinite}
@keyframes tw{50%{opacity:.2}}
.rain{animation:rain 1.2s linear infinite}
@keyframes rain{to{transform:translateY(36px)}}
.snow{animation:snow 4s linear infinite}
@keyframes snow{to{transform:translate(4px,37px)}}
.steam{animation:steam 2.6s ease-out infinite}
@keyframes steam{from{transform:translateY(0);opacity:.5}to{transform:translateY(-7px);opacity:0}}
.sway{transform-origin:31px 76px;animation:sway 5s ease-in-out infinite}
@keyframes sway{50%{transform:rotate(2deg)}}
.breathe{transform-origin:160px 94px;animation:br 3.8s ease-in-out infinite}
@keyframes br{50%{transform:scaleY(1.07)}}
.tail{transform-origin:150px 97px;animation:tail 2.8s ease-in-out infinite}
@keyframes tail{50%{transform:rotate(-14deg)}}
.zzz{animation:zzz 3s ease-out infinite}
@keyframes zzz{from{transform:translate(0,0);opacity:0}30%{opacity:1}to{transform:translate(4px,-8px);opacity:0}}
.bob{animation:bob 3s ease-in-out infinite}
@keyframes bob{50%{transform:translateY(-3px)}}
@media (prefers-reduced-motion: reduce){*{animation:none!important}}
"""

PIXEL_FONT = {
    "0": ("111", "101", "101", "101", "111"),
    "1": ("010", "110", "010", "010", "111"),
    "2": ("111", "001", "111", "100", "111"),
    "3": ("111", "001", "111", "001", "111"),
    "4": ("101", "101", "111", "001", "001"),
    "5": ("111", "100", "111", "001", "111"),
    "6": ("111", "100", "111", "101", "111"),
    "7": ("111", "001", "010", "010", "010"),
    "8": ("111", "101", "111", "101", "111"),
    "9": ("111", "101", "111", "001", "111"),
    ",": ("000", "000", "000", "010", "100"),
    "+": ("000", "010", "111", "010", "000"),
    "-": ("000", "000", "111", "000", "000"),
    "K": ("101", "101", "110", "101", "101"),
    "M": ("101", "111", "111", "101", "101"),
    "Z": ("111", "001", "010", "100", "111"),
}


# --------------------------------------------------------------------------- io

def load_config() -> dict:
    cfg = dict(DEFAULTS)
    path = ROOT / "config.json"
    if path.exists():
        cfg.update(json.loads(path.read_text(encoding="utf-8")))
    if not cfg["username"]:
        raise SystemExit("config.json needs a username")
    if not cfg["repo"]:
        cfg["repo"] = f"{cfg['username']}/{cfg['username']}"
    return cfg


def esc(value) -> str:
    return html.escape(str(value), quote=True)


def http(url: str, payload: dict | None = None, accept: str = "application/json",
         timeout: int = 30) -> str:
    headers = {"User-Agent": "pixel-studio-selfhosted/1.0", "Accept": accept}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", "replace")


def get_json(url: str):
    try:
        return json.loads(http(url))
    except (urllib.error.URLError, urllib.error.HTTPError, ValueError) as exc:
        print(f"warn: GET {url} failed: {exc}", file=sys.stderr)
        return None


def graphql(query: str, variables: dict):
    if not TOKEN:
        return None
    try:
        body = json.loads(http(f"{API}/graphql", {"query": query, "variables": variables}))
        if body.get("errors"):
            print(f"warn: GraphQL: {body['errors'][0].get('message')}", file=sys.stderr)
        return body.get("data")
    except (urllib.error.URLError, urllib.error.HTTPError, ValueError) as exc:
        print(f"warn: GraphQL failed: {exc}", file=sys.stderr)
        return None


# ------------------------------------------------------------------ github data

def fetch_profile(login: str) -> dict:
    user = get_json(f"{API}/users/{login}") or {}
    return {
        "name": user.get("name") or "",
        "bio": user.get("bio") or "",
        "location": user.get("location") or "",
        "website": user.get("blog") or "",
        "followers": user.get("followers", 0),
        "repos": user.get("public_repos", 0),
    }


def fetch_repos(login: str) -> list[dict]:
    out, page = [], 1
    while page <= 3:
        batch = get_json(f"{API}/users/{login}/repos?per_page=100&page={page}&sort=updated&type=owner")
        if not isinstance(batch, list) or not batch:
            break
        out.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return [r for r in out if not r.get("fork")]


def fetch_languages(login: str, repos: list[dict]) -> list[tuple[str, str]]:
    totals: dict[str, int] = {}
    for repo in repos[:8]:
        langs = get_json(f"{API}/repos/{login}/{repo['name']}/languages") or {}
        if isinstance(langs, dict):
            for name, size in langs.items():
                totals[name] = totals.get(name, 0) + int(size or 0)
    ranked = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)
    if not ranked:
        ranked = [(r.get("language"), 1) for r in repos if r.get("language")]
    return [(name, LANG_COLORS.get(name, "#8b949e")) for name, _ in ranked[:10]]


def fetch_contributions(login: str) -> tuple[dict[str, int], int | None]:
    """Scrape the public contribution calendar. Returns {date: count}, year total."""
    try:
        page = http(f"https://github.com/users/{login}/contributions",
                    accept="text/html")
    except (urllib.error.URLError, urllib.error.HTTPError) as exc:
        print(f"warn: contributions scrape failed: {exc}", file=sys.stderr)
        return {}, None

    cells = {}
    for tag in re.findall(r"<td\b[^>]*data-date=\"[^\"]+\"[^>]*>", page):
        date = re.search(r'data-date="([^"]+)"', tag)
        cid = re.search(r'id="([^"]+)"', tag)
        level = re.search(r'data-level="(\d+)"', tag)
        if date and cid:
            cells[cid.group(1)] = [date.group(1), int(level.group(1)) if level else 0, 0]

    for cid, text in re.findall(r'<tool-tip\b[^>]*\bfor="([^"]+)"[^>]*>(.*?)</tool-tip>', page, re.S):
        match = re.search(r"(\d+|No)\s+contributions?", re.sub(r"<[^>]+>", "", text))
        if cid in cells and match:
            cells[cid][2] = 0 if match.group(1) == "No" else int(match.group(1))

    calendar = {}
    for date, level, count in cells.values():
        calendar[date] = count if count else (0 if level == 0 else level)
    year = dt.date.today().year
    total = sum(n for d, n in calendar.items() if d.startswith(str(year)))
    return calendar, total


def fetch_commits(login: str, repos: list[dict]) -> list[dict]:
    commits, seen = [], set()
    events = get_json(f"{API}/users/{login}/events/public?per_page=100") or []
    for event in events:
        if event.get("type") != "PushEvent":
            continue
        repo = event.get("repo", {}).get("name", "").split("/")[-1]
        for commit in event.get("payload", {}).get("commits", []):
            msg = (commit.get("message") or "").splitlines()[0].strip()
            key = (repo, msg)
            if msg and key not in seen:
                seen.add(key)
                commits.append({"repo": repo, "message": msg[:46]})
        if len(commits) >= 10:
            break

    if len(commits) < 4 and repos:
        repo = repos[0]["name"]
        for raw in get_json(f"{API}/repos/{login}/{repo}/commits?per_page=12") or []:
            msg = (raw.get("commit", {}).get("message") or "").splitlines()[0].strip()
            key = (repo, msg)
            if msg and key not in seen:
                seen.add(key)
                commits.append({"repo": repo, "message": msg[:46]})

    if not commits:
        commits = [{"repo": "README", "message": "initial commit"}]
    return commits[:10]


def fetch_weather(city: str, fallback_tz: str) -> dict | None:
    if not city:
        return None
    try:
        geo = json.loads(http(
            "https://geocoding-api.open-meteo.com/v1/search?"
            + urllib.parse.urlencode({"name": city, "count": 1, "language": "en", "format": "json"})))
        hits = geo.get("results") or []
        if not hits:
            return None
        hit = hits[0]
        weather = json.loads(http(
            "https://api.open-meteo.com/v1/forecast?"
            + urllib.parse.urlencode({
                "latitude": hit["latitude"], "longitude": hit["longitude"],
                "current": "temperature_2m,weather_code,is_day",
                "timezone": "auto",
            })))
        current = weather.get("current") or {}
        code = int(current.get("weather_code", 0))
        label, kind = WMO.get(code, ("Clear", "clear"))
        return {
            "city": hit.get("name") or city,
            "temp": round(float(current.get("temperature_2m", 0))),
            "kind": kind,
            "label": label,
            "is_day": bool(int(current.get("is_day", 1))),
            "timezone": hit.get("timezone") or fallback_tz,
        }
    except (urllib.error.URLError, urllib.error.HTTPError, ValueError, KeyError) as exc:
        print(f"warn: weather failed: {exc}", file=sys.stderr)
        return None


def streaks(calendar: dict[str, int]) -> tuple[int, int]:
    counts = {dt.date.fromisoformat(k): v for k, v in calendar.items()}
    today = dt.date.today()
    current = 0
    day = today if counts.get(today, 0) else today - dt.timedelta(days=1)
    while counts.get(day, 0) > 0:
        current += 1
        day -= dt.timedelta(days=1)
    best = run = 0
    for day in sorted(counts):
        run = run + 1 if counts[day] > 0 else 0
        best = max(best, run)
    return current, best


def collect(cfg: dict) -> dict:
    login = cfg["username"]
    profile = fetch_profile(login)
    repos = fetch_repos(login)

    gql = graphql(
        """query($login:String!){
             user(login:$login){
               contributionsCollection{
                 totalPullRequestContributions
                 contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}
               }
               repoCount: repositories(privacy:PUBLIC, isFork:false){totalCount}
             }
           }""",
        {"login": login},
    )

    calendar, year_total = {}, None
    pull_requests = None
    if gql and gql.get("user"):
        user = gql["user"]
        collection = user.get("contributionsCollection") or {}
        days = {
            d["date"]: d["contributionCount"]
            for week in (collection.get("contributionCalendar") or {}).get("weeks", [])
            for d in week.get("contributionDays", [])
        }
        if days:
            calendar = days
            year_total = sum(n for d, n in days.items() if d.startswith(str(dt.date.today().year)))
        pull_requests = collection.get("totalPullRequestContributions", 0)
    else:
        calendar, year_total = fetch_contributions(login)

    current_streak, best_streak = streaks(calendar)
    languages = fetch_languages(login, repos)
    commits = fetch_commits(login, repos)

    top = sorted(repos, key=lambda r: (r.get("stargazers_count", 0),
                                      r.get("pushed_at") or ""), reverse=True)
    projects = []
    for repo in top[: cfg["max_projects"]]:
        lang = repo.get("language")
        projects.append({
            "name": repo.get("name", "repo"),
            "description": repo.get("description") or "No description yet.",
            "language": lang or "Code",
            "color": LANG_COLORS.get(lang, "#8b949e"),
            "stars": repo.get("stargazers_count", 0),
            "forks": repo.get("forks_count", 0),
        })

    city = cfg["city"] or (profile["location"].split(",")[0] if profile["location"] else "")
    weather = fetch_weather(city, cfg["timezone"])

    return {
        "login": login,
        "name": cfg["name"] or profile["name"] or login,
        "bio": cfg["bio"] or profile["bio"] or "Building things on the web.",
        "location": cfg["location"] or profile["location"] or "",
        "website": cfg["website"] or profile["website"] or "",
        "followers": profile["followers"],
        "repos": profile["repos"],
        "stars": sum(r.get("stargazers_count", 0) for r in repos),
        "calendar": calendar,
        "contributions_year": year_total or 0,
        "pull_requests": pull_requests,
        "current_streak": current_streak,
        "best_streak": best_streak,
        "languages": languages,
        "commits": commits,
        "projects": projects,
        "weather": weather,
        "today": dt.date.today(),
    }


# --------------------------------------------------------------------- palette

def palette(mode: str, accent: str) -> dict:
    dark = mode == "dark"
    return {
        "bg": "#05070a" if dark else "#f6f8fa",
        "panel": "#151b23" if dark else "#ffffff",
        "panel2": "#0d1117" if dark else "#f0f3f6",
        "border": "#262c36" if dark else "#d0d7de",
        "text": "#f0f6fc" if dark else "#1f2328",
        "muted": "#9198a1" if dark else "#59636e",
        "accent": accent if dark else "#1a7f37",
        "accent2": "#3fb950" if dark else "#2da44e",
        "accent_dim": "#15803d" if dark else "#1a7f37",
        "wall": "#1c2130" if dark else "#f0e6d2",
        "wall2": "#232a3b" if dark else "#e6d9bf",
        "floor": "#3a2c24" if dark else "#d8b48f",
        "floor2": "#33261f" if dark else "#c9a276",
        "wood": "#6b4a32" if dark else "#a9744f",
        "wood2": "#563a27" if dark else "#8b5e3c",
        "screen": "#0b1220",
        "screen_text": "#7ee787",
        "sky_day": "#7cc4ff" if dark else "#a5d8ff",
        "sky_night": "#0b1220" if dark else "#243b6b",
        "cloud": "#e6edf3" if dark else "#ffffff",
        "rug": "#422163" if dark else "#ead5ff",
        "rug2": "#33204d" if dark else "#d8b4fe",
        "cat": "#d8a657" if dark else "#c98b3a",
        "cat2": "#b8793f" if dark else "#a9712c",
        "leaf": "#2ea043" if dark else "#1a7f37",
        "grid0": "#1b222c" if dark else "#ebedf0",
        "levels": (["#1b222c", "#0e4429", "#006d32", "#26a641", "#39d353"] if dark
                   else ["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"]),
        "gold": "#ffd166" if dark else "#f2b705",
        "sky_rain": "#46536b" if dark else "#9db4c8",
    }


def r(x, y, w, h, fill, opacity=None, rx=None) -> str:
    extra = f' opacity="{opacity}"' if opacity is not None else ""
    if rx is not None:
        extra += f' rx="{rx}"'
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}"{extra}/>'


def svg_head(w: int, h: int, label: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img" aria-label="{esc(label)}">'
        f"<title>{esc(label)}</title><style>{CSS}</style>"
    )


def short(n: int) -> str:
    if n >= 1_000_000:
        return f"{n // 1_000_000}M"
    if n >= 10_000:
        return f"{n // 1000}K"
    return f"{n:,}"


def pixel_glyph(char: str, x: int, y: int, scale: int, color: str) -> str:
    glyph = PIXEL_FONT.get(char.upper())
    if not glyph:
        return ""
    return "".join(
        r(x + rx * scale, y + ry * scale, scale, scale, color)
        for ry, row in enumerate(glyph)
        for rx, bit in enumerate(row) if bit == "1"
    )


def pixel_number(value: int, x: int, y: int, scale: int, color: str) -> str:
    out = []
    cx = x
    for char in short(value).upper():
        out.append(pixel_glyph(char, cx, y, scale, color))
        cx += 4 * scale
    return "".join(out)


def plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


# ------------------------------------------------------------------- sections

def svg_room(p: dict, d: dict, mode: str) -> str:
    w, h = 880, 448
    weather = d["weather"] or {"kind": "clear", "is_day": True, "temp": 0, "city": "", "label": ""}
    kind, day = weather["kind"], weather["is_day"]
    sky = p["sky_day"] if day else p["sky_night"]
    if kind in ("rain", "thunder"):
        sky = p["sky_rain"]
    out = [svg_head(w, h, f"{d['login']}'s pixel studio")]
    out.append(
        '<defs><clipPath id="roomclip"><rect width="880" height="448" rx="12"/></clipPath>'
        '<clipPath id="winclip"><rect x="12" y="12" width="62" height="40"/></clipPath>'
        '<clipPath id="screenclip"><rect x="392" y="144" width="144" height="88"/></clipPath></defs>'
    )
    out.append(r(0, 0, w, h, p["bg"]))
    out.append('<g clip-path="url(#roomclip)">')
    out.append('<g transform="scale(4)" shape-rendering="crispEdges">')

    # wall + floor
    out.append(r(0, 0, 220, 84, p["wall"]))
    for x in range(0, 220, 16):
        out.append(r(x, 0, 8, 84, p["wall2"], opacity=0.32))
    out.append(r(0, 84, 220, 28, p["floor"]))
    for y in (96, 104):
        out.append(r(0, y, 220, 1, p["floor2"], opacity=0.8))
    for x in range(0, 220, 28):
        out.append(r(x, 84, 1, 28, p["floor2"], opacity=0.3))
    out.append(r(0, 82, 220, 2, p["wood2"]))

    # window
    out.append(r(8, 8, 70, 48, p["wood"]))
    out.append(r(10, 10, 66, 44, p["wood2"]))
    out.append('<g clip-path="url(#winclip)">')
    out.append(r(12, 12, 62, 40, sky))
    rng = random.Random(d["login"])
    if not day:
        for _ in range(9):
            out.append(r(14 + rng.randrange(56), 14 + rng.randrange(18), 1, 1, p["text"], opacity=0.8))
        out.append(r(20, 17, 6, 6, "#e6edf3"))
        out.append(r(23, 17, 3, 3, sky))
    else:
        out.append(r(20, 17, 7, 7, p["gold"]))
        out.append(r(22, 15, 3, 1, p["gold"]))
        out.append(r(22, 25, 3, 1, p["gold"]))
        out.append(r(18, 20, 1, 3, p["gold"]))
        out.append(r(28, 20, 1, 3, p["gold"]))
    for cx, cy, delay in ((16, 21, 0), (44, 16, -7)):
        out.append(f'<g transform="translate({cx} {cy})"><g class="cloud" style="animation-duration:26s;animation-delay:{delay}s">')
        out.append(r(0, 4, 3, 2, p["cloud"], opacity=0.9) + r(2, 2, 5, 2, p["cloud"], opacity=0.9)
                   + r(3, 0, 3, 2, p["cloud"], opacity=0.9) + r(8, 3, 3, 2, p["cloud"], opacity=0.9)
                   + r(0, 6, 11, 2, p["cloud"], opacity=0.9))
        out.append("</g></g>")
    # skyline + ground
    out.append(r(12, 42, 62, 6, "#1b2a3d", opacity=0.9))
    for bx, bw, bh in ((14, 6, 4), (22, 4, 6), (28, 7, 3), (38, 5, 5),
                       (46, 7, 4), (56, 4, 6), (62, 6, 3), (69, 4, 5)):
        out.append(r(bx, 48 - bh, bw, bh, "#2b3b55"))
        out.append(r(bx + 1, 49 - bh, 1, 1, p["gold"], opacity=0.8))
    out.append(r(12, 48, 62, 4, p["leaf"], opacity=0.65))
    # weather
    if kind in ("rain", "thunder"):
        for i in range(10):
            x = 15 + i * 6
            out.append(f'<g class="rain" style="animation-delay:-{i * 0.13:.2f}s">'
                       + r(x, 15 + (i % 4) * 5, 1, 3, p["cloud"], opacity=0.8) + "</g>")
    if kind == "thunder":
        out.append(r(46, 20, 2, 4, p["gold"]) + r(44, 24, 2, 3, p["gold"])
                   + r(47, 27, 2, 3, p["gold"]))
    if kind == "snow":
        for i in range(8):
            out.append(f'<g class="snow" style="animation-delay:-{i * 0.4:.2f}s">'
                       + r(15 + i * 7, 14 + (i % 5) * 5, 1, 1, p["text"]) + "</g>")
    if kind == "fog":
        for i, y in enumerate((26, 32, 38)):
            out.append(r(14, y, 58 - i * 6, 1, p["cloud"], opacity=0.55))
    out.append("</g>")
    # frame bars on top
    out.append(r(41, 12, 2, 40, p["wood"]) + r(12, 30, 62, 2, p["wood"])
               + r(10, 10, 66, 2, p["wood"]) + r(10, 52, 66, 2, p["wood"])
               + r(10, 10, 2, 44, p["wood"]) + r(74, 10, 2, 44, p["wood"]))
    out.append(r(6, 54, 74, 3, p["wood2"]))

    # poster with pixel heart + mini contribution grid
    out.append(r(88, 8, 20, 24, p["panel2"]) + r(90, 10, 16, 20, p["screen"]))
    heart = ("01010", "11111", "11111", "01110", "00100")
    for yy, row in enumerate(heart):
        for xx, bit in enumerate(row):
            if bit == "1":
                out.append(r(93 + xx * 2, 12 + yy * 2, 2, 2, p["accent"]))
    for i in range(4):
        for j in range(2):
            out.append(r(92 + i * 3, 24 + j * 3, 2, 2, p["levels"][1 + (i + j) % 4]))

    # shelf with language books
    out.append(r(150, 14, 60, 56, p["panel2"]))
    out.append(r(150, 14, 60, 1, p["border"]) + r(150, 69, 60, 1, p["border"])
               + r(150, 30, 60, 2, p["wood"]) + r(150, 50, 60, 2, p["wood"]))
    langs = d["languages"] or [("Code", p["accent"])]
    for shelf, (baseline, flip) in enumerate(((30, False), (50, True))):
        x = 153
        for i in range(8):
            name, color = langs[(i + shelf * 3) % len(langs)]
            bh = 8 + ((i * 3 + shelf) % 5)
            bw = 3 + (i % 2)
            if flip:
                color = langs[(i + 1) % len(langs)][1]
            out.append(r(x, baseline - bh, bw, bh, color))
            out.append(r(x, baseline - bh, 1, 1, p["text"], opacity=0.3))
            x += bw + 1
    out.append(r(196, 44, 7, 6, p["accent_dim"]) + r(197, 45, 5, 4, p["accent"]))
    out.append('<g class="sway" style="transform-origin:164px 12px">')
    out.append(r(160, 6, 9, 6, p["wood2"]))
    for lx, ly in ((158, 2), (162, 0), (166, 2), (161, 4), (165, 4)):
        out.append(r(lx, ly, 2, 2, p["leaf"]))
    out.append("</g>")

    # desk + monitor
    out.append(r(78, 64, 88, 4, p["wood"]) + r(78, 68, 88, 2, p["wood2"])
               + r(82, 70, 4, 14, p["wood2"]) + r(158, 70, 4, 14, p["wood2"]))
    out.append(r(112, 60, 14, 4, p["wood2"]) + r(117, 56, 4, 4, p["wood2"]))
    out.append(r(94, 32, 44, 28, p["panel2"]) + r(96, 34, 40, 24, p["border"])
               + r(98, 36, 36, 22, p["screen"]))
    out.append(r(134, 57, 1, 1, p["accent"]))
    out.append(r(98, 70, 34, 3, p["panel2"]))
    for x in range(99, 130, 2):
        out.append(r(x, 71, 1, 1, p["muted"], opacity=0.55))
    out.append(r(137, 70, 3, 4, p["panel2"]))
    out.append(r(146, 63, 6, 8, p["wood2"]) + r(152, 65, 2, 4, p["wood2"])
               + r(147, 64, 4, 1, p["panel2"]))
    out.append(r(146, 63, 6, 1, p["border"]) + r(146, 70, 6, 1, p["border"])
               + r(146, 63, 1, 8, p["border"]) + r(151, 63, 1, 8, p["border"]))
    for i, (sx, sy) in enumerate(((148, 60), (150, 58))):
        out.append(f'<g class="steam" style="animation-delay:-{i * 0.9:.1f}s">'
                   + r(sx, sy, 1, 2, p["text"], opacity=0.45) + "</g>")

    # rug + cat
    out.append(r(92, 88, 96, 16, p["rug"]) + r(92, 88, 96, 1, p["rug2"])
               + r(92, 103, 96, 1, p["rug2"]))
    for x in range(96, 188, 12):
        out.append(r(x, 90, 2, 12, p["rug2"], opacity=0.45))
    out.append('<g class="breathe">')
    out.append(r(150, 92, 20, 7, p["cat"]) + r(165, 88, 9, 8, p["cat"]))
    out.append(r(165, 87, 2, 2, p["cat"]) + r(172, 87, 2, 2, p["cat"]))
    out.append(r(168, 91, 1, 1, "#1b1b1b") + r(172, 91, 1, 1, "#1b1b1b"))
    out.append(r(169, 93, 3, 1, "#7a3b2e"))
    for sx in (154, 160, 166):
        out.append(r(sx, 92, 2, 2, p["cat2"]))
    out.append("</g>")
    out.append('<g class="tail">' + r(148, 96, 4, 2, p["cat"])
               + r(145, 94, 4, 2, p["cat"]) + r(143, 91, 2, 4, p["cat"]) + "</g>")
    for i, (zx, zy) in enumerate(((176, 82), (181, 76), (186, 70))):
        out.append(f'<g class="zzz" opacity=".7" style="animation-delay:-{i * 0.7:.1f}s">'
                   + pixel_glyph("Z", zx, zy, 1, p["text"]) + "</g>")

    # floor plant
    out.append(r(24, 72, 14, 3, p["wood2"]) + r(26, 75, 10, 9, p["wood2"]))
    out.append('<g class="sway">')
    out.append(r(30, 62, 2, 11, p["leaf"]))
    for lx, ly in ((26, 64), (32, 62), (25, 68), (33, 68), (28, 60), (31, 58)):
        out.append(r(lx, ly, 3, 2, p["leaf"]))
    out.append("</g>")

    out.append("</g>")  # end scaled scene

    # monitor text, in full coordinates so it stays sharp
    lines = ["$ git log --oneline"]
    for commit in d["commits"][:7]:
        lines.append(f"{commit['repo']}: {commit['message']}")
    out.append(r(392, 144, 144, 88, p["screen"]))
    out.append('<g clip-path="url(#screenclip)">')
    total = len(lines) * 12
    out.append(f'<g class="scroll" style="--h:-{total}px">')
    for rep in range(2):
        for i, line in enumerate(lines):
            y = 158 + (rep * len(lines) + i) * 12
            color = p["screen_text"] if i == 0 else "#c9d1d9"
            out.append(
                f'<text x="398" y="{y}" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" '
                f'font-size="9" fill="{color}">{esc(line)}</text>'
            )
    out.append("</g>")
    for y in range(146, 232, 3):
        out.append(r(392, y, 144, 1, "#000000", opacity=0.16))
    out.append(r(392, 144, 144, 14, "#ffffff", opacity=0.035))
    out.append("</g>")
    out.append("</g></svg>")
    return "".join(out)


def wrap_text(value: str, limit: int, max_lines: int = 2) -> list[str]:
    words, lines, current = value.split(), [], ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) <= limit:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
            if len(lines) == max_lines:
                break
    if current and len(lines) < max_lines:
        lines.append(current)
    if len(lines) == max_lines and sum(len(x) for x in lines) < len(value):
        lines[-1] = lines[-1][: limit - 1].rstrip() + "…"
    return lines or ["—"]


def pixel_avatar(login: str, p: dict, size: int, x: int, y: int) -> str:
    digest = hashlib.md5(login.encode()).hexdigest()
    bits = [int(c, 16) & 1 for c in digest]
    colors = (p["accent"], p["accent2"], p["accent_dim"], p["muted"])
    out = []
    step = size / 8
    for row in range(8):
        for col in range(4):
            if bits[(row * 4 + col) % len(bits)]:
                color = colors[(row + col) % 3]
                out.append(r(x + col * step, y + row * step, step, step, color))
                out.append(r(x + (7 - col) * step, y + row * step, step, step, color))
    return "".join(out)


def svg_about(p: dict, d: dict, mode: str) -> str:
    w, h = 880, 230
    out = [svg_head(w, h, f"About {d['login']}")]
    out.append(f'<rect x=".5" y=".5" width="879" height="229" rx="12" fill="{p["panel"]}" stroke="{p["border"]}"/>')
    out.append(r(0, 0, 6, 230, p["accent"]))
    out.append(f'<rect x="28.5" y="52.5" width="111" height="111" rx="14" fill="{p["panel2"]}" stroke="{p["border"]}"/>')
    out.append(pixel_avatar(d["login"], p, 96, 36, 60))
    out.append(f'<text x="170" y="40" font-family="ui-monospace,Menlo,Consolas,monospace" font-size="11" letter-spacing="3" fill="{p["accent"]}">ABOUT</text>')
    out.append(f'<text x="170" y="76" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica Neue,sans-serif" font-size="28" font-weight="700" fill="{p["text"]}">{esc(d["name"][:34])}</text>')
    out.append(f'<text x="170" y="100" font-family="ui-monospace,Menlo,Consolas,monospace" font-size="13" fill="{p["muted"]}">@{esc(d["login"])}</text>')
    for i, line in enumerate(wrap_text(d["bio"], 74, 2)):
        out.append(f'<text x="170" y="{128 + i * 21}" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica Neue,sans-serif" font-size="14" fill="{p["text"]}">{esc(line)}</text>')

    meta = []
    if d["location"]:
        meta.append(d["location"][:32])
    meta.append(plural(d["followers"], "follower"))
    meta.append(plural(d["repos"], "repo"))
    meta.append(plural(d["stars"], "star"))
    meta_line = "  ·  ".join(meta)
    out.append(f'<text x="170" y="178" font-family="ui-monospace,Menlo,Consolas,monospace" font-size="12" fill="{p["muted"]}">{esc(meta_line)}</text>')
    links = f"github.com/{d['login']}"
    if d["website"]:
        links += "  ·  " + re.sub(r"^https?://", "", d["website"]).rstrip("/")[:40]
    out.append(f'<text x="170" y="204" font-family="ui-monospace,Menlo,Consolas,monospace" font-size="12" fill="{p["accent"]}">{esc(links)}</text>')
    for i in range(3):
        out.append(r(820 - i * 12, 20, 6, 6, p["levels"][1 + i]))
    out.append("</svg>")
    return "".join(out)


def icon(kind: str, x: int, y: int, color: str, dim: str, bg: str) -> str:
    if kind == "commit":
        return (r(x + 10, y, 4, 8, color) + r(x + 10, y + 16, 4, 8, color)
                + r(x + 8, y + 10, 8, 4, color) + r(x + 10, y + 8, 4, 8, color)
                + r(x + 10, y + 10, 4, 4, bg))
    if kind == "pr":
        return (r(x + 4, y + 2, 3, 18, color) + r(x + 2, y, 7, 4, color)
                + r(x + 2, y + 18, 7, 4, color) + r(x + 17, y + 6, 3, 14, color)
                + r(x + 15, y + 4, 7, 4, color) + r(x + 7, y + 11, 8, 2, color)
                + r(x + 13, y + 9, 2, 2, color) + r(x + 15, y + 11, 2, 2, color)
                + r(x + 13, y + 13, 2, 2, color))
    if kind == "star":
        pattern = ("...#...", "...#...", "#######", ".#####.",
                   "..###..", ".##.##.", "##...##")
    else:
        pattern = ("...#...", "..###..", ".#####.", ".#####.",
                   "##.###.", "#######", ".#####.", "..###..")
    return "".join(r(x + xx * 3, y + yy * 3, 3, 3, color)
                   for yy, row in enumerate(pattern)
                   for xx, bit in enumerate(row) if bit == "#")


def svg_hud(p: dict, d: dict, mode: str) -> str:
    w, h, cw, gap = 880, 84, 214, 8
    cells = [
        ("CONTRIBUTIONS", d["contributions_year"], "commit"),
        ("PULL REQUESTS" if d["pull_requests"] is not None else "PUBLIC REPOS",
         d["pull_requests"] if d["pull_requests"] is not None else d["repos"], "pr"),
        ("STARS", d["stars"], "star"),
        ("BEST STREAK", d["best_streak"], "flame"),
    ]
    out = [svg_head(w, h, "Commits, contributions, stars and best streak")]
    for i, (label, value, kind) in enumerate(cells):
        x = i * (cw + gap)
        out.append(f'<rect x="{x + .5}" y=".5" width="{cw - 1}" height="{h - 1}" rx="10" fill="{p["panel"]}" stroke="{p["border"]}"/>')
        out.append(r(x + 14, 12, 44, 3, p["accent"]))
        out.append(f'<text x="{x + 14}" y="34" font-family="ui-monospace,Menlo,Consolas,monospace" font-size="10" letter-spacing="2" fill="{p["muted"]}">{label}</text>')
        out.append(pixel_number(value, x + 14, 44, 4, p["text"]))
        out.append(icon(kind, x + cw - 46, 42, p["accent"], p["accent_dim"], p["panel"]))
    out.append("</svg>")
    return "".join(out)


def svg_header(p: dict, mode: str, title: str = "Projects") -> str:
    w, h = 880, 44
    out = [svg_head(w, h, title)]
    out.append(f'<text x="2" y="30" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="20" font-weight="700"><tspan fill="{p["accent"]}">&gt;</tspan><tspan fill="{p["text"]}"> {esc(title)}</tspan></text>')
    out.append(r(0, 39, 64, 3, p["accent"]))
    out.append(r(76, 40, 804, 1, p["border"]))
    out.append("</svg>")
    return "".join(out)


def svg_card(p: dict, repo: dict, mode: str) -> str:
    w, h = 430, 168
    out = [svg_head(w, h, f"{repo['name']}: {repo['description'][:80]}")]
    out.append(f'<rect x=".5" y=".5" width="429" height="167" rx="12" fill="{p["panel"]}" stroke="{p["border"]}"/>')
    out.append(r(0, 0, 4, 168, p["accent"]))
    out.append('<g class="bob">')
    out.append(r(20, 18, 16, 4, p["accent"]) + r(20, 18, 4, 14, p["accent"])
               + r(20, 32, 24, 4, p["accent_dim"]))
    out.append("</g>")
    out.append(f'<text x="52" y="34" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica Neue,sans-serif" font-size="16" font-weight="700" fill="{p["text"]}">{esc(repo["name"][:28])}</text>')
    for i, line in enumerate(wrap_text(repo["description"], 58, 2)):
        out.append(f'<text x="20" y="{70 + i * 18}" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica Neue,sans-serif" font-size="11.5" fill="{p["muted"]}">{esc(line)}</text>')
    out.append(r(20, 116, 390, 1, p["border"]))
    out.append(f'<circle cx="24" cy="136" r="4" fill="{repo["color"]}"/>')
    out.append(f'<text x="34" y="140" font-family="ui-monospace,Menlo,Consolas,monospace" font-size="11" fill="{p["muted"]}">{esc(repo["language"][:16])}</text>')
    out.append(f'<text x="252" y="140" font-family="ui-monospace,Menlo,Consolas,monospace" font-size="11" fill="{p["muted"]}">★ {short(repo["stars"])}</text>')
    out.append(f'<text x="326" y="140" font-family="ui-monospace,Menlo,Consolas,monospace" font-size="10" fill="{p["muted"]}">FORK {short(repo["forks"])}</text>')
    out.append(f'<text x="398" y="34" font-family="ui-monospace,Menlo,Consolas,monospace" font-size="16" fill="{p["accent"]}">↗</text>')
    out.append("</svg>")
    return "".join(out)


def svg_log(p: dict, d: dict, mode: str) -> str:
    w, h = 880, 264
    weeks = max(4, int(d.get("weeks", 26)))
    today = d["today"]
    week_start = today - dt.timedelta(days=(today.weekday() + 1) % 7)
    start = week_start - dt.timedelta(weeks=weeks - 1)
    calendar = d["calendar"]
    out = [svg_head(w, h, f"{d['current_streak']}-day streak, best {d['best_streak']} days, {d['contributions_year']} contributions this year")]
    out.append(f'<rect x=".5" y=".5" width="879" height="263" rx="12" fill="{p["panel"]}" stroke="{p["border"]}"/>')
    out.append(f'<text x="24" y="32" font-family="ui-monospace,Menlo,Consolas,monospace" font-size="11" letter-spacing="3" fill="{p["accent"]}">CONTRIBUTION LOG</text>')
    out.append(f'<text x="24" y="50" font-family="ui-monospace,Menlo,Consolas,monospace" font-size="9" fill="{p["muted"]}">last {weeks} weeks</text>')

    # legend
    lx = 690
    out.append(f'<text x="{lx}" y="32" font-family="ui-monospace,Menlo,Consolas,monospace" font-size="9" fill="{p["muted"]}">LESS</text>')
    for i, color in enumerate(p["levels"]):
        out.append(r(lx + 34 + i * 16, 24, 11, 11, color, rx=2))
    out.append(f'<text x="{lx + 34 + len(p["levels"]) * 16 + 4}" y="32" font-family="ui-monospace,Menlo,Consolas,monospace" font-size="9" fill="{p["muted"]}">MORE</text>')

    gx, gy, step = 56, 66, 20
    prev_month = None
    for col in range(weeks):
        col_day = start + dt.timedelta(days=col * 7)
        if col_day.day <= 7 and col_day.month != prev_month:
            out.append(f'<text x="{gx + col * step}" y="{gy - 8}" font-family="ui-monospace,Menlo,Consolas,monospace" font-size="9" fill="{p["muted"]}">{col_day.strftime("%b")}</text>')
            prev_month = col_day.month
        for row in range(7):
            day = start + dt.timedelta(days=col * 7 + row)
            count = calendar.get(day.isoformat(), 0)
            level = 4 if count >= 10 else 3 if count >= 6 else 2 if count >= 3 else 1 if count > 0 else 0
            out.append(f'<rect x="{gx + col * step}" y="{gy + row * step}" width="16" height="16" rx="2" fill="{p["levels"][level]}"><title>{day.isoformat()}: {count}</title></rect>')
    for row, label in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        out.append(f'<text x="{gx - 8}" y="{gy + row * step + 12}" text-anchor="end" font-family="ui-monospace,Menlo,Consolas,monospace" font-size="9" fill="{p["muted"]}">{label}</text>')

    # stats
    sx, sy, sw = 616, 56, 240
    out.append(f'<rect x="{sx + .5}" y="{sy + .5}" width="{sw - 1}" height="168" rx="10" fill="{p["panel2"]}" stroke="{p["border"]}"/>')
    stats = [
        ("CURRENT STREAK", f"{d['current_streak']} day" + ("s" if d["current_streak"] != 1 else "")),
        ("BEST STREAK", f"{d['best_streak']} day" + ("s" if d["best_streak"] != 1 else "")),
        ("THIS YEAR", f"{d['contributions_year']:,}"),
    ]
    for i, (label, value) in enumerate(stats):
        y = sy + 20 + i * 54
        out.append(f'<text x="{sx + 18}" y="{y}" font-family="ui-monospace,Menlo,Consolas,monospace" font-size="9" letter-spacing="2" fill="{p["muted"]}">{label}</text>')
        out.append(f'<text x="{sx + 18}" y="{y + 24}" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica Neue,sans-serif" font-size="20" font-weight="700" fill="{p["text"]}">{esc(value)}</text>')
        if i < 2:
            out.append(r(sx + 18, y + 34, sw - 36, 1, p["border"]))
    out.append(f'<text x="24" y="246" font-family="ui-monospace,Menlo,Consolas,monospace" font-size="9" fill="{p["muted"]}">updated {today.isoformat()} · self-hosted Pixel Studio</text>')
    out.append("</svg>")
    return "".join(out)


# ----------------------------------------------------------------------- output

def readme(cfg: dict, d: dict) -> str:
    base = f"https://raw.githubusercontent.com/{cfg['repo']}/{cfg['branch']}"
    version = d["today"].strftime("%Y%m%d")

    def picture(name: str, alt: str, width: str = "100%") -> str:
        return (
            "<picture>\n"
            f'  <source media="(prefers-color-scheme: light)" srcset="{base}/assets/{name}-light.svg?v={version}" />\n'
            f'  <img src="{base}/assets/{name}-dark.svg?v={version}" width="{width}" alt="{esc(alt)}" />\n'
            "</picture>"
        )

    parts = [
        f"<!-- Pixel Studio · self-hosted and watermark-free. Generated {d['today'].isoformat()} by scripts/generate.py. -->",
        picture("pixel-room", f"{d['login']}'s pixel studio"),
        "<sub>The window shows the weather; the monitor scrolls my latest commits; the shelf holds a book for each language I write.</sub>",
        f'<a href="https://github.com/{d["login"]}">GitHub</a>'
        + (f' · <a href="{esc(d["website"])}">Website</a>' if d["website"] else ""),
        picture("studio-about", f"About {d['name']}"),
        picture("pixel-hud", "Contributions, pull requests, stars and best streak"),
        picture("pixel-header", "Projects"),
    ]

    cards = []
    for i, repo in enumerate(d["projects"]):
        block = picture(f"pixel-card-{i}", f"{repo['name']}: {repo['description'][:80]}", "49%")
        cards.append(f'<a href="https://github.com/{d["login"]}/{repo["name"]}">{block}</a>')
    for i in range(0, len(cards), 2):
        parts.append(" ".join(cards[i:i + 2]))

    parts.append(picture("studio-log", f"The last {d['weeks']} weeks of contributions, the streak and the year"))
    parts.append("<sub>Pixel Studio · self-hosted, no watermark · built from public GitHub data</sub>")
    return "\n\n".join(parts) + "\n"


def write_section(name: str, svg: str) -> None:
    (ASSETS / f"{name}.svg").write_text(svg, encoding="utf-8")


def verify(expect_cards: int = 0) -> None:
    import xml.etree.ElementTree as ET

    files = sorted(ASSETS.glob("*.svg"))
    if not files:
        raise SystemExit("self-check: no SVGs generated")
    for file in files:
        ET.parse(file)
        text = file.read_text(encoding="utf-8").lower()
        if "gitskins.com" in text or "pro preview" in text:
            raise SystemExit(f"self-check: watermarked/paid URL in {file.name}")
    readme_text = (ROOT / "README.md").read_text(encoding="utf-8")
    for name in ("pixel-room", "studio-about", "pixel-hud", "pixel-header", "studio-log"):
        if f"assets/{name}-dark.svg" not in readme_text:
            raise SystemExit(f"self-check: README misses {name}")
    for i in range(expect_cards):
        if f"assets/pixel-card-{i}-dark.svg" not in readme_text:
            raise SystemExit(f"self-check: README misses card {i}")
    print(f"self-check: ok ({len(files)} SVGs)")


def main() -> None:
    cfg = load_config()
    if "--check" in sys.argv:
        cards = len(list(ASSETS.glob("pixel-card-*-dark.svg")))
        verify(cards)
        return

    d = collect(cfg)
    d["weeks"] = cfg["weeks"]
    ASSETS.mkdir(exist_ok=True)
    for old in ASSETS.glob("pixel-card-*.svg"):
        old.unlink()

    for mode in ("dark", "light"):
        p = palette(mode, cfg["accent"])
        write_section(f"pixel-room-{mode}", svg_room(p, d, mode))
        write_section(f"studio-about-{mode}", svg_about(p, d, mode))
        write_section(f"pixel-hud-{mode}", svg_hud(p, d, mode))
        write_section(f"pixel-header-{mode}", svg_header(p, mode))
        write_section(f"studio-log-{mode}", svg_log(p, d, mode))
        for i, repo in enumerate(d["projects"]):
            write_section(f"pixel-card-{i}-{mode}", svg_card(p, repo, mode))

    (ROOT / "README.md").write_text(readme(cfg, d), encoding="utf-8")
    public = {k: v for k, v in d.items() if k not in ("calendar",)}
    public["calendar_days"] = len(d["calendar"])
    (ASSETS / "data.json").write_text(json.dumps(public, indent=2, default=str), encoding="utf-8")

    print(f"generated {len(list(ASSETS.glob('*.svg')))} SVGs for @{d['login']}")
    print(f"contributions this year: {d['contributions_year']}, streak: {d['current_streak']}, best: {d['best_streak']}")
    print(f"projects: {', '.join(p['name'] for p in d['projects']) or 'none'}")
    verify(len(d["projects"]))


if __name__ == "__main__":
    main()
