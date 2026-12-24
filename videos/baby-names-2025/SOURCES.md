# Sources

Checked on 24 December 2026.

## 1. Names and births

- **Publisher:** Statistics South Africa (Stats SA)
- **Title:** Recorded live births, 2025. Statistical release P0305
- **Date:** 14 December 2026
- **URL:** https://www.statssa.gov.za/publications/P0305/P03052025.pdf (this follows Stats SA's usual pattern. The site blocked our automated check, so we could not open it)
- **Used for:** Table 12 (top 10 names and counts) and Figure 4 (births registered in each province)
- **What we changed:** typed the figures into CSV files. We added up names that are on both lists

## 2. Top 3 names in each province

- **Publisher:** Stats SA, in a graphic shared by the @governmentza account
- **Date:** December 2026
- **URL:** we do not have a direct link to the post
- **Used for:** the ranks in `top_names_by_province_2025.csv`
- **What we changed:** typed the names into a CSV file and added the column `confirmed_in_news_reports`. We did not copy the graphic

## 3. Cross-checks

We compared our figures with these reports. No text was copied.

- SA People: [girls](https://www.sapeople.com/news/top-10-baby-girl-names-in-south-africa-for-2025-revealed/) and [boys](https://www.sapeople.com/news/top-10-baby-boy-names-in-south-africa-for-2025-lethabo-leads/), for all 20 names and counts
- [East Coast Radio](https://www.ecr.co.za/news/news/lethabo-onalerona-top-south-africas-baby-names/) and [Daily News](https://dailynews.co.za/news/2026-12-19-lisakhanya-and-owenkosi-top-kwazulu-natals-favourite-baby-names-for-2025/), for number 1 names by province and the total
- [TimesLIVE](https://www.timeslive.co.za/news/south-africa/2026-12-16-onalerona-and-lethabo-top-south-africas-most-popular-baby-names-in-2025/), for the province shares

## Stats SA's terms

Stats SA holds the copyright in its releases. We could not open P0305 to read the notice inside it. The standard notice in 2 other Stats SA releases that we did read (P0441.2 and P0302) lets users apply the information as they wish. In return you must:

1. name Stats SA as the source of the basic data wherever you process, use, publish or share it, and
2. say that your analysis is the result of your own processing of the data.

Its [2025/26 annual report](https://www.statssa.gov.za/wp-content/uploads/2026/10/Stats-SA-202526-Annual-Report.pdf) carries a stricter notice. It adds that neither the basic data nor any reprocessed version or application of it may be sold, or offered for sale, without Stats SA's permission first. To be safe, follow the stricter one.

## What this means for you

- **The files and charts here are GeoKeys' own independent processing of Stats SA data.** Stats SA did not make or check them.
- **Our CC BY 4.0 licence does not cover the Stats SA figures.** It covers only what we added, such as our notes and layout. Stats SA's terms apply to the names and counts.
- Do not sell these data files or a reworked version of them unless Stats SA says yes.
- The code in `chart.py` is under the MIT licence.
- Credit line: "Source: Stats SA, Recorded live births 2025 (P0305). Processed by GeoKeys."

## Left out

- The video's map and dots. The dots were placed at random inside each province, so they are not data. The province borders are left out because we have not settled their licence.
