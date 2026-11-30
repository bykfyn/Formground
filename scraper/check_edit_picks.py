"""
Lists the pieces the Edits show that are gone (2026-11-29: Luke Hope removed the Atoll bowl from their shop, the link
check dropped it, and the Nordic noir room was left with a hole on its board that nothing reported).

Covers the three kinds of hand-picked Edit:
  - room Edits (data/looks.json): the board picks and the hub tile
  - themed Edits (THEMES in generate_themed_edit_pages.py): picks, hero and banner photos, swapped-in pieces
  - profile Edits (data/creator_texts.json): the picks and hero, which are named by photo address
and, since 2026-11-30, the cards a themed Edit without picks fills in by itself: those pages keep showing a piece whose
page is flagged, linked to the maker's home page, and nothing else reports it.

A themed Edit's names are matched as its page builder matches them: one name can stand for several colours of a piece.
A piece is gone when the link check has flagged its page as not found (link_dead), when it is no longer in the catalogue
under that name (removed, or renamed by a scrape), or when it has no photo. A flag can be wrong (a maker's site may answer
the daily check differently from a visitor), so the page is opened before anything is changed. Each comes with possible replacements from the same maker:
names close to the old one first (often a rename), then pieces of the same category. Nothing is replaced automatically:
choosing the piece is part of editing the Edit.

    python3 scraper/check_edit_picks.py                  # print the list; exit 2 if anything is gone
    python3 scraper/check_edit_picks.py --report FILE    # write the list to FILE (empty if nothing is gone); exit 0

The daily link check (.github/workflows/check_links.yml) runs the second form and keeps a GitHub issue, "Edit pieces to
replace", in step with the file: opened when a piece goes, updated when the list changes, closed when it is empty.
"""

import argparse
import difflib
import json
import os
import sqlite3
import sys
from pathlib import Path

SCRAPER_DIR = Path(__file__).parent
REPO = SCRAPER_DIR.parent
sys.path.insert(0, str(SCRAPER_DIR))
sys.path.insert(0, str(REPO / "backend"))

SITE_URL = "https://formground.com"
DB_PATH = REPO / "data" / "formground.db"
LOOKS_PATH = REPO / "data" / "looks.json"

GONE_PAGE = "the link check got \"page not found\""
NOT_FOUND = "not in the catalogue under this name (removed or renamed)"
NO_PHOTO = "no photo any more"
PHOTO_NOT_FOUND = "no piece has this photo any more (removed, or the maker changed the photo)"

AUTOMATIC = "filled in automatically"      # the role of a card no one chose

SUGGESTIONS = 3
CLOSE_NAME = 0.75          # how alike two names must be (difflib ratio) to be offered as a possible rename


def hand_picks():
    """Every hand-picked piece: a dict with edit, title, file, role and either (brand, name) or image."""
    for look in json.loads(LOOKS_PATH.read_text()):
        base = {"edit": look["slug"], "title": look["title"], "file": "data/looks.json"}
        for p in look["picks"]:
            yield {**base, "role": f"{p['label']} on the board", "brand": p["brand"], "name": p["name"]}
        yield {**base, "role": "tile on the Edits hub", "brand": look["hub"]["brand"], "name": look["hub"]["name"]}

    import generate_themed_edit_pages as themed
    for theme in themed.THEMES:
        base = {"edit": theme["slug"], "title": theme["title"], "file": "scraper/generate_themed_edit_pages.py"}
        # what the page builder matches a name against: the picks against the pieces with colours grouped under one name,
        # the cover photos against the cards on the page, a swap against the catalogue alone (all then fall back to it)
        products = theme["fetch"]()
        grouped = {(c["brand"], c["product_name"]): c for c in themed._group_color_variants(products)[0]}
        cards = {(c["brand"], c["product_name"]): c for c in themed.capped_edit_cards(theme, products)[0]}
        groups = [("hand pick", theme.get("picks") or [], grouped),
                  ("cover photo", [theme["hero_image"]] if theme.get("hero_image") else [], cards),
                  ("banner pick", theme.get("carousel_picks") or [], cards),
                  ("swapped-in piece", [incoming for _, incoming in theme.get("swap", [])], {})]
        for role, keys, matched in groups:
            for brand, name in keys:
                yield {**base, "role": role, "brand": brand, "name": name, "shown": matched.get((brand, name))}

    import creator_texts
    for entry in creator_texts.load().values():
        edit = entry.get("edit")
        if not edit or entry["group"] == "architects":      # houses are not products
            continue
        base = {"edit": edit["slug"], "title": f"In profile: {entry['name']}", "file": "data/creator_texts.json"}
        for image in edit["picks"]:
            yield {**base, "role": "pick", "image": image}
        yield {**base, "role": "hero photo", "image": edit["hero"]}


def automatic_cards():
    """Every card a themed Edit fills in by itself (not a pick or a swapped-in piece), in the shape hand_picks() gives."""
    import generate_themed_edit_pages as themed
    for theme in themed.THEMES:
        if theme.get("picks"):
            continue
        chosen = {incoming for _, incoming in theme.get("swap", [])}
        for card in themed.capped_edit_cards(theme, theme["fetch"]())[0]:
            if (card["brand"], card["product_name"]) in chosen:
                continue
            yield {"edit": theme["slug"], "title": theme["title"], "file": "scraper/generate_themed_edit_pages.py",
                   "role": AUTOMATIC, "brand": card["brand"], "name": card["product_name"], "shown": card}


