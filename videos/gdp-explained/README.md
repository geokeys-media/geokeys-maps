# What is GDP, and why did it get bigger overnight?

**Watch the video:** [TikTok](https://www.tiktok.com/@geokeys70/video/7705690554260032786)

## The question

In October 2026 South Africa's economy got about 5% bigger overnight. Nobody's wallet noticed. So what does GDP measure, and what does your share look like?

## The finding

- Stats SA recounted the economy. 2025 GDP went from R7.64 trillion to R8.04 trillion. That is R402 billion more, or 5.3%.
- It was better counting, not new money. The recount moved the base year from 2015 to 2022.
- Shared equally, R8.04 trillion is about R127 000 per person.
- In 2025 the economy grew 0.9% and the population grew 1.2%. The pot grew, but the slice per person shrank.
- With inflation taken out, the slice per person peaked in 2013. By 2025 it was 7.5% smaller.

![GDP before and after the October 2026 recount](output/gdp_before_and_after_rebasing.svg)

![GDP per person since 2002, with inflation taken out](output/real_gdp_per_person.svg)

![GDP per person by province, 2024, before the recount](output/gdp_per_person_by_province_2024_pre_rebase.svg)

## Read this first: old figures and new figures

Stats SA and the Reserve Bank published the recount, called rebasing, on 29 October 2026. It replaced the older numbers.

| What | Which count | Status |
|---|---|---|
| National GDP, 2018 to 2025 | Both, side by side | Use the rebased column |
| Real GDP per person, 2002 to 2025 | Rebased, 2022 rand | Current on 16 December 2026 |
| Provincial GDP, 2014 to 2024 | **Before the recount**, 2015 base | **Superseded.** Good for seeing the method, not for quoting as current |

News reports since the recount give newer provincial shares for 2025: Gauteng 32.5%, KwaZulu-Natal 15.5% and Western Cape 14.2%. We could not open the new Stats SA release (P0441.2), so we did not update the provincial file. **The order of the provinces per person may have changed.** Get the new release from [statssa.gov.za](https://www.statssa.gov.za) before you quote a rank.

The video says the economy grew 1.1% last year. That was the figure before the recount. The new one is 0.9%. The point stands: both are below 1.2% population growth.

## Files

| File | What is in it |
|---|---|
| [data/gdp_before_and_after_rebasing_2018-2025.csv](data/gdp_before_and_after_rebasing_2018-2025.csv) | GDP in money of the day, old count and new count |
| [data/real_gdp_per_person_2002-2025.csv](data/real_gdp_per_person_2002-2025.csv) | GDP, growth, population and GDP per person, in 2022 rand |
| [data/provincial_gdp_2014-2024_pre_rebase.csv](data/provincial_gdp_2014-2024_pre_rebase.csv) | GDP, share, growth, population and GDP per person for 9 provinces and the country |
| [chart.py](chart.py) | Draws the 3 charts. Run `python3 chart.py`. Nothing to install |
| [output/](output) | The 3 charts as SVG |
| [SOURCES.md](SOURCES.md) | Where every number comes from, and the terms |

## Try it with Claude or ChatGPT

Download the 3 CSV files, attach them to a new chat, and paste this:

```text
I attached 3 CSV files about South Africa's GDP.

1. Explain in plain language what changed between the old count and the rebased count in 2025.
2. Use real_gdp_per_person_2002-2025.csv. Tell me every year when GDP grew but GDP per person fell. Show the growth of both.
3. Use provincial_gdp_2014-2024_pre_rebase.csv. Rank the provinces by GDP per person in 2024. Compare that with their rank by total GDP. Which provinces move the most?
4. Draw 1 clear chart of the most interesting thing you found.

Rules: use only the numbers in the files. Show your working. The provincial file is from before the October 2026 rebasing, so say that next to any provincial number. Do not mix pre-rebase and rebased figures in the same sum. If something is not in the files, say so.
```

## Known limits

- GDP per person is not income. It is what a place produces, divided by the people who live there. Head offices, mines and commuters all blur it.
- GDP per person is our own sum, not a Stats SA figure. Stats SA's own provincial numbers for 2024, as reported in the news, differ from ours by up to 2%.
- Population comes from the 2025 mid-year estimates. We worked backwards from 63 100 945 people using the published growth rates. Provincial shares are rounded to 0.1 of a percentage point. That makes provincial results good to about 1%, or about 2% for the Northern Cape.
- The rebased money-of-the-day series starts in 2018. The World Bank file still carries old figures before that, so we left those years out.
- Real GDP before 2018 is the old growth path linked to the new level. It can still be revised.
- Stats SA's figures for recent years are preliminary.
- The video also gives a share for Johannesburg. That comes from licensed data, so it is not here.
