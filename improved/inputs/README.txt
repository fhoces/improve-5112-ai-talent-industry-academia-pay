Inputs of the chain of study 5112.

Public, supplied by the user: cpi/CPIAUCNS_vintage_2025-09-19.csv (monthly CPI-U, not seasonally adjusted, from ALFRED;
address and sha256 in SOURCES.tsv) and paper/1.txt (a plain-text copy of the paper with its online appendix, read only for
the field ids of Table B.1 on page A-6; the chain stops with a message when it is missing). The tests need neither the
paper nor the private files: test/make_fake.py writes made-up files and a made-up stand-in for Table B.1.

Private, not here: the six linked files, one folder passed with --data. Inside a Census research data center they are
extracts the user builds from the files named in appendix A.5 of the paper. Expected shape (CSV, header row):
  papers.csv          paper_id, year                      MAG papers, publication year
  paper_fields.csv    paper_id, field_id, score           MAG fields of each paper with their scores
  pvs_candidates.csv  paper_id, author_id, affiliation_id, pik
                      one row per MAG paper-author-affiliation record and PIK returned by PVS; pik blank when none
  aff_firmid.csv      affiliation_id, firmid              the one Business Register firm of each matched affiliation
  ehf.csv             pik, sein, year, quarter, earn      LEHD job-quarters, nominal earnings in dollars
  ecf.csv             sein, firmid, naics                 establishment, its firm, six-digit NAICS (blank when unknown)
