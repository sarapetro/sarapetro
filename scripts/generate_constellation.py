#!/usr/bin/env python3
"""Render verified GitHub GraphQL contribution days as a deterministic SVG sky.

Python standard library only. No statistics are inferred from commits or events.
"""
from __future__ import annotations

import argparse
import calendar
from datetime import date, datetime, timedelta, timezone
import hashlib
from html import escape
import json
import math
import os
from pathlib import Path
import random
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

QUERY = """query ContributionConstellation($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    login
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}"""


def window(today: date) -> tuple[date, date]:
    """Inclusive trailing 12 calendar months, including today (UTC)."""
    last_year = today.replace(year=today.year - 1,
                             day=min(today.day, calendar.monthrange(today.year - 1, today.month)[1]))
    return last_year + timedelta(days=1), today


def fetch_calendar(login: str, start: date, end: date, token: str) -> dict:
    if not token:
        raise ValueError("Set GH_TOKEN (the workflow supplies GITHUB_TOKEN automatically).")
    payload = json.dumps({"query": QUERY, "variables": {
        "login": login, "from": f"{start}T00:00:00Z", "to": f"{end}T23:59:59Z"}}).encode()
    request = Request("https://api.github.com/graphql", data=payload, method="POST", headers={
        "Authorization": f"Bearer {token}", "Content-Type": "application/json",
        "Accept": "application/json", "User-Agent": "SaraVerse-Contribution-Constellation"})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=40) as response:
                data = json.load(response)
            if data.get("errors"):
                # Do not print server payloads or secrets into logs.
                raise ValueError("GitHub GraphQL rejected the calendar query; check token access.")
            user = data.get("data", {}).get("user")
            if not user or user.get("login", "").casefold() != login.casefold():
                raise ValueError("GitHub did not return the requested user.")
            return user["contributionsCollection"]["contributionCalendar"]
        except HTTPError as exc:
            if exc.code < 500 or attempt == 2:
                raise ValueError(f"GitHub request failed (HTTP {exc.code}); previous SVG retained.") from None
        except (URLError, TimeoutError):
            if attempt == 2:
                raise ValueError("GitHub was unreachable; previous SVG retained.") from None
        time.sleep(2 ** attempt)
    raise ValueError("Calendar unavailable.")


def validate_calendar(raw: dict, start: date, end: date) -> tuple[list[tuple[str, int]], int]:
    """Reject incomplete, duplicated, negative, or inconsistent API calendars."""
    days: dict[str, int] = {}
    for week in raw["weeks"]:
        for day in week["contributionDays"]:
            key, count = day["date"], day["contributionCount"]
            parsed = date.fromisoformat(key)
            if not start <= parsed <= end:
                continue  # API weeks may contain boundary padding.
            if key in days or type(count) is not int or count < 0:
                raise ValueError("Invalid or duplicate contribution day; previous SVG retained.")
            days[key] = count
    expected = {(start + timedelta(days=i)).isoformat() for i in range((end - start).days + 1)}
    total = raw["totalContributions"]
    if set(days) != expected or type(total) is not int or total != sum(days.values()):
        raise ValueError("Incomplete or inconsistent contribution calendar; previous SVG retained.")
    return sorted(days.items()), total


def date_rng(key: str) -> random.Random:
    return random.Random(int.from_bytes(hashlib.sha256(("saraverse-v1:" + key).encode()).digest(), "big"))


def position(key: str) -> tuple[float, float]:
    """Date alone determines location: neither rolling windows nor counts move a star."""
    rng = date_rng(key)
    t = rng.random()
    angle = t * 3.5 * math.pi + rng.choice((0, math.pi)) + rng.gauss(0, .32)
    radius = 45 + 300 * math.sqrt(t)
    x = radius * math.cos(angle)
    y = radius * math.sin(angle) * .43
    tilt = -.14
    return round(480 + x * math.cos(tilt) - y * math.sin(tilt), 2), round(335 + x * math.sin(tilt) + y * math.cos(tilt), 2)


