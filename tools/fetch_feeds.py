#!/usr/bin/env python3
"""Read the Club's public web sources and save them in feeds/ for the app update runs.

Runs on GitHub Actions (.github/workflows/fetch-feeds.yml). The Claude update runs
read feeds/ from the repository instead of fetching the web themselves.
Only public pages are read; nothing is signed in to and nothing is posted.
Writes:
  feeds/<name>.txt      page text (tags stripped) - what the update runs read
  feeds/events.json     website events (title, link, date, modified) + each event page's text
  feeds/instagram.json  Instagram post links found on the Club website footer
  feeds/status.json     per source: ok/fail, HTTP status, when the content last changed
"""
import html, json, os, re, sys, urllib.request
from datetime import datetime, timezone

UA = "Mozilla/5.0 (compatible; TooleybucApp-feed/1.0; +https://tooleybucapp.github.io)"
OUT = sys.argv[1] if len(sys.argv) > 1 else "feeds"
SOURCES = {
    "bookatee": "https://www.bookatee.com.au/Tooleybuc/?club=Tooleybuc&clubid=41&Submit=Book",
    "whatson": "https://tooleybucsc.com.au/get-involved-with-special-entertainment-and-regular-events-at-your-club/",
    "home": "https://tooleybucsc.com.au/",
    "swim": "https://fightthecurrent.com.au/",
}
EVENTS_API = ("https://tooleybucsc.com.au/wp-json/wp/v2/mec-events?per_page=30&orderby=date"
              "&order=desc&_fields=title,link,date,modified")


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/json;q=0.9,*/*;q=0.8"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.status, r.read().decode("utf-8", "replace")


def text_of(page):
    page = re.sub(r"(?is)<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", page)
    page = re.sub(r"(?i)<br\s*/?>|</(p|div|li|tr|h\d|td|th|section|article)>", "\n", page)
    page = re.sub(r"<[^>]+>", " ", page)
    page = html.unescape(page)
    lines = [re.sub(r"[ \t ]+", " ", l).strip() for l in page.splitlines()]
    out, prev = [], None
    for l in lines:
        if l and l != prev:
            out.append(l)
        prev = l
    return "\n".join(out) + "\n"


def write(name, content):
    path = os.path.join(OUT, name)
    old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
    if old != content:
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
    return old != content


def main():
    os.makedirs(OUT, exist_ok=True)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    sp = os.path.join(OUT, "status.json")
    status = json.load(open(sp)) if os.path.exists(sp) else {}
    new = {}

    def record(name, ok, code=None, changed=False, err=None):
        prev = status.get(name, {})
        s = {"ok": ok, "http": code}
        if err:
            s["error"] = err[:200]
        s["content_changed"] = now if changed else prev.get("content_changed")
        new[name] = s

    raw_home = ""
    for name, url in SOURCES.items():
        try:
            code, page = get(url)
            if name == "home":
                raw_home = page
            txt = text_of(page)
            if name == "bookatee":  # drop the per-day booking counts (they change all day)
                txt = "".join(l for l in txt.splitlines(True) if not re.fullmatch(r"\d+\n?", l))
            changed = write(name + ".txt", "Source: " + url + "\n\n" + txt)
            record(name, True, code, changed)
        except Exception as e:  # keep the last good copy, mark the failure
            record(name, False, getattr(e, "code", None), err=repr(e))

    # Instagram post links in the website footer (latest posts, page order)
    if raw_home:
        links = []
        for m in re.finditer(r"https?://(?:www\.)?instagram\.com/(?:p|reel)/[A-Za-z0-9_-]+/?", raw_home):
            u = m.group(0).rstrip("/") + "/"
            if u not in links:
                links.append(u)
        record("instagram", True, 200, write("instagram.json", json.dumps({"links": links}, indent=1) + "\n"))

    # Website events + each event page's text
    try:
        code, body = get(EVENTS_API)
        events = json.loads(body)
        out = []
        for ev in events:
            item = {"title": html.unescape((ev.get("title") or {}).get("rendered", "")),
                    "link": ev.get("link"), "date": ev.get("date"), "modified": ev.get("modified")}
            try:
                _, pg = get(item["link"])
                item["page_text"] = text_of(pg)[:6000]
            except Exception as e:
                item["page_error"] = repr(e)[:200]
            out.append(item)
        record("events", True, code, write("events.json", json.dumps(out, indent=1, ensure_ascii=False) + "\n"))
    except Exception as e:
        record("events", False, getattr(e, "code", None), err=repr(e))

    keys = [k for k in new]
    moved = any(new[k].get("ok") != status.get(k, {}).get("ok") or
                new[k].get("content_changed") != status.get(k, {}).get("content_changed") for k in keys)
    new["_note"] = ("content_changed = when that source's saved text last changed (UTC). "
                    "ok=false means the last read failed and the saved copy is older.")
    new["_last_update"] = now if moved else status.get("_last_update", now)
    write("status.json", json.dumps(new, indent=1, sort_keys=True) + "\n")
    print(json.dumps(new, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
