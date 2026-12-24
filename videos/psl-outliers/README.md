# The outliers of the PSL

**Which South African Premiership clubs never won promotion, a major cup or the league?**

51 clubs have played in the league since it began in 1996. 43 of them won at least 1 of the 3. **8 won none.**

[Watch the video on TikTok](https://www.tiktok.com/@geokeys70/video/7720949145799789845)

![3 overlapping circles with the names of 51 clubs. 8 clubs sit outside all 3 circles.](output/psl_venn.svg)

## What we found

| Won since 1996 | Clubs |
|---|---|
| Promotion | 35 |
| A major cup | 21 |
| The league | 7 |
| None of the 3 | 8 |

The first 3 rows overlap, because a club can win more than one thing.

The 8 split in half. Hellenic, Vaal Professionals, Real Rovers and Michau Warriors were founder members in 1996. Marumo Gallants, Royal AM, Siwelele and Mother City bought another club's place.

Only 1 champion has no promotion and no major cup in this window: Manning Rangers, who won the first title in 1996-97.

## Files

| File | What it is |
|---|---|
| [data/psl_clubs.csv](data/psl_clubs.csv) | 51 clubs, 1 row each. Opens in Excel or Google Sheets |
| [chart.py](chart.py) | Draws the chart from the CSV |
| [output/psl_venn.svg](output/psl_venn.svg) | The chart. Opens in any browser |
| [SOURCES.md](SOURCES.md) | Every page we used, and the terms |

## Draw it yourself

You need Python 3.9 or newer and nothing else.

```bash
python3 chart.py
```

Change a `true` or `false` in the CSV and run it again. If a circle gets a different number of names, the script tells you to add or remove a position in `SPOTS`.

## Try it with Claude or ChatGPT

Upload `psl_clubs.csv`, then paste this:

```text
This file lists 51 clubs that have played in the South African Premiership since 1996.
The columns promotion, major_cup and league are true or false.

1. Count how many clubs won each one, and how many won none.
2. List the clubs that won none. Say which were founder members and which bought a place.
3. Find the club with the most seasons and no major cup.
4. Draw a bar chart of major cups per club, for clubs with at least 1.

Use only this file. Show me the rows behind each answer. If something is not in the file, say so.
```

You should get 35, 21, 7 and 8. The answer to number 3 is AmaZulu, with 25 seasons.

## The rules we used

- **Time.** Seasons 1996-97 to 2026-27. Trophies from 9 August 1996, when the league kicked off, to 24 December 2026.
- **Promotion.** The club earned a Premiership place on the pitch, as a First Division winner, a stream winner or through a play-off. It counts even if the club then sold the place.
- **Major cup.** The Nedbank Cup, the MTN8, the league cup and African (CAF) club competitions, under any sponsor's name. Charity and pre-season cups don't count.
- **League.** The Premiership title.
- **Same club or new club.** A club that changed its name or moved counts once. A club that bought another club's place counts as a new club.

## What the columns mean

| Column | Meaning |
|---|---|
| `club_id` | Short fixed code for the club |
| `club`, `other_name`, `short_name` | Main name, another name it played under or is known by, and the name on the chart |
| `promotion`, `major_cup`, `league` | `true` if the club won it in our window |
| `group` | The part of the chart the club sits in |
| `entry_type` | How it first got in: `founder`, `promoted` or `bought` |
| `seasons_count` | Premiership seasons, with 2026-27 counted |
| `first_season`, `last_season` | First and latest Premiership season. There can be gaps between them |
| `playing_2026_27` | `true` if the club is in the 2026-27 league |
| `promotion_years` | Years it earned promotion |
| `nedbank_cup_years` | Years it won the Nedbank Cup. Includes the Bob Save Super Bowl and ABSA Cup |
| `mtn8_years` | Years it won the MTN8. Includes the BP Top 8 and SAA Supa 8 |
| `league_cup_years` | Years it won the league cup. Includes the Coca-Cola, Rothmans, Telkom Knockout and Carling Knockout cups |
| `continental_titles` | African titles, with the year |
| `major_cup_count` | All the cups above added up |
| `league_title_seasons`, `league_title_count` | Seasons it won the league, and how many |
| `how_they_got_in`, `status` | Short notes in our own words |
| `source_url` | A page to start checking from |

Lists inside a cell are split with `;`. An empty cell means none. A Nedbank Cup from the 2008-09 season is listed as 2009.

## Known limits

- **As at 24 December 2026.** The 2026-27 season was still being played, so this will go out of date.
- Most facts come from Wikipedia, checked against RSSSF in a few places. Neither is the league's official record.
- "Won none" covers this window only. Hellenic were national champions in 1971 and Vaal Professionals won the Bob Save Super Bowl in 1994.
- Orlando Pirates' CAF Super Cup of 1996 is left out, because it came before the league kicked off.
- Mpumalanga Black Aces count as 1 club with Witbank Aces. The first club folded in 2002 and the name came back in 2007 on another club's licence.
- We fixed 2 season counts after the video. Free State Stars have 19 seasons and Ria Stars have 2. The league bought out both before 2002-03 began. The 35, 21, 7 and 8 did not change.
- No club crests are included. They belong to the clubs.

Found a mistake? Open an issue with the club and a link to the correct source.