def stellar_scale(count: int) -> tuple[float, float]:
    return min(3.6, .9 + .5 * math.log2(1 + count)), min(.99, .53 + .075 * math.log2(1 + count))


def render(login: str, days: list[tuple[str, int]], total: int, start: date, end: date) -> str:
    active = [(key, count) for key, count in days if count > 0]
    points = [(key, count, *position(key)) for key, count in active]
    s = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="960" height="640" viewBox="0 0 960 640" role="img" aria-labelledby="title description">
<title id="title">The Contribution Constellation — {escape(login)}</title>
<desc id="description">Every contribution becomes a star. {total:,} GitHub contributions across {len(active):,} active days, {start} through {end}. Each labeled star is one active day. Faint cosmic dust is decorative.</desc>
<metadata>Source: GitHub GraphQL contributionCalendar; window: {start}/{end}; activeDays: {len(active)}; totalContributions: {total}</metadata>
<defs>
 <radialGradient id="nebula"><stop stop-color="#8b5b9d" stop-opacity=".20"/><stop offset=".46" stop-color="#713a83" stop-opacity=".10"/><stop offset="1" stop-color="#100819" stop-opacity="0"/></radialGradient>
 <radialGradient id="rose"><stop stop-color="#ec4899" stop-opacity=".12"/><stop offset="1" stop-color="#ec4899" stop-opacity="0"/></radialGradient>
 <radialGradient id="starglow"><stop stop-color="#fff6ff" stop-opacity=".65"/><stop offset=".22" stop-color="#e4ceff" stop-opacity=".22"/><stop offset="1" stop-color="#c4b5fd" stop-opacity="0"/></radialGradient>
 <linearGradient id="meteor"><stop stop-color="#fbcfe8" stop-opacity="0"/><stop offset="1" stop-color="#fff6ff" stop-opacity=".8"/></linearGradient>
