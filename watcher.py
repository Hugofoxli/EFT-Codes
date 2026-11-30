#!/usr/bin/env python3
"""Tarkov promo code watcher.

Checks RSS feeds for new posts about Escape from Tarkov promo codes and
posts anything new to a Discord webhook. Standard library only.

Environment:
  DISCORD_WEBHOOK_URL  - required, the webhook of your Discord channel
  STATE_FILE           - optional, defaults to seen.json
"""
import json
import os
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from html import unescape

WEBHOOK = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
STATE_FILE = os.environ.get("STATE_FILE", "seen.json")
USER_AGENT = "tarkov-code-watcher/1.0 (personal notification script)"
MAX_SEEN = 2000  # keep the state file small

FEEDS = [
    {
        "name": "r/EscapefromTarkov",
        "url": "https://www.reddit.com/r/EscapefromTarkov/search.rss?"
        + urllib.parse.urlencode(
            {"q": "promo OR code", "restrict_sr": "1", "sort": "new", "t": "week"}
        ),
    },
    {
        "name": "r/EFT",
        "url": "https://www.reddit.com/r/EFT/search.rss?"
        + urllib.parse.urlencode(
            {"q": "promo OR code", "restrict_sr": "1", "sort": "new", "t": "week"}
        ),
    },
    {
        "name": "Google News",
        "require_tarkov": True,  # news search also returns unrelated games
        "url": "https://news.google.com/rss/search?"
        + urllib.parse.urlencode(
            {"q": '"Escape from Tarkov" promo code when:7d', "hl": "en-US", "gl": "US", "ceid": "US:en"}
        ),
    },
]

# A post must mention one of these to count as relevant.
KEYWORDS = re.compile(r"\b(promo|promocode|promo-code|redeem|activation code|free code|new code|codes?)\b", re.I)
# Posts that mention "code" but are about something else.
NOISE = re.compile(r"\b(error code|source code|cheat|hack|bug|crash|BE error|code \d{3,})\b", re.I)

# Must appear in news items, so other games' code articles are ignored.
TARKOV = re.compile(r"\b(tarkov|EFT|battlestate|BSG)\b", re.I)

# Things that look like codes: dashed blocks (6NU9-UFK1-...) or ALL-CAPS words 5+ chars.
CODE_DASHED = re.compile(r"\b[A-Z0-9]{3,6}(?:-[A-Z0-9]{3,6}){1,5}\b")
CODE_WORD = re.compile(r"\b[A-Z][A-Z0-9]{4,19}\b")
NOT_CODES = {
    "TARKOV", "ESCAPE", "PROMO", "CODES", "BATTLESTATE", "GAMES", "UPDATE", "PATCH",
    "WIPE", "EVENT", "SEASON", "TWITCH", "DROPS", "REDDIT", "DISCORD", "STEAM",
    "ARENA", "KORD", "BREACH", "LABS", "STREETS", "WOODS", "CUSTOMS", "INTERCHANGE",
    "RESERVE", "SHORELINE", "LIGHTHOUSE", "FACTORY", "GROUND", "ZERO", "FREE",
    "ACTIVE", "EXPIRED", "WORKING", "LAUNCHER", "HTTPS", "AMP", "QUOT", "EDGE",
    "UNHEARD", "STANDARD", "EDITION", "NOVEMBER", "DECEMBER", "JANUARY", "FEBRUARY",
    "MARCH", "APRIL", "JUNE", "JULY", "AUGUST", "SEPTEMBER", "OCTOBER", "PMC", "SCAV",
}


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read()


def strip_html(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", unescape(text)).strip()


def parse_feed(xml_bytes):
    """Return list of dicts (id, title, link, summary) for RSS 2.0 or Atom feeds."""
    root = ET.fromstring(xml_bytes)
    items = []
    atom = "{http://www.w3.org/2005/Atom}"
    # RSS 2.0
    for item in root.iter("item"):
        link = (item.findtext("link") or "").strip()
        items.append({
            "id": (item.findtext("guid") or link).strip(),
            "title": strip_html(item.findtext("title")),
            "link": link,
            "summary": strip_html(item.findtext("description")),
        })
    # Atom (Reddit uses this)
    for entry in root.iter(atom + "entry"):
        link_el = entry.find(atom + "link")
        link = link_el.get("href", "") if link_el is not None else ""
        items.append({
            "id": (entry.findtext(atom + "id") or link).strip(),
            "title": strip_html(entry.findtext(atom + "title")),
            "link": link,
            "summary": strip_html(entry.findtext(atom + "content") or entry.findtext(atom + "summary")),
        })
    return items


def is_relevant(item, require_tarkov=False):
    text = f"{item['title']} {item['summary']}"
    if require_tarkov and not TARKOV.search(text):
        return False
    if not KEYWORDS.search(text):
        return False
    if NOISE.search(item["title"]):
        return False
    return True


def find_codes(text):
    found = []
    for m in CODE_DASHED.findall(text):
        if any(c.isdigit() for c in m) and m not in found:
            found.append(m)
    for m in CODE_WORD.findall(text):
        if m not in NOT_CODES and m not in found and not any(m in d for d in found):
            found.append(m)
    return found[:10]


def post_to_discord(source, item, codes):
    desc = item["summary"][:300] + ("…" if len(item["summary"]) > 300 else "")
    embed = {
        "title": item["title"][:250] or "New post",
        "url": item["link"],
        "description": desc,
        "color": 0xC8A04A,
        "footer": {"text": source},
    }
    if codes:
        embed["fields"] = [{
            "name": "Possible codes",
            "value": "\n".join(f"`{c}`" for c in codes)[:1000],
        }]
    payload = json.dumps({"username": "Tarkov Code Watcher", "embeds": [embed]}).encode()
    req = urllib.request.Request(
        WEBHOOK, data=payload,
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT},
    )
    urllib.request.urlopen(req, timeout=20).read()


def load_state():
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def save_state(seen):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump({"seen": seen[-MAX_SEEN:]}, f, indent=0)


def main():
    if not WEBHOOK:
        print("DISCORD_WEBHOOK_URL is not set", file=sys.stderr)
        return 1

    state = load_state()
    first_run = state is None
    seen = state["seen"] if state else []
    seen_set = set(seen)
    sent = 0

    for feed in FEEDS:
        try:
            items = parse_feed(fetch(feed["url"]))
        except Exception as e:  # one broken feed must not stop the others
            print(f"[{feed['name']}] skipped: {e}", file=sys.stderr)
            continue
        print(f"[{feed['name']}] {len(items)} items")
        for item in reversed(items):  # oldest first, so Discord order is chronological
            if not item["id"] or item["id"] in seen_set:
                continue
            seen.append(item["id"])
            seen_set.add(item["id"])
            if first_run or not is_relevant(item, feed.get("require_tarkov", False)):
                continue
            codes = find_codes(f"{item['title']} {item['summary']}")
            try:
                post_to_discord(feed["name"], item, codes)
                sent += 1
            except Exception as e:
                print(f"Discord post failed: {e}", file=sys.stderr)

    save_state(seen)
    if first_run:
        print("First run: stored current posts as seen, nothing sent.")
    print(f"Sent {sent} notification(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
