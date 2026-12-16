#!/usr/bin/env python3
"""Open fightthecurrent.com.au in a headless browser (like a visitor) and save the page text.

The site is built by script, so a plain read shows no figures. Writes feeds/swim.txt
(rendered text) and feeds/swim.json (figures found: amount raised, goal, km). Runs on
GitHub Actions after tools/fetch_feeds.py. Never signs in, never clicks donate.
"""
import json, os, re, sys
from playwright.sync_api import sync_playwright

URL = "https://fightthecurrent.com.au/"
OUT = sys.argv[1] if len(sys.argv) > 1 else "feeds"


def money(s):
    return int(round(float(s.replace(",", ""))))


def main():
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1280, "height": 2000})
        pg.goto(URL, wait_until="load", timeout=60000)
        try:  # wait for a dollar figure or km to be drawn (the site keeps the network busy)
            pg.wait_for_function("/\\$\\s?[0-9]|[0-9]\\s?km/i.test(document.body.innerText)", timeout=30000)
        except Exception:
            pass
        pg.wait_for_timeout(5000)
        text = pg.inner_text("body")
        b.close()
    lines = [re.sub(r"\s+", " ", l).strip() for l in text.splitlines()]
    text = "\n".join(l for l in lines if l)
    figs = {}
    flat = " ".join(lines)
    m = re.search(r"\$\s?([\d,]+(?:\.\d+)?)\s*(?:raised|of)", flat, re.I)
    if m:
        figs["raised"] = money(m.group(1))
    m = re.search(r"(?:of|goal)[^$]{0,20}\$\s?([\d,]+(?:\.\d+)?)", flat, re.I)
    if m:
        figs["goal"] = money(m.group(1))
    m = re.search(r"([\d,]+(?:\.\d+)?)\s*km\s*(?:swum|done|completed|down)", flat, re.I)
    if m:
        figs["km"] = float(m.group(1).replace(",", ""))
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "swim.txt"), "w", encoding="utf-8") as f:
        f.write("Source: " + URL + " (opened in a headless browser)\n\n" + text + "\n")
    path = os.path.join(OUT, "swim.json")
    old = json.load(open(path)) if os.path.exists(path) else {}
    if old.get("figures") != figs:
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"source": URL, "figures": figs}, f, indent=1)
            f.write("\n")
    print(json.dumps(figs))


if __name__ == "__main__":
    main()
