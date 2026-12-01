# [Project Title]: How U.S. Banks Pass Fed Rate Moves Through to Depositors

> **Status:** In progress. Target publish date: Dec 6, 2026

## The Question

When the Fed moves rates, how quickly do banks pass those moves on to depositors, does that speed differ between hikes and cuts, and what does it mean for bank margins?

## Why It Matters

<!-- 2–3 sentences in your own words: why deposit betas matter for bank funding costs, NIM, and balance sheet strategy, and why this is timely given the Fed's September 2026 hike after nearly two years of cuts. -->

## Hypotheses

Expected outcomes were written down **before** looking at the data.

| # | Hypothesis | Expected outcome | Result |
|---|-----------|------------------|--------|
| H1 | **Asymmetric pass-through:** Banks passed Fed rate cuts on to depositors more slowly than hikes. Average cumulative cut beta (2024–26) < average cumulative hike beta (2022–24). | TODO: hold / fail / unsure | TBD |
| H4 | **Funding mix drives beta:** Banks with a higher noninterest-bearing deposit share at the start of the hiking cycle had lower hike betas. | TODO | TBD |
| H8 | **Beta hit margins:** Banks with higher hike betas saw larger NIM compression over the hiking cycle. | TODO | TBD |
| H12 | **Lagged pass-through:** Early in a hiking cycle, banks hold deposit rates down and NIM expands; pass-through speeds up after later hikes and NIM gains fade. Tested on the 2022 cycle now, then on the 2026 hike when Q4 2026 / Q1 2027 data are released. | Expect to hold: NIM expansion early, pass-through catching up after later hikes | TBD |

## Data

| Source | What | Frequency |
|--------|------|-----------|
| [FFIEC Central Data Repository](https://cdr.ffiec.gov/public/) bulk Call Reports | Bank-level deposits, deposit interest expense, NIM components, balance sheet mix | Quarterly |
| [FRED](https://fred.stlouisfed.org/) | Effective federal funds rate | Daily / monthly |

**Universe:** <!-- e.g., U.S. commercial banks with total assets above $X as of [quarter]. Explain why. -->

**Period:** <!-- e.g., 2021 Q4 – 2026 Q3 -->

**Key fields:** <!-- list the Call Report fields/schedules you used (MDRM codes) -->

## Methodology

### Rate windows
| Window | Start | End | Notes |
|--------|-------|-----|-------|
| Hiking cycle | TODO | TODO | <!-- how you handled repricing lag --> |
| Cutting cycle | TODO | TODO | |
| 2026 hike (early read) | TODO | TODO | Preliminary; limited data |

### Definitions
- **Cost of deposits:** <!-- annualized deposit interest expense / average (or ending) deposits; state which and why -->
- **Cumulative deposit beta:** Δ cost of deposits ÷ Δ fed funds rate over a window
- **NIM:** <!-- how computed -->

### Tests
- **H1:** <!-- comparison of distributions + paired test of each bank's hike vs. cut beta -->
- **H4:** <!-- regression of hike beta on NIB share, controlling for size and loan-to-deposit ratio -->
- **H8:** <!-- regression of ΔNIM on hike beta, same controls -->
- **H12:** <!-- beta and NIM in the first 2–3 quarters after March 2022 vs. later quarters -->

### Data cleaning decisions
<!-- mergers, failed banks, de novos, missing quarters, outliers: what rule you applied and why -->

## Findings

<!-- Headline finding in one sentence, then the chart. -->

![Headline chart](outputs/headline_chart.png)

<!-- 2–3 supporting findings, each with a chart and a plain-English takeaway. -->

## What This Means for Bank Funding

<!-- Your Treasury perspective: 3–5 sentences on implications for deposit pricing, NIM, and positioning for further hikes. -->

## Limitations

- Call Reports are quarterly and lag by about a month, so the 2026 hike read is preliminary.
- Cost of deposits blends all deposit types; product-level rates aren't available in public data.
- <!-- add others: universe choice, survivorship, mergers, etc. -->

## Next Steps

- [ ] Add Q4 2026 Call Report data (released ~late Jan 2027) and revisit H12
- [ ] Add Q1 2027 data (~late Apr 2027)
- [ ] <!-- e.g., add uninsured deposit share for banks > $1B; move pipeline to dbt + warehouse -->

## Repo Structure

```
├── data/
│   ├── raw/          # downloaded Call Report files (gitignored)
│   └── processed/    # cleaned bank-quarter panel (gitignored)
├── notebooks/        # exploration and analysis
├── src/              # ingestion, metric, and modeling code
├── outputs/          # charts and tables
├── requirements.txt
└── README.md
```

## How to Run

```bash
git clone <repo-url>
cd <repo-name>
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
# TODO: add commands to download data and run the pipeline
```

## About

<!-- One or two lines about you. Keep employer details within your company's social media policy. -->

*All data is public. Views are my own.*