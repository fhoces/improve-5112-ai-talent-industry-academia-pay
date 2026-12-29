# Improvement of "Attention (And Money) Is All You Need: Why Universities Are Struggling to Keep AI Talent" (Akcigit, Chikis, Dinlersoz and Goldschlag)

NBER Working Paper 34964, March 2026, with its online appendix.

**What was improved, and how it was checked: see the report, [IMPROVEMENT-REPORT.md](IMPROVEMENT-REPORT.md).**

This repository holds one improvement made by the census of quantitative analyses of AI and the US economy: Python code, written from the paper
by the census project, that goes from linked records of the shape the paper describes to its main number, the gap between the pseudo-99th
percentile of real yearly earnings of AI scientists in industry and in academia, year by year. The code was never run on the authors' data. It
was tested on made-up files only, so it gives no number of the study. Everything is in `improved/`. It holds none of the authors' materials, no
text of the paper and no input data.

## Where to get the original materials

- **The paper**: https://doi.org/10.3386/w34964. The chain reads the AI field ids of Table B.1 (page A-6 of the online appendix) at run time from
  a plain-text copy of the paper that the user supplies in `<inputs folder>/paper/1.txt`. No public code or data of the authors was found;
  section 2 of the report lists the places searched.
- **Consumer price index** (public): FRED series CPIAUCNS, ALFRED vintage of 19 September 2025,
  https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=CPIAUCNS&vintage_date=2025-09-19, saved as
  `<inputs folder>/cpi/CPIAUCNS_vintage_2025-09-19.csv` (sha256 in `improved/inputs/SOURCES.tsv`).
- **Linked publication and earnings records** (confidential): LEHD, the Business Register and the crosswalk of Microsoft Academic Graph authors
  to persons, inside a Federal Statistical Research Data Center, on an approved proposal
  (https://www.census.gov/about/adrm/ced/apply-for-access.html). The shape of the six files the chain reads is in `improved/inputs/README.txt`.

## Running

Python 3 with pandas and numpy. From `improved/`:

    python3 test/make_fake.py <inputs folder> <made-up folder>        # made-up files, about 15 seconds
    python3 test/run_tests.py <inputs folder> <made-up folder>        # tests, under a minute
    python3 test/plant.py <inputs folder> <made-up folder>            # planted errors, about three minutes
    python3 code/run_all.py <inputs folder> --data <folder of the six files>   # the chain; needs the paper's text

The tests need only the CPI file in `<inputs folder>/cpi/`, not the paper's text or the confidential records.
