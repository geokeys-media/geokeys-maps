#!/usr/bin/env python3
"""Draws the 3 GDP charts from data/ into output/. Python 3.9+, nothing to install.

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


def rebasing():
    d = rows("gdp_before_and_after_rebasing_2018-2025.csv")
    p = heading(["The same economy,", "counted better"],
                ["South Africa's GDP in rand, before and after the October 2026 recount.",
                 "Nobody got richer. Stats SA found more of what was already there."])
    x0, y0, step, bar, scale = 150, 400, 98, 66, 690 / 8043.8
    p += [rect(x0, 334, 26, 26, "#1557b0"), text(x0 + 36, 356, "Old count (base year 2015)", 27),
          rect(x0 + 390, 334, 26, 26, "#f29f05"), text(x0 + 426, 356, "Added by the recount (base year 2022)", 27)]
    for i, r in enumerate(d):
        y = y0 + i * step
        old, new = float(r["gdp_old_base_2015_r_billion"]), float(r["gdp_rebased_base_2022_r_billion"])
        p += [text(60, y + 45, r["year"], 36), rect(x0, y, old * scale - 2, bar, "#1557b0"),
              rect(x0 + old * scale, y, (new - old) * scale, bar, "#f29f05"),
              text(x0 + 16, y + 45, f"R{old / 1000:.2f} trillion", 32, "#fff"),
              text(x0 + new * scale + 14, y + 45, f"+R{new - old:.0f} billion", 32)]
    p += footer(["Money of the day, not adjusted for inflation. GeoKeys' own processing of the data.",
                 "Source: Stats SA (P0441.2, 2025), South African Reserve Bank, World Bank WDI (16 Dec 2026)."])
    save("gdp_before_and_after_rebasing.svg",
         "Bar chart. The recount added R188 billion to 2018 and R402 billion to 2025, which is now R8.04 trillion.", p)


def slice_per_person():
    d = [(int(r["year"]), int(r["real_gdp_per_person_constant_2022_r"])) for r in rows("real_gdp_per_person_2002-2025.csv")]
    peak, last, first = max(d, key=lambda r: r[1]), d[-1], d[0]
    fall = (1 - last[1] / peak[1]) * 100
    p = heading(["The pot grew.", "Your slice shrank."],
                ["South Africa's GDP divided by every person, with inflation taken out.",
                 f"The slice peaked in {peak[0]}. By {last[0]} it was {fall:.1f}% smaller."])
    x0, x1, top, bottom, lo, hi = 150, 1010, 390, 1180, 90000, 130000
    X = lambda y: x0 + (y - 2002) / 23 * (x1 - x0)
    Y = lambda v: bottom - (v - lo) / (hi - lo) * (bottom - top)
    for v in range(90000, 130001, 10000):
        p += [line(x0, Y(v), x1, Y(v)), text(x0 - 14, Y(v) + 9, f"R{v // 1000} 000", 25, SOFT, "end", False)]
    for y in (2002, 2005, 2010, 2015, 2020, 2025):
        p.append(text(X(y), bottom + 40, str(y), 27, SOFT, "middle", False))
    p.append('<polyline fill="none" stroke="#1557b0" stroke-width="8" stroke-linejoin="round" points="'
             + " ".join(f"{X(y):.1f},{Y(v):.1f}" for y, v in d) + '"/>')
    money = lambda v: f"R{v // 1000} {v % 1000:03d}"
    low = dict(d)[2020]
    for (y, v), dy, anchor in ((first, 28, "start"), (peak, -76, "middle"), ((2020, low), 28, "middle"), (last, -104, "end")):
        p.append(f'<circle cx="{X(y):.1f}" cy="{Y(v):.1f}" r="11" fill="#c2186b" stroke="{GROUND}" stroke-width="3"/>')
        p.append(label(X(y) + (14 if anchor == "end" else 0), Y(v) + dy, f"{y}: {money(v)}", 34, anchor))
    p += footer(["The scale starts at R90 000, not 0, so the dips look steeper than they are. Constant 2022 rand.",
                 "GeoKeys' own processing. Source: World Bank WDI (16 Dec 2026), Stats SA population (P0302, 2025)."])
    save("real_gdp_per_person.svg",
         f"Line chart. Real GDP per person rose to {money(peak[1])} in {peak[0]} and was {money(last[1])} in {last[0]}.", p)


def provinces():
    d = [r for r in rows("provincial_gdp_2014-2024_pre_rebase.csv") if r["year"] == "2024"]
    per = {r["province"]: int(r["gdp_per_person_current_r"]) for r in d}
    national = per.pop("South Africa")
    order = sorted(per, key=per.get, reverse=True)
    p = heading(["The slice per person,", "by province"],
                ["2024 GDP divided by the people living there. Darker means more per person.",
                 "These are the old figures, from before the October 2026 recount."])
    ramp = ["#0b3a7a", "#134f9e", "#1f66bf", "#3b80d2", "#5c98df", "#7fb0e9", "#a0c6f1", "#bdd8f6", "#d6e7fa"]
    size_x, size_y, x0, y0 = 314, 216, 60, 340
    for n in order:
        c, r = TILES[n]
        x, y, i = x0 + c * (size_x + 9), y0 + r * (size_y + 9), order.index(n)
        ink = "#fff" if i < 4 else INK
        p += [rect(x, y, size_x, size_y, ramp[i]), label(x + 16, y + 16, n, 34),
              text(x + 16, y + 140, f"R{per[n] / 1000:.0f} 000", 66, ink),
              text(x + 16, y + 188, f"Number {i + 1} of 9", 28, ink)]
    x, y = x0 + 2 * (size_x + 9), y0 + 3 * (size_y + 9)
    p += [text(x + 16, y + 56, "South Africa", 32), text(x + 16, y + 116, f"R{national / 1000:.0f} 000", 60),
          text(x + 16, y + 156, "per person, 2024", 28, SOFT, bold=False)]
    p += footer(["Tiles are a layout, not borders. GDP per person is what is produced there, not what people earn.",
                 "PRE-REBASE. GeoKeys' own processing. Source: Stats SA P0441.2 (18 Sep 2025) and P0302 (2025)."])
    save("gdp_per_person_by_province_2024_pre_rebase.svg",
         "Tile chart. Gauteng has the most GDP per person in 2024 and the Eastern Cape the least, on pre-rebase figures.", p)


if __name__ == "__main__":
    rebasing()
    slice_per_person()
    provinces()
