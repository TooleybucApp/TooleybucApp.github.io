#!/usr/bin/env python3
"""Turn the text of GA Connect's "Member GA Handicap Listing" PREVIEW page into the TSV that update_hcp.py reads.

Used by the Tue/Fri handicap task (16 Dec 2026): Claude opens the report in the Claude desktop browser on
John's computer (John signed in), previews men then ladies, saves each page's text (get_page_text) to a file,
then runs:  python3 tools/ga_preview.py men.txt ladies.txt > handicaps.tsv

Each player in the page text is 6 lines: GA handicap, Home/Secondary, "Surname, First", 10-digit Golf ID,
then the two daily handicaps in the order of the column headings printed under the table
(men: "Par 3, Men" then "Blue, Men"; ladies: "Red, Women" then "GA. Par 3, Women").
Output columns: GolfID, Name, Daily, GA, M/F, Par3.  Pending players (no GA handicap) are skipped.
"""
import re
import sys

ID = re.compile(r"^\d{10}$")
GA = re.compile(r"^\+?\d+(\.\d)?$")


def norm_name(n):
    return n.replace("IÁnson", "I'Anson").replace("Á", "'")


def parse(path, sex):
    lines = [l.strip() for l in open(path, encoding="utf-8").read().splitlines()]
    lines = [l for l in lines if l]
    # Column order from the heading text after the table (first page is enough)
    text = "\n".join(lines)
    if sex == "M":
        order = ("par3", "daily")  # Par 3, Men then Blue, Men
        if text.find("Blue, Men", text.find("Home/")) < text.find("Par 3, Men", text.find("Home/")):
            order = ("daily", "par3")
    else:
        order = ("daily", "par3")  # Red, Women then GA. Par 3, Women
        a = text.find("Red,", text.find("Home/"))
        b = text.find("Par 3,", text.find("Home/"))
        if b != -1 and a != -1 and b < a:
            order = ("par3", "daily")
    rows, total = [], None
    for i, l in enumerate(lines):
        if ID.match(l) and i >= 3 and i + 2 < len(lines):
            ga, home, name = lines[i - 3], lines[i - 2], lines[i - 1]
            v1, v2 = lines[i + 1], lines[i + 2]
            if home not in ("Home", "Secondary"):
                continue
            if not GA.match(ga):
                continue  # Pending – no handicap yet
            vals = dict(zip(order, (v1, v2)))
            if not (re.match(r"^\+?\d+$", vals["daily"]) and re.match(r"^\+?\d+$", vals["par3"])):
                continue
            rows.append((l, norm_name(name), vals["daily"], ga, sex, vals["par3"]))
        m = re.match(r"^(\d+)$", l)
        if m and i + 1 < len(lines) and lines[i + 1] == "members":
            total = int(m.group(1))
    return rows, total


def main():
    if len(sys.argv) != 3:
        sys.exit("usage: ga_preview.py men.txt ladies.txt > handicaps.tsv")
    out, seen = [], set()
    for path, sex in ((sys.argv[1], "M"), (sys.argv[2], "F")):
        rows, total = parse(path, sex)
        sys.stderr.write(f"{'Men' if sex == 'M' else 'Ladies'}: {len(rows)} with a handicap (report says {total} members)\n")
        for r in rows:
            if r[0] in seen:
                sys.stderr.write(f"duplicate Golf ID {r[0]} skipped\n")
                continue
            seen.add(r[0])
            out.append(r)
    for r in out:
        print("\t".join(r))


if __name__ == "__main__":
    main()
