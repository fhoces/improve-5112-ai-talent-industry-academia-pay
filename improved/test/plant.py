"""Plant errors in a copy of code/ and check that the tests fail for each.

    python3 test/plant.py <inputs folder> <made-up folder> [--report <file>]

Each error is a text replacement in a fresh copy of code/ (the original is never changed). An error that leaves
every test passing is reported as NOT CAUGHT and the exit status is 1.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.join(HERE, "..", "code")

PLANTS = [
    ("P1 wrong percentile (95th)", "settings.py",
     [('"pct": (99,', '"pct": (95,')]),
    ("P2 gap at the mean in place of the top percentile", "chain.py",
     [('"gaps_top": gaps(ser, "top")', '"gaps_top": gaps(ser, "mean")')]),
    ("P3 nominal in place of real dollars", "chain.py",
     [('e["real"] = e.earn * e.factor', 'e["real"] = e.earn * 1.0')]),
    ("P4 deflated to the 2015 annual mean in place of June 2015", "chain.py",
     [('base = float(base.iloc[0])', 'base = float(c.loc[c.year == s["base_year"], "cpi"].mean())')]),
    ("P5 records with several PIKs kept", "settings.py",
     [('"multi_pik": ("drop",', '"multi_pik": ("keep_all",')]),
    ("P5b records with several PIKs kept, conflicts resolved to one PIK", "settings.py",
     [('"multi_pik": ("drop",', '"multi_pik": ("keep_all",'),
      ('"author_conflict": ("drop",', '"author_conflict": ("keep_modal",')]),
    ("P6 persons repeated once per paper in the merge with earnings", "chain.py",
     [('sample = analysis_sample(ann, people, s)',
       'sample = analysis_sample(ann, people.merge(pp, on="pik").drop(columns="paper_id"), s)'),
      ('if ai.pik.duplicated().any():', 'if False:')]),
    ("P7 wrong employer type (NAICS 611, three digits)", "chain.py",
     [('aca = set(s["academia_naics4"].split(","))', 'aca = {"611"}'),
      ('n4 = ann.naics.astype("string").str.slice(0, 4)', 'n4 = ann.naics.astype("string").str.slice(0, 3)')]),
    ("P8 average of levels in place of logs in the pseudo-percentile", "chain.py",
     [('top = pseudo_percentile(v, s["pct"], s["pseudo_width"], s["pctile_def"])',
       'top = float(np.log(pseudo_percentile(np.exp(v), s["pct"], s["pseudo_width"], s["pctile_def"])))')]),
    ("P9 triangulation window of 1 year in place of 2", "settings.py",
     [('"window": (2,', '"window": (1,')]),
    ("P10 dominant job by the lowest earnings", "chain.py",
     [('ascending=[True, True, False, True]).drop_duplicates(["pik", "t"])',
       'ascending=[True, True, True, True]).drop_duplicates(["pik", "t"])')]),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs")
    ap.add_argument("madeup")
    ap.add_argument("--report")
    a = ap.parse_args()
    lines, all_caught = [], True
    for name, fname, reps in PLANTS:
        tmp = tempfile.mkdtemp(prefix="plant5112-")
        dst = os.path.join(tmp, "code")
        shutil.copytree(CODE, dst, ignore=shutil.ignore_patterns("__pycache__"))
        p = os.path.join(dst, fname)
        text = open(p).read()
        for old, new in reps:
            if text.count(old) != 1:
                raise SystemExit(f"{name}: the text to replace is not found once in {fname}")
            text = text.replace(old, new)
        open(p, "w").write(text)
        r = subprocess.run([sys.executable, os.path.join(HERE, "run_tests.py"), a.inputs, a.madeup, "--code", dst],
                           capture_output=True, text=True)
        failed = [ln.split("\t")[1] for ln in r.stdout.splitlines() if ln.startswith("FAILED")]
        caught = r.returncode != 0 and bool(failed)
        all_caught &= caught
        lines.append(f"{'CAUGHT' if caught else 'NOT CAUGHT'}\t{name}\tfailed: {'; '.join(failed) or 'none'}")
        shutil.rmtree(tmp)
    out = "\n".join(lines) + f"\n{'ALL PLANTED ERRORS CAUGHT' if all_caught else 'SOME NOT CAUGHT'}\n"
    print(out)
    if a.report:
        open(a.report, "w").write(out)
    sys.exit(0 if all_caught else 1)


if __name__ == "__main__":
    main()
