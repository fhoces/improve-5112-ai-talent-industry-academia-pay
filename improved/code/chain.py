"""Chain of study 5112, written from the paper (section 2, Figure 3 and its notes, online appendix A.1, A.2, A.4).

From linked records (MAG papers, the PVS output, the affiliation-firm match, LEHD jobs) to the gap between the
pseudo-99th percentile of annualized real earnings of AI scientists in industry and in academia, by year.
Our code, never run on the authors' data. Every choice comes from settings.py.
"""
import math
import re

import numpy as np
import pandas as pd

DATA_FILES = {
    "papers": ("papers.csv", {"paper_id": "int64", "year": "int64"}),
    "paper_fields": ("paper_fields.csv", {"paper_id": "int64", "field_id": "int64", "score": "float64"}),
    "pvs": ("pvs_candidates.csv", {"paper_id": "int64", "author_id": "int64", "affiliation_id": "int64", "pik": "string"}),
    "aff_firmid": ("aff_firmid.csv", {"affiliation_id": "int64", "firmid": "string"}),
    "ehf": ("ehf.csv", {"pik": "string", "sein": "string", "year": "int64", "quarter": "int64", "earn": "float64"}),
    "ecf": ("ecf.csv", {"sein": "string", "firmid": "string", "naics": "string"}),
}


# ---------------------------------------------------------------- inputs
def read_data(folder):
    import os
    out = {}
    for key, (name, dtypes) in DATA_FILES.items():
        path = os.path.join(folder, name)
        if not os.path.exists(path):
            raise SystemExit(f"missing input: {name} in the data folder (see inputs/README.txt for its shape)")
        df = pd.read_csv(path, dtype=dtypes, keep_default_na=True)
        missing = set(dtypes) - set(df.columns)
        if missing:
            raise SystemExit(f"{name}: missing columns {sorted(missing)}")
        out[key] = df
    return out


def read_ai_fields(paper_txt):
    """Table B.1 of the online appendix, read from the paper's text at run time (never typed here)."""
    text = open(paper_txt, encoding="utf-8").read()
    start = text.index("MAG fieldid")
    end = text.index("Table B.1:", start)
    block = text[start:end]
    ids = [int(x) for x in re.findall(r"^\s*(\d{6,})(?:\s|$)", block, flags=re.M)]
    if not ids:
        raise SystemExit("could not read Table B.1 from the paper's text: put a plain-text copy of the paper with its "
                         "online appendix in <inputs folder>/paper/1.txt (Table B.1, page A-6: a line 'MAG fieldid', then "
                         "one field id at the start of each line, up to the caption 'Table B.1:')")
    return set(ids)


def cpi_factors(cpi_csv, s):
    """Factor that turns nominal dollars of a quarter into dollars of the base month (CPI base / CPI quarter)."""
    c = pd.read_csv(cpi_csv)
    c.columns = ["date", "cpi"]
    d = pd.to_datetime(c["date"])
    c["year"], c["month"] = d.dt.year, d.dt.month
    base = c.loc[(c.year == s["base_year"]) & (c.month == s["base_month"]), "cpi"]
    if len(base) != 1:
        raise SystemExit("base month not in the CPI file")
    base = float(base.iloc[0])
    c["quarter"] = (c.month - 1) // 3 + 1
    if s["cpi_period"] == "quarter_mean":
        q = c.groupby(["year", "quarter"], as_index=False).cpi.mean()
    elif s["cpi_period"] == "mid_month":
        q = c[c.month.isin([2, 5, 8, 11])][["year", "quarter", "cpi"]]
    elif s["cpi_period"] == "annual_mean":
        a = c.groupby("year", as_index=False).cpi.mean()
        q = a.merge(pd.DataFrame({"quarter": [1, 2, 3, 4]}), how="cross")
    else:
        raise SystemExit("cpi_period: unknown option")
    q["factor"] = base / q.cpi
    return q[["year", "quarter", "factor"]]