def shown_pieces():
    """Everything the check covers: the hand picks, then the automatically filled cards."""
    yield from hand_picks()
    yield from automatic_cards()


def _state(conn, pick):
    """(why it is gone or None, the catalogue row if there is one)."""
    if pick.get("shown") is not None:
        rows = [pick["shown"]]
    elif "image" in pick:
        rows = conn.execute("SELECT * FROM products WHERE image_url = ?", (pick["image"],)).fetchall()
        if not rows:
            return PHOTO_NOT_FOUND, None
    else:
        rows = conn.execute("SELECT * FROM products WHERE brand = ? AND product_name = ?", (pick["brand"], pick["name"])).fetchall()
        if not rows:
            return NOT_FOUND, None
    alive = [r for r in rows if not r["link_dead"]]
    if not alive:
        return GONE_PAGE, rows[0]
    if not any(r["image_url"] for r in alive):
        return NO_PHOTO, alive[0]
    return None, alive[0]


def suggestions(conn, brand, name, category, taken):
    """Up to SUGGESTIONS live pieces by the same maker: names close to the old one first, then the same category."""
    rows = conn.execute("SELECT product_name, product_url, category FROM products WHERE brand = ? AND link_dead = 0 "
                        "AND image_url != '' ORDER BY product_name", (brand,)).fetchall()
    by_name = {}
    for r in rows:
        if r["product_name"] not in taken:
            by_name.setdefault(r["product_name"], r)
    close = [n for n in by_name if n.casefold().startswith(name.casefold())]       # "Pressure Stool" -> "Pressure Stool, Blue"
    close += difflib.get_close_matches(name, list(by_name), SUGGESTIONS, CLOSE_NAME)
    same_kind = [n for n, r in by_name.items() if category and r["category"] == category]
    chosen = list(dict.fromkeys(close + same_kind))[:SUGGESTIONS]
    return [(n, by_name[n]["product_url"]) for n in chosen]


def find_gone(conn, picks):
    """The picks that are gone, one per Edit and piece (a piece used twice in an Edit lists both roles)."""
    picks = list(picks)
    used = {}
    for p in picks:
        if "name" in p:
            used.setdefault(p["edit"], set()).add(p["name"])
    gone = {}
    for p in picks:
        why, row = _state(conn, p)
        if why is None:
            continue
        brand = p.get("brand") or (row["brand"] if row else "")
        name = p.get("name") or (row["product_name"] if row else "")
        key = (p["edit"], brand, name or p.get("image"))
        if key in gone:
            if p["role"] not in gone[key]["roles"]:
                gone[key]["roles"].append(p["role"])
            continue
        category = row["category"] if row else ""
        gone[key] = {"edit": p["edit"], "title": p["title"], "file": p["file"], "roles": [p["role"]], "brand": brand,
                     "name": name, "image": p.get("image", ""), "why": why,
                     "options": suggestions(conn, brand, name, category, used.get(p["edit"], set())) if brand and name else []}
    return list(gone.values())


def _plain(text):
    """Product names are the makers' own text: no accidental mentions or broken markup in the GitHub issue."""
    return text.replace("@", "(at)").replace("`", "'").replace("[", "(").replace("]", ")").strip()


def report(gone):
    """The list as Markdown ("" when nothing is gone). No dates, so an unchanged list gives an unchanged text."""
    if not gone:
        return ""
    automatic = sum(g["roles"] == [AUTOMATIC] for g in gone)
    lines = [f"{len(gone)} piece(s) shown in the Edits are gone or flagged: {len(gone) - automatic} chosen by hand and "
             f"{automatic} filled in automatically. A \"page not found\" flag can be wrong, so open the maker's page before "
             "changing anything.", "",
             "For a piece chosen by hand, choose a replacement in the file named, then rebuild the site. Until then: a pick is "
             "usually left out, so the Edit shows one card fewer (a room board widens the other tiles in that row); a missing "
             "cover photo is replaced by another on the Edits page; and a themed Edit can keep showing a flagged piece, linked "
             "to the maker's home page.", "",
             "A card filled in automatically stays on its page, linked to the maker's home page. To take it out, add it to "
             "that Edit's \"drop\" list (another piece takes the place), or name a replacement under \"swap\".", ""]
    by_edit = {}
    for g in gone:
        by_edit.setdefault((g["title"], g["edit"], g["file"]), []).append(g)
    for (title, slug, file), items in sorted(by_edit.items()):
        lines += [f"### [{_plain(title)}]({SITE_URL}/edits/{slug}.html)", f"Change it in `{file}`.", ""]
        for g in items:
            what = f"**{_plain(g['brand'])}: {_plain(g['name'])}**" if g["name"] else f"photo `{g['image'].replace('`', '')}`"
            line = f"- {what} ({', '.join(g['roles'])}): {g['why']}."
            if g["options"]:
                line += " Possible replacements: " + ", ".join(f"[{_plain(n)}]({u})" for n, u in g["options"]) + "."
            lines.append(line)
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description="List the pieces shown in the Edits that are gone or flagged.")
    parser.add_argument("--report", help="write the list to this file (empty if nothing is gone) and exit 0")
    args = parser.parse_args(argv)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    gone = find_gone(conn, shown_pieces())
    conn.close()
    text = report(gone)
    print(text or "Every piece the Edits show is still there.")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary and text:
        with open(summary, "a") as f:
            f.write("## Edit pieces to replace\n\n" + text)
    if args.report:
        Path(args.report).write_text(text)
        return 0
    return 2 if gone else 0


if __name__ == "__main__":
    sys.exit(main())
