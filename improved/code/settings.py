"""Every choice of the chain, with its default and its place in the paper.

Stated values carry the place that states them. Open choices (not printed in the paper) are marked OPEN.
Change a value here, or pass --set name=value to run_all.py, never in chain.py.
"""

SETTINGS = {
    # person link (section 2.1, online appendix A.1)
    "window": (2, "stated: A.1, a job linking PIK and firm within +/- 2 years of the publication year"),
    "multi_pik": ("drop", "OPEN: A.1 does not say what happens to a paper-author record that keeps several PIKs after triangulation; options drop, keep_all, keep_lowest"),
    "author_conflict": ("drop", "OPEN: a MAG author whose kept records point to several PIKs (A.5 names an author-PIK crosswalk); options drop, keep_modal"),
    "person_papers": ("author_ids", "OPEN: a person's papers are all papers of the linked MAG author ids (A.5, section 2.1 'publication histories'); options author_ids, linked_records"),
    # AI researcher (section 2.1, footnote 29, Table B.1)
    "paper_field": ("top_score", "OPEN: section 2.1 says only 'MAG field classifications'; a paper's field is its field of highest score (ties: lower field id); options top_score, all"),
    "modal_tie": ("all_ai", "OPEN: tie for the modal field; AI only if every tied field is in Table B.1; options all_ai, any_ai"),
    "first_year": ("include", "OPEN in part: section 2.2, a researcher 'after they have written their first paper'; the year of the first paper is included; options include, exclude"),
    # annual earnings (section 2.2, footnote 6, A.2)
    "dominant_pool": ("boq", "stated in A.2 as read: dominant among beginning-of-quarter jobs, kept when it has full-quarter earnings; options boq, fullq"),
    "avg_quarters": ("dominant_fullq", "OPEN: A.2 average over the quarters where the job is the dominant BoQ job with full-quarter earnings; options dominant_fullq, all_fullq"),
    "job_tie": ("lowest_sein", "OPEN: equal yearly averages broken by the lower establishment id (not in the paper)"),
    "cpi_period": ("quarter_mean", "OPEN: notes of Figures 2 and 3 deflate quarterly earnings with the CPI; the quarter's CPI is the mean of its three months; options quarter_mean, annual_mean, mid_month"),
    "base_year": (2015, "stated: section 2.2 and figure notes, June 2015 dollars"),
    "base_month": (6, "stated: section 2.2 and figure notes, June 2015 dollars"),
    "topcode": (None, "OPEN: no top-coding is named; a number here caps real quarterly earnings"),
    "min_quarterly_earn": (0.0, "stated in part: footnote 30, strictly positive earnings; no other floor is named"),
    # sector (section 2.2, footnote 7)
    "academia_naics4": ("6113,6114", "stated: section 2.2 and footnote 7, academia = establishment NAICS 6113 or 6114"),
    "naics_missing": ("drop", "OPEN: an establishment with no NAICS cannot be placed; options drop, industry"),
    # statistic (Figure 3 notes, A.4)
    "pct": (99, "stated: Figure 3 notes and A.4, the pseudo-99th percentile"),
    "pseudo_width": (5, "stated: A.4, five observations above and five below the exact percentile"),
    "pctile_def": ("inverted_cdf", "OPEN: which exact percentile; the observation of rank ceil(0.99 n), so that A.4's 11 values are observations; options inverted_cdf, stata, r7"),
    "scale": ("log", "stated: Figure 3 notes, the pseudo-percentile of the natural log, exponentiated"),
    "annualize": (4, "stated: Figure 3 notes, multiplied by 4"),
    "smoothing": ("points", "OPEN: Figure 3 shows raw yearly points and a three-year moving average; the printed digits are read as the points; options points, ma3"),
    "first_data_year": (2001, "stated: A.5, LEHD 2001-2021; Figure 3 starts in 2001"),
    "last_data_year": (2021, "stated: A.5, LEHD 2001-2021; Figure 3 ends in 2021"),
}


def defaults():
    return {k: v[0] for k, v in SETTINGS.items()}


def parse_override(text, s):
    name, value = text.split("=", 1)
    if name not in SETTINGS:
        raise SystemExit(f"unknown setting: {name}")
    old = SETTINGS[name][0]
    if value == "None":
        s[name] = None
    elif old is None:
        s[name] = float(value)
    elif isinstance(old, int) and not isinstance(old, bool):
        s[name] = int(value)
    elif isinstance(old, float):
        s[name] = float(value)
    else:
        s[name] = value
    return s
