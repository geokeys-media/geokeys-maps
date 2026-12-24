#!/usr/bin/env python3
"""Draws the 2 baby name charts from data/ into output/. Python 3.9+, nothing to install.

    python3 chart.py
"""
import csv
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "output"
W, H = 1080, 1350
GROUND, INK, SOFT, RULE = "#fbf8f0", "#111111", "#55524a", "#ddd7c8"
FONT = ("'Bebas Neue','Arial Narrow','Avenir Next Condensed','Roboto Condensed',"
        "'Liberation Sans Narrow',Impact,sans-serif-condensed,sans-serif")

# Letter widths in 1/1000 of the font size, so boxes fit the words on any computer.
WIDTHS = {" ": 228, ",": 228, ".": 228, ":": 273, "%": 729, "&": 592, "(": 273, ")": 273, "-": 273, "+": 479,
          "/": 228, "'": 195, "=": 479, "I": 228, "J": 456, "F": 501, "L": 501, "T": 501, "Z": 501, "M": 683,
          "W": 774, "G": 638, "O": 638, "Q": 638, "E": 547, "P": 547, "S": 547, "V": 547, "X": 547, "Y": 547,
          "f": 273, "i": 228, "j": 228, "l": 228, "t": 273, "r": 319, "m": 729, "w": 638, "s": 456, "c": 456,
          "k": 456, "v": 456, "x": 456, "y": 456, "a": 456, "e": 456, "z": 410}


def rows(name):
    with open(HERE / "data" / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def width(s, size):
    return sum(WIDTHS.get(c, 592 if c.isupper() else 456 if c.isdigit() else 501) for c in s) * size / 1000


def text(x, y, s, size, fill=INK, anchor="start", bold=True):
    """One line of text, held to a known width so it can never run out of its space."""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{700 if bold else 400}" fill="{fill}" '
            f'text-anchor="{anchor}" textLength="{width(s, size):.1f}">{escape(s)}</text>')


def label(x, y, s, size, anchor="start"):
    """White capitals on a tight square black box. x, y is the top corner (or top middle)."""
    s = s.upper()
    pad = size * 0.2
    w, h = width(s, size) + 2 * pad, size * 1.06
    left = x - w / 2 if anchor == "middle" else x - w if anchor == "end" else x
    return (f'<rect x="{left:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="#000"/>'
            + text(left + pad, y + size * 0.89, s, size, "#fff"))


def rect(x, y, w, h, fill):
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{fill}"/>'


def line(x1, y1, x2, y2, colour=RULE, w=2):
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{colour}" stroke-width="{w}"/>'


def save(name, alt, parts):
    OUT.mkdir(exist_ok=True)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
           f'font-family="{FONT}">\n<title>{escape(alt)}</title>\n{rect(0, 0, W, H, GROUND)}\n' + "\n".join(parts) + "\n</svg>\n")
    (OUT / name).write_text(svg, encoding="utf-8")
    print("wrote output/" + name)


def heading(lines, sub):
    p = [label(60, 56 + i * 80, s, 70) for i, s in enumerate(lines)]
    y = 56 + len(lines) * 80 + 34
    return p + [text(60, y + i * 36, s, 29, SOFT, bold=False) for i, s in enumerate(sub)]


def footer(lines):
    return [text(60, H - 30 - 28 * (len(lines) - 1 - i), s, 22, SOFT, bold=False) for i, s in enumerate(lines)]


# Provinces as equal tiles: (column, row). This is a layout, not a map with borders.
TILES = {"Limpopo": (1, 0), "North West": (0, 1), "Gauteng": (1, 1), "Mpumalanga": (2, 1), "Northern Cape": (0, 2),
         "Free State": (1, 2), "KwaZulu-Natal": (2, 2), "Western Cape": (0, 3), "Eastern Cape": (1, 3)}

PINK, BLUE = "#c2186b", "#1557b0"


def top_names():
    d = rows("top_names_2025.csv")
    girls, boys = ([(r["name"], int(r["registrations"])) for r in d if r["sex"] == s] for s in ("girls", "boys"))
    both = {n for n, _ in girls} & {n for n, _ in boys}
    p = heading(["Onalerona won", "by 1 baby"],
                ["The 10 most registered first names for girls and boys in South Africa, 2025.",
                 "A yellow edge marks a name that made both lists."])
    scale = 465 / max(n for _, n in girls + boys)
    for x0, colour, title, names in ((60, PINK, "Girls", girls), (555, BLUE, "Boys", boys)):
        p.append(label(x0, 334, title, 40))
        for i, (n, c) in enumerate(names):
            y = 392 + i * 87
            p.append(rect(x0, y, c * scale, 76, colour))
            if n in both:
                p.append(rect(x0, y, 12, 76, "#ffc313"))
            p += [text(x0 + 24, y + 51, n, 36, "#fff"),
                  text(x0 + c * scale - 12, y + 51, f"{c // 1000} {c % 1000:03d}", 36, "#fff", "end")]
    p += footer(["GeoKeys' own processing of the data.",
                 "Source: Stats SA, Recorded live births 2025 (P0305), Table 12, 14 December 2026."])
    save("top_names_2025.svg", "Bar chart. Onalerona leads the girls with 2,196, 1 ahead of Zanokuhle. "
         "Lethabo leads the boys with 2,544. Lethabo, Nkanyezi and Omphile are on both lists.", p)


def by_province():
    total = next(int(r["births_registered"]) for r in rows("births_registered_by_province_2025.csv")
                 if r["province"] == "South Africa")
    first = {(r["province"], r["sex"]): r["name"] for r in rows("top_names_by_province_2025.csv") if r["rank"] == "1"}
    p = heading(["The number 1 names", "in every province"],
                ["The most registered first name for girls and for boys, 2025."])
    size_x, size_y, x0, y0 = 314, 226, 60, 310
    for n, (c, r) in TILES.items():
        x, y = x0 + c * (size_x + 9), y0 + r * (size_y + 9)
        p += [rect(x, y, size_x, size_y / 2, PINK), rect(x, y + size_y / 2, size_x, size_y / 2, BLUE),
              label(x, y, n, 30), text(x + 16, y + 92, first[n, "girls"], 50, "#fff"),
              text(x + 16, y + 188, first[n, "boys"], 50, "#fff")]
    x, y = x0 + 2 * (size_x + 9) + 16, y0 + 3 * (size_y + 9)
    p += [rect(x, y + 16, 28, 28, PINK), text(x + 40, y + 40, "Girls", 32), rect(x + 140, y + 16, 28, 28, BLUE),
          text(x + 180, y + 40, "Boys", 32), text(x, y + 118, f"{total // 1000} {total % 1000:03d}", 60),
          text(x, y + 154, "births registered", 28, SOFT, bold=False), text(x, y + 186, "in all 9 provinces", 28, SOFT, bold=False)]
    p += footer(["Tiles are a layout, not borders. GeoKeys' own processing of the data.",
                 "Source: Stats SA, Recorded live births 2025 (P0305) and its graphic of names by province."])
    save("top_names_by_province_2025.svg", "Tile chart of the most registered girls' and boys' name in each province: "
         + "; ".join(f"{n}, {first[n, 'girls']} and {first[n, 'boys']}" for n in TILES) + ".", p)


if __name__ == "__main__":
    top_names()
    by_province()