</defs>
<style>
text{{font-family:Arial,Helvetica,sans-serif}}
.twinkle{{animation:twinkle var(--period) ease-in-out infinite;animation-delay:var(--delay)}}
@keyframes twinkle{{0%,100%{{opacity:.55}}50%{{opacity:1}}}}
.meteor{{opacity:0;animation:shoot 23s linear infinite;animation-delay:var(--delay)}}
@keyframes shoot{{0%,83%,100%{{opacity:0;transform:translate(0,0)}}84%{{opacity:.65;transform:translate(0,0)}}88%{{opacity:0;transform:translate(140px,65px)}}}}
@media(max-width:600px){{.heading{{font-size:35px;letter-spacing:1px}}.subtitle{{font-size:28px}}.totals{{font-size:30px}}.range{{font-size:23px}}.motto{{font-size:27px}}}}
@media(prefers-reduced-motion:reduce){{.twinkle{{animation:none}}.meteor{{display:none}}}}
</style>
<rect width="960" height="640" fill="#100819"/>
<ellipse cx="480" cy="335" rx="440" ry="230" fill="url(#nebula)" transform="rotate(-12 480 335)"/>
<ellipse cx="370" cy="335" rx="270" ry="165" fill="url(#rose)"/>
<text class="heading" x="480" y="61" text-anchor="middle" fill="#fbcfe8" font-size="27" letter-spacing="2.2">THE CONTRIBUTION CONSTELLATION</text>
<text class="subtitle" x="480" y="98" text-anchor="middle" fill="#c7b5d6" font-size="21" font-style="italic">Every contribution becomes a star.</text>
''']
    dust = random.Random(4917)
    s.append('<g aria-hidden="true" fill="#d1bbdf">')
    for _ in range(180):
        x, y = dust.uniform(35, 925), dust.uniform(130, 520)
        s.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{dust.uniform(.25,.65):.2f}" opacity="{dust.uniform(.06,.20):.2f}"/>')
    s.append('</g>')
    # Sparse local links, all endpoints are genuine active days. No grid or invented stars.
    edges: set[tuple[str, str]] = set()
    for key, count, x, y in points:
        if date_rng(key + ":edge").random() > .55:
            continue
        near = sorted((math.hypot(x - qx, y - qy), other, qx, qy)
                      for other, _, qx, qy in points if other != key)
        for distance, other, qx, qy in near[:2]:
            edge = tuple(sorted((key, other)))
            if 15 < distance < 85 and edge not in edges:
                edges.add(edge)
                s.append(f'<path d="M{x} {y}L{qx} {qy}" fill="none" stroke="#c4b5fd" stroke-width=".65" opacity=".19"/>')
                break
    s.append('<g id="contribution-stars">')
    for key, count, x, y in points:
        rng = date_rng(key)
        r, brightness = stellar_scale(count)
        color = rng.choice(("#fff6ff", "#fbcfe8", "#ddd6fe", "#e9d5ff"))
        period, delay = rng.uniform(4.5, 9), -rng.uniform(0, 9)
        s.append(f'<g class="day" data-date="{key}" data-count="{count}" opacity="{brightness:.3f}"><title>{key}: {count} contributions</title><g class="twinkle" style="--period:{period:.2f}s;--delay:{delay:.2f}s"><circle cx="{x}" cy="{y}" r="{r*5:.2f}" fill="url(#starglow)"/><circle cx="{x}" cy="{y}" r="{r:.2f}" fill="{color}"/>')
        if count >= 8:
            s.append(f'<path d="M{x-r*2:.2f} {y}H{x+r*2:.2f}M{x} {y-r*2:.2f}V{y+r*2:.2f}" stroke="{color}" stroke-width=".45" opacity=".40"/>')
        s.append('</g></g>')
    s.append('</g>')
    if not active:
        s.append('<text x="480" y="335" text-anchor="middle" fill="#c7b5d6" font-size="22">A quiet sky. A new constellation awaits.</text>')
    for x, y, delay in ((180, 160, -4), (620, 200, -16)):
        s.append(f'<g class="meteor" aria-hidden="true" style="--delay:{delay}s"><path d="M{x} {y}l62 28" stroke="url(#meteor)" stroke-width="1.2"/><circle cx="{x+62}" cy="{y+28}" r="1.3" fill="#fff6ff"/></g>')
    s.append(f'''<text class="totals" x="480" y="555" text-anchor="middle" fill="#e4d0e9" font-size="23">{total:,} contributions<tspan fill="#785d8c">  ·  </tspan>{len(active):,} active days</text>
<text class="range" x="480" y="584" text-anchor="middle" fill="#a992ba" font-size="16">{start.strftime('%d %b %Y')} — {end.strftime('%d %b %Y')} · GitHub contribution calendar</text>
<text class="motto" x="480" y="624" text-anchor="middle" fill="#c4b5fd" font-size="19" font-style="italic">One universe. Endless curiosity.</text>
</svg>
''')
    return ''.join(s)


def atomic_write(path: Path, content: str) -> bool:
    """No write for identical data; a failed fetch/render never touches the output."""
    ET.fromstring(content)
    if path.exists() and path.read_text(encoding="utf-8") == content:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    name = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                         dir=path.parent, delete=False) as tmp:
            name = tmp.name
            tmp.write(content)
        os.replace(name, path)
    finally:
        if name and os.path.exists(name):
            os.unlink(name)
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--user', default='sarapetro')
    parser.add_argument('--output', type=Path, default=Path('assets/contribution-constellation.svg'))
    args = parser.parse_args()
    start, end = window(datetime.now(timezone.utc).date())
    try:
        raw = fetch_calendar(args.user, start, end, os.environ.get('GH_TOKEN', ''))
        days, total = validate_calendar(raw, start, end)
        svg = render(args.user, days, total, start, end)
        changed = atomic_write(args.output, svg)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        # Keep logs free of raw API responses and authorization headers.
        print(f'Constellation update failed ({type(exc).__name__}); previous visualization retained.', file=sys.stderr)
        return 1
    print(f'{"Updated" if changed else "Unchanged"}: {total} contributions, {sum(n > 0 for _, n in days)} active days.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
