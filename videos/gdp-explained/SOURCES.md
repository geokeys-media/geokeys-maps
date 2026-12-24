# Sources

Checked on 24 December 2026.

## 1. Provincial GDP, before the recount

- **Publisher:** Statistics South Africa (Stats SA)
- **Title:** Provincial gross domestic product, 2024. Statistical release P0441.2
- **Date:** 18 September 2025. **Superseded** by the rebased accounts of 29 October 2026
- **URL:** https://www.statssa.gov.za/publications/P04412/P044122024.pdf
- **Used for:** Tables 1 and 2: GDP by province, share and real growth. Also the old national GDP for 2018 to 2024
- **What we changed:** put the tables in 1 long file, added population and divided to get GDP per person

## 2. Population

- **Publisher:** Stats SA
- **Title:** Mid-year population estimates, 2025. Statistical release P0302
- **Date:** July 2025
- **URL:** https://www.statssa.gov.za/publications/P0302/P03022025.pdf
- **Used for:** the 2025 total, provincial shares (Table 9) and yearly growth rates (Appendix 4)
- **What we changed:** worked backwards from the 2025 total to get each earlier year, then applied the provincial shares

## 3. Rebased national GDP

- **Publisher:** World Bank, World Development Indicators. The figures come from national statistics
- **Series:** GDP in current rand (`NY.GDP.MKTP.CN`) and in constant rand (`NY.GDP.MKTP.KN`)
- **Date:** database updated 16 December 2026
- **URL:** https://api.worldbank.org/v2/country/ZAF/indicator/NY.GDP.MKTP.CN?format=json and https://api.worldbank.org/v2/country/ZAF/indicator/NY.GDP.MKTP.KN?format=json
- **Terms:** Creative Commons Attribution 4.0 (CC BY 4.0), as shown on the [dataset page](https://datacatalog.worldbank.org/search/dataset/0037712). [About the licence](https://datacatalog.worldbank.org/public-licenses)
- **What we changed:** turned rand into billions of rand, worked out growth, and divided by the Stats SA population

## 4. The old 2025 figure, and a cross-check

- **Publisher:** South African Reserve Bank
- **Title:** Note on the 2022 rebasing and benchmark revision of South Africa's national accounts statistics, by C Monyela and R Willemse
- **Date:** Quarterly Bulletin, December 2026
- **URL:** https://www.resbank.co.za/en/home/publications/publication-detail-pages/quarterly-bulletins/articles-and-notes/2026/note-on-the-2022-rebasing-and-benchmark-revision-of-south-africas-national-accounts-statistics
- **Used for:** 1 number, the old 2025 GDP of R7 642 billion. We also used Table 1 to check the other years
- **Terms:** we found no reuse licence in the note. We did not copy its table, text or charts

## Stats SA's terms

Stats SA holds the copyright in its releases. The notice in P0441.2 and P0302 lets users apply the information as they wish. In return you must:

1. name Stats SA as the source of the basic data wherever you process, use, publish or share it, and
2. say that your analysis is the result of your own processing of the data.

Its [2025/26 annual report](https://www.statssa.gov.za/wp-content/uploads/2026/10/Stats-SA-202526-Annual-Report.pdf) carries a stricter notice. It adds that neither the basic data nor any reprocessed version or application of it may be sold, or offered for sale, without Stats SA's permission first. The 2 releases above do not have that line. To be safe, follow the stricter one.

## What this means for you

- **The GDP and population tables, and the per-person results, are GeoKeys' own independent processing of Stats SA data.** Stats SA did not make or check them.
- **Our CC BY 4.0 licence does not cover the Stats SA figures.** It covers only what we added, such as our notes and layout. Stats SA's terms apply to the figures, including the ones we reprocessed.
- Do not sell these data files or a reworked version of them unless Stats SA says yes.
- The code in `chart.py` is under the MIT licence.
- Credit line: "Source: Stats SA and World Bank. Processed by GeoKeys."

## Left out

- A ladder from Stellenbosch up to the whole country, and Johannesburg's share of GDP. Both rest on licensed data from Quantec and S&P Global.
- The rebased provincial GDP for 2018 to 2025. We could not open the Stats SA release, and we do not publish second-hand tables.
