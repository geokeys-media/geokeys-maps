#!/usr/bin/env python3
"""Draw the 3-circle PSL chart from data/psl_clubs.csv.

Run it:   python3 chart.py
You get:  output/psl_venn.svg  (open it in any browser)

Needs Python 3.9 or newer and nothing else.
"""
import csv
import math
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data" / "psl_clubs.csv"
OUT = HERE / "output" / "psl_venn.svg"

WIDTH, HEIGHT = 2400, 1720
GROUND, INK = "#F6F3EA", "#0B0B0B"
FONT = "'Bebas Neue','Arial Narrow',Impact,sans-serif"

# column in the CSV: (centre x, centre y, radius, colour)
CIRCLES = {
    "promotion": (690, 960, 610, "#2456E6"),
    "major_cup": (1240, 880, 490, "#0C9A5B"),
    "league": (1330, 1240, 335, "#F2A100"),
}


def rows(columns, top, count, step=66):
    """A block of positions, filled left to right and then down."""
    return [(x, top + i * step) for i in range(count) for x in columns]


# Where the names of each group go. The biggest clubs by seasons played come first.
SPOTS = {
    ("promotion",): rows([285, 575], 640, 10) + [(430, 1300)],
    ("promotion", "major_cup"): [(1010, 590), (915, 656), (1095, 656)]
        + [(890, 722), (1130, 722)] + rows([912, 1155], 788, 2) + rows([905], 920, 3),
    ("major_cup",): rows([1510], 690, 3),
    ("major_cup", "league"): rows([1435], 1040, 4),
    ("promotion", "major_cup", "league"): rows([1150], 1125, 2),
    ("league",): [(1360, 1465)],
    (): rows([2030], 560, 8, step=112),
}
ENTRY = {"founder": "Founder member, 1996", "bought": "Bought another club's place"}


def read_clubs():
    with DATA.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def group_of(club):
    return tuple(k for k in CIRCLES if club[k] == "true")


def label(x, y, text, size=38):
    """White capitals on a tight black box. Returns the SVG and the box."""
    text = text.upper()
    width = sum(0.22 if c in " .,:'" else 0.44 for c in text) * size
    w, h = width + size * 0.44, size * 1.16
    box = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
    svg = (
        f'<rect x="{box[0]:.1f}" y="{box[1]:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{INK}"/>'
        f'<text x="{x - width / 2:.1f}" y="{y + size * 0.355:.1f}" font-size="{size}" fill="#FFFFFF" '
        f'textLength="{width:.1f}" lengthAdjust="spacingAndGlyphs">{escape(text)}</text>'
    )
    return svg, box


def plain(x, y, text, size, colour=INK, anchor="start"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{colour}" text-anchor="{anchor}" '
            f'font-family="Arial,Helvetica,sans-serif">{escape(text)}</text>')


def check_box(box, group, name):
    """Stop if a name crosses the edge of a circle it belongs in, or touches one it does not."""
    for key, (cx, cy, r, _) in CIRCLES.items():
        far = max(math.hypot(x - cx, y - cy) for x in box[0::2] for y in box[1::2])
        near = math.hypot(cx - min(max(cx, box[0]), box[2]), cy - min(max(cy, box[1]), box[3]))
        if key in group and far > r - 6:
            raise SystemExit(f"{name} crosses the edge of the {key} circle. Move it in SPOTS.")
        if key not in group and near < r + 6:
            raise SystemExit(f"{name} touches the {key} circle. Move it in SPOTS.")


def main():
    clubs = read_clubs()
    groups = {spot: [] for spot in SPOTS}
    for club in clubs:
        groups[group_of(club)].append(club)
    count = {k: sum(c[k] == "true" for c in clubs) for k in CIRCLES}
    none = len(groups[()])

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" '
        f'width="{WIDTH}" height="{HEIGHT}" font-family="{FONT}" role="img">',
        f"<title>{len(clubs)} South African Premiership clubs since 1996, sorted by what they won</title>",
        f'<rect width="{WIDTH}" height="{HEIGHT}" fill="{GROUND}"/>',
        f'<text x="80" y="142" font-size="112" fill="{INK}">{none} CLUBS WON NONE OF THE 3</text>',
        plain(80, 208, f"{len(clubs)} clubs have played in the South African Premiership since 1996.", 38),
        plain(80, 258, "Each one is placed by what it won: promotion, a major cup or the league.", 38),
    ]
    for cx, cy, r, colour in CIRCLES.values():
        svg.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{colour}" fill-opacity="0.3" '
                   f'stroke="{colour}" stroke-width="6"/>')

    boxes = []

    def put(x, y, text, size=38):
        piece, box = label(x, y, text, size)
        for other, other_text in boxes:
            if box[0] < other[2] and other[0] < box[2] and box[1] < other[3] and other[1] < box[3]:
                raise SystemExit(f"{text} overlaps {other_text}. Move it in SPOTS.")
        if box[0] < 20 or box[2] > WIDTH - 20:
            raise SystemExit(f"{text} runs off the page.")
        boxes.append((box, text))
        svg.append(piece)
        return box

    put(420, 392, f"Won promotion: {count['promotion']}", 60)
    put(1400, 392, f"Won a major cup: {count['major_cup']}", 60)
    put(1330, 1632, f"Won the league: {count['league']}", 60)
    put(2030, 455, f"Won none of the 3: {none}", 60)

    for group, spots in SPOTS.items():
        members = sorted(groups[group], key=lambda c: (-int(c["seasons_count"]), c["club"]))
        if len(members) != len(spots):
            raise SystemExit(f"{len(members)} clubs but {len(spots)} positions for {group or 'none'}. Edit SPOTS.")
        for club, (x, y) in zip(members, spots):
            box = put(x, y, club["short_name"])
            check_box(box, group, club["club"])
            if not group:
                svg.append(plain(x, y + 52, ENTRY[club["entry_type"]], 27, anchor="middle"))

    svg += [
        plain(1760, 1590, "Seasons 1996-97 to 2026-27.", 27),
        plain(1760, 1626, "Trophies from 9 August 1996 to 24 December 2026.", 27),
        plain(1760, 1662, "Facts: Wikipedia and RSSSF. Chart: GeoKeys.", 27),
        "</svg>",
    ]
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("\n".join(svg) + "\n", encoding="utf-8")

    print(f"{len(clubs)} clubs: promotion {count['promotion']}, major cup {count['major_cup']}, "
          f"league {count['league']}, none {none}")
    print(f"Saved output/{OUT.name}")


if __name__ == "__main__":
    main()
