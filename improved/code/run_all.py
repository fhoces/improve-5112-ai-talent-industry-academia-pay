"""One command for the whole chain of study 5112.

    python3 code/run_all.py <inputs folder> [--data <folder>] [--out <folder>] [--set name=value ...]

<inputs folder> holds paper/1.txt (the paper's text, for Table B.1) and cpi/CPIAUCNS_*.csv (monthly CPI-U).
--data is the folder of the six linked files (default <inputs folder>/data). Inside a Census research data
center it is the folder of the authors' extracts; here only made-up files exist (test/make_fake.py).
"""
import argparse
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import chain  # noqa: E402
import settings  # noqa: E402


def write_choices(path, s):
    with open(path, "w") as f:
        f.write("choice\tvalue\tplace_in_paper_and_status\n")
        for k, (default, note) in settings.SETTINGS.items():
            f.write(f"{k}\t{s[k]}\t{note}\n")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs")
    ap.add_argument("--data")
    ap.add_argument("--out", default=os.path.join(HERE, "..", "out"))
    ap.add_argument("--set", action="append", default=[])
    a = ap.parse_args(argv)
    s = settings.defaults()
    for o in a.set:
        settings.parse_override(o, s)
    paper = os.path.join(a.inputs, "paper", "1.txt")
    cpis = sorted(glob.glob(os.path.join(a.inputs, "cpi", "CPIAUCNS_*.csv")))
    data = a.data or os.path.join(a.inputs, "data")
    if not os.path.exists(paper):
        raise SystemExit("missing input: paper/1.txt in the inputs folder, a plain-text copy of the paper with its online "
                         "appendix (NBER Working Paper 34964); only Table B.1 (page A-6) is read")
    if not cpis:
        raise SystemExit("missing input: cpi/CPIAUCNS_*.csv")
    res = chain.run(data, paper, cpis[-1], s)
    os.makedirs(a.out, exist_ok=True)
    made_up = os.path.exists(os.path.join(data, "MADE-UP.txt"))
    banner = ("MADE-UP DATA: these numbers mean nothing about the study; they only show that the chain runs.\n"
              if made_up else "Run on the data folder given.\n")
    res["series"].to_csv(os.path.join(a.out, "series.tsv"), sep="\t", index=False)
    g = res["gaps_top"]
    with open(os.path.join(a.out, "main.txt"), "w") as f:
        f.write(banner)
        f.write("Gap of the pseudo-99th percentile, industry minus academia, annualized, June 2015 dollars\n")
        f.write(g.to_string(index=False, float_format=lambda z: f"{z:,.0f}") + "\n")
        y0, y1 = s["first_data_year"], s["last_data_year"]
        if {y0, y1} <= set(g.year):
            g0 = float(g.loc[g.year == y0, "gap"].iloc[0])
            g1 = float(g.loc[g.year == y1, "gap"].iloc[0])
            f.write(f"gap {y0}: {g0:,.0f}\ngap {y1}: {g1:,.0f}\nratio: {g1 / g0:.3f}\n")
        f.write(f"AI persons linked: {int(res['people'].ai.sum())}; person-years in the sample: {len(res['sample'])}\n")
    write_choices(os.path.join(a.out, "choices.tsv"), s)
    print(open(os.path.join(a.out, "main.txt")).read())
    return res


if __name__ == "__main__":
    main()