# ---------------------------------------------------------------- step 1: person link (A.1)
def person_link(d, s):
    pvs, aff, papers, ehf, ecf = d["pvs"], d["aff_firmid"], d["papers"], d["ehf"], d["ecf"]
    cand = (pvs.dropna(subset=["pik"])
            .merge(aff, on="affiliation_id", how="inner")
            .merge(papers, on="paper_id", how="inner"))
    jobs = (ehf.loc[ehf.earn > 0, ["pik", "sein", "year"]]
            .merge(ecf[["sein", "firmid"]], on="sein", how="inner")[["pik", "firmid", "year"]]
            .drop_duplicates().rename(columns={"year": "job_year"}))
    m = cand.merge(jobs, on=["pik", "firmid"], how="inner")
    m = m[(m.job_year - m.year).abs() <= s["window"]]
    kept = m[["paper_id", "author_id", "pik"]].drop_duplicates()
    n = kept.groupby(["paper_id", "author_id"]).pik.transform("nunique")
    if s["multi_pik"] == "drop":
        kept = kept[n == 1]
    elif s["multi_pik"] == "keep_lowest":
        kept = kept.sort_values(["paper_id", "author_id", "pik"]).drop_duplicates(["paper_id", "author_id"])
    elif s["multi_pik"] != "keep_all":
        raise SystemExit("multi_pik: unknown option")
    ap = kept.groupby(["author_id", "pik"], as_index=False).size()
    k = ap.groupby("author_id").pik.transform("nunique")
    if s["author_conflict"] == "drop":
        ap = ap[k == 1]
    elif s["author_conflict"] == "keep_modal":
        ap = ap.sort_values(["author_id", "size", "pik"], ascending=[True, False, True]).drop_duplicates("author_id")
    else:
        raise SystemExit("author_conflict: unknown option")
    return kept, ap[["author_id", "pik"]]


def person_papers(d, kept, ap, s):
    if s["person_papers"] == "author_ids":
        pp = d["pvs"][["paper_id", "author_id"]].drop_duplicates().merge(ap, on="author_id", how="inner")
    elif s["person_papers"] == "linked_records":
        pp = kept.merge(ap, on=["author_id", "pik"], how="inner")
    else:
        raise SystemExit("person_papers: unknown option")
    return pp[["pik", "paper_id"]].drop_duplicates()


# ---------------------------------------------------------------- step 2: AI researcher (2.1, Table B.1)
def classify_people(d, pp, ai_ids, s):
    f = d["paper_fields"]
    if s["paper_field"] == "top_score":
        f = f.sort_values(["paper_id", "score", "field_id"], ascending=[True, False, True]).drop_duplicates("paper_id")
    elif s["paper_field"] != "all":
        raise SystemExit("paper_field: unknown option")
    x = pp.merge(f[["paper_id", "field_id"]], on="paper_id", how="inner")
    cnt = x.groupby(["pik", "field_id"], as_index=False).size()
    top = cnt[cnt["size"] == cnt.groupby("pik")["size"].transform("max")].copy()
    top["is_ai"] = top.field_id.isin(ai_ids)
    how = {"all_ai": "all", "any_ai": "any"}[s["modal_tie"]]
    ai = top.groupby("pik").is_ai.agg(how).rename("ai")
    first = pp.merge(d["papers"], on="paper_id", how="inner").groupby("pik").year.min().rename("first_year")
    people = pd.concat([ai, first], axis=1).reset_index()
    people["ai"] = people["ai"].fillna(False).astype(bool)
    return people


# ---------------------------------------------------------------- step 3: annual earnings (2.2, A.2)
def annual_earnings(d, cpi, s):
    e = d["ehf"]
    e = e[e.earn > s["min_quarterly_earn"]].copy()
    e["t"] = e.year * 4 + e.quarter - 1
    here = pd.MultiIndex.from_arrays([e.pik, e.sein, e.t])
    prev = pd.MultiIndex.from_arrays([e.pik, e.sein, e.t - 1]).isin(here)
    nxt = pd.MultiIndex.from_arrays([e.pik, e.sein, e.t + 1]).isin(here)
    e["boq"], e["fullq"] = prev, prev & nxt
    e = e.merge(cpi, on=["year", "quarter"], how="left")
    if e.factor.isna().any():
        raise SystemExit("CPI missing for some quarters")
    e["real"] = e.earn * e.factor
    if s["topcode"] is not None:
        e["real"] = e.real.clip(upper=float(s["topcode"]))
    pool = e[e.boq] if s["dominant_pool"] == "boq" else e[e.fullq]
    dom = pool.sort_values(["pik", "t", "earn", "sein"], ascending=[True, True, False, True]).drop_duplicates(["pik", "t"])
    dom = dom[dom.fullq]
    if s["avg_quarters"] == "dominant_fullq":
        base = dom
    elif s["avg_quarters"] == "all_fullq":
        jobs = dom[["pik", "year", "sein"]].drop_duplicates()
        base = e[e.fullq].merge(jobs, on=["pik", "year", "sein"], how="inner")
    else:
        raise SystemExit("avg_quarters: unknown option")
    avg = base.groupby(["pik", "year", "sein"], as_index=False).real.mean()
    ann = avg.sort_values(["pik", "year", "real", "sein"], ascending=[True, True, False, True]).drop_duplicates(["pik", "year"])
    ann = ann.rename(columns={"real": "q_real"}).merge(d["ecf"][["sein", "naics"]], on="sein", how="left")
    return ann


