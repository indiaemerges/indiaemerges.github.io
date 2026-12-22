# TradeStat HS2 database

Source: Department of Commerce, TradeStat EIDB (annual), commodity-wise, 2-digit HS, all commodities.
Each query returns the selected year and the year before, so years 2018, 2020, 2022, 2024 and 2025
cover 2017-18 to 2025-26. Values in US$ million and ₹ crore.

Run from a scratch directory:

    for f in export import; do for y in 2018 2020 2022 2024 2025; do for r in 2 1; do
      python fetch.py $f $y $r; sleep 1; done; done; done
    python parse.py   # -> long_raw.csv
    python build.py   # -> out/tradestat_hs2.csv, out/tradestat_totals.csv

Checks done on the 9 Dec 2026 pull: chapters sum to India's total in every year, flow and unit (within 0.06);
the 2024-25 overlap between two queries is identical; ₹/US$ ratios are plausible (64.5 to 88.4);
FY2018-19 to 2020-21 exports match the TradeStat Excel files exactly. Chapter 77 is reserved in HS and absent.

## Since 1988

`since_1988.py` adds UN Comtrade (1988 to 2016) before TradeStat and writes `data/trade/hs2_since_1988.csv` and `trade/data/hs2_since_1988.json`.
Run it again after TradeStat adds a year. `since_1988.py fetch` downloads the Comtrade years again.
