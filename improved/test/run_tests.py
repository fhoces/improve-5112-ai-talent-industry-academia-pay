"""Tests of the chain of study 5112 on made-up files.

    python3 test/run_tests.py <inputs folder> <made-up folder> [--code <folder>] [--report <file>]

<made-up folder> is the output of test/make_fake.py (data/ and truth/). --code points at a copy of code/ (used by
test/plant.py). Exit status 1 when any test fails. The truth comes from the generator's own spells and draws; the
top-percentile series of T4 is computed here with a separate, plain implementation.
"""
import argparse
import csv
import glob
import importlib
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def plain_pseudo99(vals):
    """Independent of chain.py: sort, rank of the 99th percentile = smallest r with r/n >= 0.99, mean of 11."""
    v = sorted(vals)
    n = len(v)
    r = 1
    while r * 100 < 99 * n:
        r += 1
    window = v[r - 6:r + 5]
    assert len(window) == 11
    return sum(window) / 11


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs")
    ap.add_argument("madeup")
    ap.add_argument("--code", default=os.path.join(HERE, "..", "code"))
    ap.add_argument("--report")
    a = ap.parse_args()
    sys.path.insert(0, os.path.abspath(a.code))
    chain = importlib.import_module("chain")
    settings = importlib.import_module("settings")
    s = settings.defaults()
    paper = os.path.join(a.madeup, "paper", "1.txt")   # the field list written by make_fake.py; the tests need no text of the paper
    cpi = sorted(glob.glob(os.path.join(a.inputs, "cpi", "CPIAUCNS_*.csv")))[-1]
    lines, ok_all = [], True

    def check(name, ok, detail):
        nonlocal ok_all
        ok_all &= bool(ok)
        lines.append(f"{'PASSED' if ok else 'FAILED'}\t{name}\t{detail}")

    # truth from the generator
    td = os.path.join(a.madeup, "truth")
    tp = {r["pik"]: (int(r["ai"]), int(r["first_year"])) for r in csv.DictReader(open(os.path.join(td, "truth_people.csv")))}
    ta = list(csv.DictReader(open(os.path.join(td, "truth_annual.csv"))))

    # T2c the person link, from the step functions alone (so that it is tested even when a later step stops)
    tl = {(int(r["author_id"]), r["pik"]) for r in csv.DictReader(open(os.path.join(td, "truth_links.csv")))}
    try:
        d = chain.read_data(os.path.join(a.madeup, "data"))
        kept, links = chain.person_link(d, s)
        ol = {(int(r.author_id), r.pik) for r in links.itertuples()}
        check("T2c author-PIK links equal the generator's", ol == tl, f"generator {len(tl)}, chain {len(ol)}, differ {len(ol ^ tl)}")
    except BaseException as e:
        check("T2c author-PIK links equal the generator's", False, repr(e))
    try:
        res = chain.run(os.path.join(a.madeup, "data"), paper, cpi, s)
    except BaseException as e:  # a crash is a failure of every test
        check("chain runs", False, repr(e))
        res = None
    if res is not None:
        # T2 person link and AI classification
        ours = {r.pik: (int(r.ai), int(r.first_year)) for r in res["people"].itertuples()}
        ai_t = {p for p, v in tp.items() if v[0]}
        ai_o = {p for p, v in ours.items() if v[0]}
        check("T2 AI persons equal the generator's", ai_t == ai_o,
              f"generator {len(ai_t)}, chain {len(ai_o)}, differ {len(ai_t ^ ai_o)}")
        fy_bad = sum(1 for p in ai_t & ai_o if tp[p][1] != ours[p][1])
        check("T2b first paper year equal", fy_bad == 0, f"{fy_bad} persons differ")

        # T1 annual observations of AI persons (sector known, 2001-2021)
        tr = {(r["pik"], int(r["year"])): (r["sein"], float(r["q_real"]), r["sector"]) for r in ta if r["sector"]}
        an = res["annual"]
        an = an[an.pik.isin(list(ai_t))]
        ch = {(r.pik, int(r.year)): (r.sein, float(r.q_real), r.sector) for r in an.itertuples()}
        keys_ok = set(tr) == set(ch)
        worst, sein_bad, sec_bad = 0.0, 0, 0
        for k in set(tr) & set(ch):
            worst = max(worst, abs(ch[k][1] / tr[k][1] - 1))
            sein_bad += ch[k][0] != tr[k][0]
            sec_bad += ch[k][2] != tr[k][2]
        check("T1 annual observations equal the generator's", keys_ok and worst < 5e-6 and sein_bad == 0 and sec_bad == 0,
              f"person-years generator {len(tr)}, chain {len(ch)}; largest relative gap {worst:.2e}; "
              f"other job {sein_bad}; other sector {sec_bad}")

        # T3 pseudo-percentile on hand-made lists (expected values worked out by hand)
        v1 = list(range(1, 1001))      # n=1000: rank 990, mean of 985..995 = 990
        v2 = list(range(1, 1235))      # n=1234: rank ceil(1221.66)=1222, mean of 1217..1227 = 1222
        got1 = chain.pseudo_percentile(v1, s["pct"], s["pseudo_width"], s["pctile_def"])
        got2 = chain.pseudo_percentile(v2[::-1], s["pct"], s["pseudo_width"], s["pctile_def"])
        check("T3 pseudo-99th percentile on hand-made lists", got1 == 990 and got2 == 1222, f"{got1} (990), {got2} (1222)")

        # T4 gap by year against a plain computation from the generator's truth
        cells = {}
        for r in ta:
            if not r["sector"]:
                continue
            ai, fy = tp[r["pik"]]
            y = int(r["year"])
            if ai and y >= fy and 2001 <= y <= 2021:
                cells.setdefault((y, r["sector"]), []).append(math.log(float(r["q_real"])))
        top = {k: math.exp(plain_pseudo99(v)) * 4 for k, v in cells.items()}
        g = res["gaps_top"]
        worst, n = 0.0, 0
        for row in g.itertuples():
            want = top[(row.year, "industry")] - top[(row.year, "academia")]
            worst = max(worst, abs(row.gap / want - 1))
            n += 1
        years_ok = n == len({y for y, _ in cells})
        check("T4 top-1-percent gap by year equals a plain computation from the truth", years_ok and worst < 5e-6,
              f"{n} years; largest relative gap {worst:.2e}")

        # T5 one row per person-year
        dup = int(res["sample"].duplicated(["pik", "year"]).sum())
        check("T5 one row per person-year in the sample", dup == 0, f"{dup} repeated rows")

        # T7 quarters with zero earnings are ignored (footnote 30 and A.2: positive earnings). Added by the second
        # check: the made-up files hold no zero rows, so a chain that kept them passed every other test.
        import shutil
        import tempfile
        import pandas as pd
        src = os.path.abspath(os.path.join(a.madeup, "data"))
        tmp = tempfile.mkdtemp(prefix="t7-5112-")
        try:
            for name in os.listdir(src):
                if name != "ehf.csv":
                    os.symlink(os.path.join(src, name), os.path.join(tmp, name))
            e = pd.read_csv(os.path.join(src, "ehf.csv"), dtype={"pik": "string", "sein": "string"})
            t = e.year * 4 + e.quarter - 1
            here = pd.MultiIndex.from_arrays([e.pik, e.sein, t])
            add = []
            for step in (-1, 1):
                edge = ~pd.MultiIndex.from_arrays([e.pik, e.sein, t + step]).isin(here)
                z = e.loc[edge, ["pik", "sein"]].copy()
                tt = t[edge] + step
                z["year"], z["quarter"], z["earn"] = tt // 4, tt % 4 + 1, 0
                add.append(z[(z.year >= 2001) & (z.year <= 2021)])
            z = pd.concat(add).drop_duplicates(["pik", "sein", "year", "quarter"])
            pd.concat([e, z]).to_csv(os.path.join(tmp, "ehf.csv"), index=False)
            res0 = chain.run(tmp, paper, cpi, s)
            k = ["pik", "year", "sein", "q_real"]
            a0 = res0["annual"][k].sort_values(k[:3]).reset_index(drop=True)
            a1 = res["annual"][k].sort_values(k[:3]).reset_index(drop=True)
            same = len(a0) == len(a1) and (a0[k[:3]] == a1[k[:3]]).all().all() and bool(((a0.q_real / a1.q_real - 1).abs() < 5e-6).all())
            gsame = bool(((res0["gaps_top"].gap / res["gaps_top"].gap - 1).abs() < 5e-6).all())
            check("T7 zero-earnings quarters are ignored", same and gsame,
                  f"{len(z)} zero rows added; person-years {len(a1)} and {len(a0)}; gaps equal {gsame}")
        except BaseException as ex:
            check("T7 zero-earnings quarters are ignored", False, repr(ex))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    # T6 the last step on the printed values (targets live in test/ only)
    t = {r["name"]: float(r["value"]) for r in csv.DictReader(open(os.path.join(HERE, "targets.tsv")), delimiter="\t")}
    for y in ("2001", "2021"):
        got = chain.gap(t[f"{y}_industry_top1"], t[f"{y}_academia_top1"])
        want = t[f"{y}_gap"]
        digits = 1e5 if y == "2021" else 1e3
        ok = abs(got / want - 1) <= 0.04 and round(got / digits) * digits == want
        check(f"T6 gap {y} from the printed levels", ok, f"{got:,.0f} against printed {want:,.0f}")

    out = "\n".join(lines) + f"\n{'ALL PASSED' if ok_all else 'SOME FAILED'}\n"
    print(out)
    if a.report:
        open(a.report, "w").write(out)
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