# ---------------------------------------------------------------- step 4: sector (2.2, footnote 7)
def add_sector(ann, s):
    aca = set(s["academia_naics4"].split(","))
    n4 = ann.naics.astype("string").str.slice(0, 4)
    ann = ann.copy()
    ann["sector"] = np.where(n4.isin(aca).fillna(False), "academia", "industry")
    blank = ann.naics.isna()
    if s["naics_missing"] == "drop":
        ann = ann[~blank]
    elif s["naics_missing"] != "industry":
        raise SystemExit("naics_missing: unknown option")
    return ann


def analysis_sample(ann, people, s):
    ai = people.loc[people.ai, ["pik", "first_year"]]
    if ai.pik.duplicated().any():
        raise SystemExit("a person appears twice in the person table")
    a = ann.merge(ai, on="pik", how="inner")
    if s["first_year"] == "include":
        a = a[a.year >= a.first_year]
    else:
        a = a[a.year > a.first_year]
    a = a[(a.year >= s["first_data_year"]) & (a.year <= s["last_data_year"])]
    return a


# ---------------------------------------------------------------- step 5: statistic (Figure 3 notes, A.4)
def pseudo_percentile(values, pct=99, width=5, how="inverted_cdf"):
    """Mean of the exact percentile and the `width` observations immediately below and above it (A.4)."""
    x = np.sort(np.asarray(values, dtype=float))
    n = len(x)
    if how == "inverted_cdf":
        k = (pct * n + 99) // 100          # rank ceil(pct n / 100), 1-based
        lo, hi = k - 1 - width, k + width
        if lo < 0 or hi > n:
            raise ValueError(f"too few observations ({n}) around the percentile")
        return float(x[lo:hi].mean())
    if how == "stata":
        P = pct * n / 100
        q = (x[int(P) - 1] + x[int(P)]) / 2 if float(P).is_integer() else x[math.ceil(P) - 1]
    elif how == "r7":
        q = float(np.quantile(x, pct / 100, method="linear"))
    else:
        raise ValueError("pctile_def: unknown option")
    j = int(np.searchsorted(x, q, side="right"))
    if j >= 1 and x[j - 1] == q:
        parts = np.concatenate([x[j - 1 - width:j - 1], [q], x[j:j + width]])
    else:
        parts = np.concatenate([x[j - width:j], [q], x[j:j + width]])
    if len(parts) != 2 * width + 1:
        raise ValueError(f"too few observations ({n}) around the percentile")
    return float(parts.mean())


def series(sample, s):
    rows = []
    for (year, sector), g in sample.groupby(["year", "sector"]):
        v = np.log(g.q_real.to_numpy()) if s["scale"] == "log" else g.q_real.to_numpy()
        top = pseudo_percentile(v, s["pct"], s["pseudo_width"], s["pctile_def"])
        mean = float(v.mean())
        back = np.exp if s["scale"] == "log" else (lambda z: z)
        rows.append({"year": year, "sector": sector, "n": len(g),
                     "top": float(back(top)) * s["annualize"], "mean": float(back(mean)) * s["annualize"]})
    out = pd.DataFrame(rows).sort_values(["sector", "year"])
    if s["smoothing"] == "ma3":
        for col in ("top", "mean"):
            out[col] = out.groupby("sector")[col].transform(lambda z: z.rolling(3, center=True).mean())
    elif s["smoothing"] != "points":
        raise SystemExit("smoothing: unknown option")
    return out


# ---------------------------------------------------------------- step 6: gap
def gap(industry, academia):
    return industry - academia


def gaps(ser, stat="top"):
    w = ser.pivot(index="year", columns="sector", values=stat)
    g = pd.DataFrame({"year": w.index, "industry": w["industry"].values, "academia": w["academia"].values})
    g["gap"] = gap(g.industry, g.academia)
    return g


def run(data_dir, paper_txt, cpi_csv, s):
    d = read_data(data_dir)
    ai_ids = read_ai_fields(paper_txt)
    cpi = cpi_factors(cpi_csv, s)
    kept, ap = person_link(d, s)
    pp = person_papers(d, kept, ap, s)
    people = classify_people(d, pp, ai_ids, s)
    ann = add_sector(annual_earnings(d, cpi, s), s)
    sample = analysis_sample(ann, people, s)
    ser = series(sample, s)
    return {"links": ap, "people": people, "annual": ann, "sample": sample, "series": ser,
            "gaps_top": gaps(ser, "top"), "gaps_mean": gaps(ser, "mean")}
