# What did South Africa name its babies in 2025?

**Watch the video:** [Instagram](https://www.instagram.com/reel/DhPrs7cgfmU/)

## The question

814 636 births were registered in South Africa's 2025 figures. Which names came out on top, and does the answer change from province to province?

## The finding

- Onalerona was the number 1 name for girls, with 2 196. Zanokuhle had 2 195. The gap was 1 baby.
- Lethabo was number 1 for boys, with 2 544. It was also number 7 for girls, with 1 735. Together that is 4 279.
- 3 names made both lists: Lethabo, Nkanyezi and Omphile.
- The number 1 names change across the country. Onalerona leads for girls in Gauteng, the Free State and the Northern Cape. Elijah leads for boys in the Western Cape.
- Even the top names are rare. The 20 entries in the 2 top 10 lists add up to 36 724, less than 5% of registered births.

![The top 10 names for girls and boys](output/top_names_2025.svg)

![The number 1 names in every province](output/top_names_by_province_2025.svg)

## Files

| File | What is in it |
|---|---|
| [data/top_names_2025.csv](data/top_names_2025.csv) | The top 10 names for girls and boys, with counts |
| [data/top_names_by_province_2025.csv](data/top_names_by_province_2025.csv) | The top 3 names for girls and boys in each province. Ranks only |
| [data/births_registered_by_province_2025.csv](data/births_registered_by_province_2025.csv) | Births registered in each province |
| [chart.py](chart.py) | Draws the 2 charts. Run `python3 chart.py`. Nothing to install |
| [output/](output) | The 2 charts as SVG |
| [SOURCES.md](SOURCES.md) | Where every number comes from, and the terms |

## Try it with Claude or ChatGPT

Download the 3 CSV files, attach them to a new chat, and paste this:

```text
I attached 3 CSV files about baby names in South Africa in 2025.

1. Which names are in the top 10 for both girls and boys? Add up their counts.
2. Which names are in the top 3 in the most provinces? Make a table with 1 row for each name.
3. Which provinces share the most names with each other, and which province is the most different?
4. Tell me the likely language and meaning of the 5 names with the highest total counts in the top 10 file. Say how sure you are, and tell me what to check with a speaker of that language.
5. Draw 1 clear chart of the most interesting thing you found.

Rules: use only the numbers in the files. The province file has ranks and no counts, so do not guess counts. If something is not in the files, say so.
```

## Known limits

- These are registered births, not every birth. The total has 747 665 babies born in 2025 and 66 971 people born in earlier years who were registered late.
- The province figures count all registrations, late ones too. Stats SA's own summary gives Gauteng 22.8% of births. Our file works out to 24.7%. We think the 22.8% leaves out late registrations, but we could not confirm it.
- Stats SA gives ranks for each province but no counts. So you cannot say how far ahead a province's number 1 name was.
- We typed the counts in from the Stats SA release, and the names for each province from a Stats SA graphic. We could not open the PDF again to check them on 24 December 2026. News reports confirm all 20 name counts, the total and the number 1 names in every province. The number 2 and 3 names, and the births for each province, have not been checked a second time. The 9 provinces do add up to the total.
- A name is counted as it was spelled. Different spellings count as different names.
- Stats SA publishes only the top of the list. If your name is not here, it does not mean nobody used it.
