#!/usr/bin/env python3
"""Generate a Blueprint-CAD SVG from GitHub's repository language statistics."""
import json
import os
import sys
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

USERNAME = os.environ.get("GITHUB_USERNAME", "AdityaMMantri")
TOKEN = os.environ.get("GITHUB_TOKEN")
OUTPUT = Path("assets/language-stack.svg")
TOP_N = 6
API = "https://api.github.com"
COLORS = ["#f0883e", "#f05b45", "#58a6ff", "#3fb6bd", "#e3aa43", "#a78bfa"]


def get_json(path):
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "blueprint-language-stack-generator",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = Request(API + path, headers=headers)
    try:
        with urlopen(req, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"GitHub API HTTP {exc.code}: {detail}") from exc
    except URLError as exc:
        raise RuntimeError(f"Could not reach GitHub API: {exc}") from exc


def get_repositories():
    repos, page = [], 1
    while True:
        batch = get_json(
            f"/users/{USERNAME}/repos?type=owner&per_page=100&page={page}&sort=updated"
        )
        if not isinstance(batch, list):
            raise RuntimeError("Unexpected repository API response")
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    # Count original, non-archived repositories owned by this account.
    return [r for r in repos if not r.get("fork") and not r.get("archived")]


def collect_languages(repositories):
    totals = {}
    for repo in repositories:
        full_name = repo.get("full_name")
        if not full_name:
            continue
        language_bytes = get_json(f"/repos/{full_name}/languages")
        if not isinstance(language_bytes, dict):
            raise RuntimeError(f"Unexpected language response for {full_name}")
        for language, byte_count in language_bytes.items():
            totals[language] = totals.get(language, 0) + int(byte_count)
    if not totals:
        raise RuntimeError("No language data returned; refusing to overwrite the SVG")
    return totals


def text(x, y, value, fill="#e6edf3", size=15, family="Arial, sans-serif",
         weight="400", anchor=None, spacing=None):
    attrs = [f'x="{x}"', f'y="{y}"', f'fill="{fill}"', f'font-size="{size}"',
             f'font-family="{family}"', f'font-weight="{weight}"']
    if anchor:
        attrs.append(f'text-anchor="{anchor}"')
    if spacing:
        attrs.append(f'letter-spacing="{spacing}"')
    return f'<text {" ".join(attrs)}>{escape(str(value))}</text>'


def make_svg(totals, repo_count):
    total = sum(totals.values())
    top = sorted(totals.items(), key=lambda item: item[1], reverse=True)[:TOP_N]
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    out = ['''<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="470" viewBox="0 0 1100 470" role="img" aria-labelledby="title desc">
<title id="title">Aditya Mantri - Blueprint CAD Language Analytics</title>
<desc id="desc">Automatically generated language distribution across original, non-archived public repositories.</desc>
<defs>
 <pattern id="grid" width="22" height="22" patternUnits="userSpaceOnUse"><path d="M22 0H0V22" fill="none" stroke="#193858" stroke-width=".7" opacity=".58"/></pattern>
 <linearGradient id="panel" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0b2038"/><stop offset="1" stop-color="#0b1728"/></linearGradient>
</defs>
<rect x="8" y="8" width="1084" height="454" rx="5" fill="url(#panel)" stroke="#58a6ff" stroke-width="1.5"/>
<rect x="9" y="9" width="1082" height="452" rx="5" fill="url(#grid)"/>
<g stroke="#58a6ff" fill="none" opacity=".9" stroke-width="1.2">
 <path d="M8 38V8H38 M1062 8H1092V38 M8 432V462H38 M1062 462H1092V432"/>
 <circle cx="25" cy="25" r="5"/><path d="M17 25h16M25 17v16"/>
 <circle cx="1075" cy="25" r="5"/><path d="M1067 25h16M1075 17v16"/>
 <circle cx="25" cy="445" r="5"/><path d="M17 445h16M25 437v16"/>
 <circle cx="1075" cy="445" r="5"/><path d="M1067 445h16M1075 437v16"/>
</g>''']
    out += [
        text(44, 48, "SEC. 04-A // REPOSITORY INTELLIGENCE", "#58a6ff", 12, "monospace", spacing="2"),
        text(44, 88, "LANGUAGE STACK", "#e6edf3", 29, weight="700"),
        text(46, 111, "REPOSITORY-WEIGHTED TECHNOLOGY DISTRIBUTION", "#8ba9c5", 11, "monospace", spacing="1"),
        text(1054, 43, "STACK.SCAN / LIVE", "#58a6ff", 12, "monospace", anchor="end"),
        text(1054, 64, f"{repo_count} REPOSITORIES // {stamp}", "#8ba9c5", 10, "monospace", anchor="end"),
        '<path d="M42 132H1058" stroke="#315778" stroke-dasharray="5 5"/>'
    ]
    while len(top) < TOP_N:
        top.append(("", 0))
    for i, (language, byte_count) in enumerate(top):
        y = 151 + i * 45
        pct = byte_count / total * 100 if total else 0
        color = COLORS[i]
        width = max(5, 900 * pct / 100) if byte_count else 0
        out += [
            f'<text x="45" y="{y}" fill="#58a6ff" font-family="monospace" font-size="12">{i+1:02d}</text>',
            f'<circle cx="78" cy="{y-5}" r="5" fill="{color}"/>',
            text(96, y, language or "—", "#e6edf3", 15, weight="700"),
            text(1053, y, f"{pct:.2f}%", color, 14, "monospace", "700", "end"),
            f'<rect x="96" y="{y+13}" width="900" height="10" rx="5" fill="#263d50"/>',
        ]
        if width:
            out.append(f'<rect x="96" y="{y+13}" width="{width:.2f}" height="10" rx="5" fill="{color}"/>')
        if i < TOP_N - 1:
            out.append(f'<path d="M96 {y+38}H996" stroke="#24415c" stroke-width=".6"/>')
    out += [
        '<path d="M42 421H1058" stroke="#315778" stroke-dasharray="5 5"/>',
        text(45, 444, "DATA SOURCE: GITHUB REST API // ORIGINAL PUBLIC REPOSITORIES", "#8ba9c5", 10, "monospace"),
        text(1054, 444, "ADITYAMMANTRI // AI-ML", "#58a6ff", 10, "monospace", anchor="end"),
        '</svg>'
    ]
    return "\n".join(out)


def main():
    if not TOKEN:
        raise RuntimeError("GITHUB_TOKEN is missing. Run through the GitHub Actions workflow.")
    repos = get_repositories()
    if not repos:
        raise RuntimeError(f"No eligible public repositories found for {USERNAME}")
    totals = collect_languages(repos)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(make_svg(totals, len(repos)), encoding="utf-8")
    print(f"Updated {OUTPUT} from {len(repos)} repositories.")
    total = sum(totals.values())
    for language, size in sorted(totals.items(), key=lambda item: item[1], reverse=True)[:TOP_N]:
        print(f"{language}: {size:,} bytes ({size / total * 100:.2f}%)")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
