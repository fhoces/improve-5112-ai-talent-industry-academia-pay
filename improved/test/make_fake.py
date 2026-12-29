"""Made-up files of the shape the paper describes, for study 5112, with the truth the chain must find.

    python3 test/make_fake.py <inputs folder> <out folder> [--seed N] [--small]

Writes <out>/data/ (the six linked files and MADE-UP.txt) and <out>/truth/ (what the generator itself knows:
the job spells give the annual observations, the PVS candidates and jobs give the links). All parameters below are
our own guesses of a plausible shape; none is a value printed in the paper. The AI field ids are read from the
paper's text (Table B.1) with a reader separate from the chain's, or made up when no text of the paper is in
<inputs folder>/paper/1.txt; either way they are written to <out>/paper/1.txt, which the tests give the chain. The truth is computed here in plain Python
from the generator's own spells and draws, not with the chain's code.
"""
import argparse
import csv
import glob
import os

import numpy as np

T = 84  # quarters 2001Q1 .. 2021Q4 (LEHD years of appendix A.5)
Y0 = 2001


def yq(t):
    return Y0 + t // 4, t % 4 + 1


def ai_ids_from_paper(path):
    lines = open(path, encoding="utf-8").read().splitlines()
    i = next(n for n, ln in enumerate(lines) if ln.strip() == "MAG fieldid")
    out = []
    for ln in lines[i + 1:]:
        if ln.strip().startswith("Table B.1:"):
            break
        if ln.strip().isdigit():
            out.append(int(ln.strip()))
    return out


def cpi_by_quarter(path):
    rows = list(csv.reader(open(path)))[1:]
    month = {}
    for date, v in rows:
        y, m = int(date[:4]), int(date[5:7])
        month[(y, m)] = float(v)
    base = month[(2015, 6)]
    fac = {}
    for y in range(Y0, 2022):
        for q in range(1, 5):
            c = sum(month[(y, 3 * (q - 1) + k)] for k in (1, 2, 3)) / 3
            fac[(y, q)] = base / c          # nominal * fac = June 2015 dollars
    return fac


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs")
    ap.add_argument("out")
    ap.add_argument("--seed", type=int, default=5112)
    ap.add_argument("--small", action="store_true")
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    paper_txt = os.path.join(a.inputs, "paper", "1.txt")
    cpi = cpi_by_quarter(sorted(glob.glob(os.path.join(a.inputs, "cpi", "CPIAUCNS_*.csv")))[-1])
    if os.path.exists(paper_txt):
        AI = ai_ids_from_paper(paper_txt)
    else:   # no text of the paper at hand: seven made-up ids stand in for Table B.1
        AI = [9200003 + 29 * k for k in range(7)]
    OTHER = [9100001 + 17 * k for k in range(8)]   # made-up ids of non-AI fields
    n_res, n_decoy = (6000, 2500) if a.small else (26000, 9000)

    # ------------------------------------------------ establishments and firms
    ACA = ["611310"] * 10 + ["611410", "611420", "611430"]
    IND = ["541511", "541512", "541715", "518210", "511210", "519130", "334413", "522110",
           "621111", "541990", "611110", "611710", "611691", "611519"]
    IND_P = np.array([10, 9, 9, 6, 6, 3, 3, 3, 3, 3, 2, 2, 1, 1], float)
    IND_P /= IND_P.sum()
    seins = {}          # sein -> (firmid, naics or None, kind or None)
    firm_seins = {}
    for i in range(120 + 300):
        kind = "academia" if i < 120 else "industry"
        firm = f"A{rng.integers(10**6, 10**7)}" if rng.random() < 0.7 else f"{rng.integers(10**8, 10**9)}"
        while firm in firm_seins:
            firm = f"A{rng.integers(10**6, 10**7)}"
        firm_seins[firm] = []
        for _ in range(int(rng.integers(1, 4))):
            s = f"{rng.integers(10**11, 10**12)}"
            naics = rng.choice(ACA) if kind == "academia" else rng.choice(IND, p=IND_P)
            if rng.random() < 0.015:
                seins[s] = (firm, None, None)
            else:
                seins[s] = (firm, str(naics), kind)
            firm_seins[firm].append(s)
    firms = list(firm_seins)
    aca_seins = [s for s, v in seins.items() if v[2] == "academia" or (v[2] is None and firms.index(v[0]) < 120)]
    ind_seins = [s for s in seins if s not in set(aca_seins)]
    aff_of_firm = {f: 5000 + i for i, f in enumerate(firms)}
    foreign_affs = list(range(9000, 9040))

    # ------------------------------------------------ persons and job spells
    used_piks = set()

    def new_pik():
        while True:
            p = f"{rng.integers(10**8, 10**9)}"
            if p not in used_piks:
                used_piks.add(p)
                return p

    def mu_sd(kind, y):
        if kind == "academia":
            return 9.75 + 0.004 * (y - Y0), 0.42
        return 9.95 + 0.02 * (y - Y0), 0.55 + 0.02 * (y - Y0)

    quarters = {}    # pik -> {sein: {t: nominal}}
    jobs = set()     # (pik, firm, year)

    def add_spell(pik, sein, t0, t1, a_eff, side_of=None):
        firm, naics, kind = seins[sein]
        k = kind or "industry"
        d = quarters.setdefault(pik, {}).setdefault(sein, {})
        ynoise = {}
        for t in range(t0, t1 + 1):
            y, q = yq(t)
            if side_of is not None:
                base = side_of.get(t)
                if base is None:
                    continue
                real = base * (rng.uniform(1.0, 2.0) if rng.random() < 0.1 else rng.uniform(0.05, 0.35))
            else:
                mu, sd = mu_sd(k, y)
                if y not in ynoise:
                    ynoise[y] = rng.normal(0, 0.15)
                real = float(np.exp(mu + sd * a_eff + ynoise[y] + rng.normal(0, 0.06)))
            nominal = max(1, int(round(real / cpi[(y, q)])))
            d[t] = nominal
            jobs.add((pik, firm, y))

    researchers = []
    years_w = np.array([1 + 0.0 * (y - 1996) for y in range(1996, 2021)])
    years_w /= years_w.sum()
    for i in range(n_res):
        pik = new_pik()
        r = {"pik": pik, "author": 1000000 + i, "ai_type": rng.random() < 0.75,
             "fy": int(rng.choice(np.arange(1996, 2021), p=years_w)), "main": []}
        cs = max(Y0, r["fy"] - int(rng.integers(0, 4)))
        t = (cs - Y0) * 4 + int(rng.integers(0, 4))
        sector = "academia" if rng.random() < 0.62 - 0.015 * (cs - Y0) else "industry"
        a_eff = rng.normal()
        prev = None
        main_q = {}
        while t < T:
            end = min(T - 1, t + int(rng.geometric(0.06)) - 1)
            pool = aca_seins if sector == "academia" else ind_seins
            sein = prev
            while sein == prev:
                sein = pool[int(rng.integers(len(pool)))]
            add_spell(pik, sein, t, end, a_eff)
            for tt in range(t, end + 1):
                main_q[tt] = quarters[pik][sein][tt] * cpi[yq(tt)]
            r["main"].append((sein, t, end))
            prev = sein
            if rng.random() < 0.08:
                break
            t = end + 1 + (0 if rng.random() < 0.8 else int(rng.integers(1, 3)))
            y = Y0 + t // 4
            if sector == "academia" and rng.random() < 0.3 + 0.02 * (y - Y0):
                sector = "industry"
            elif sector == "industry" and rng.random() < 0.15:
                sector = "academia"
        mains = {s for s, _, _ in r["main"]}
        for y in range(Y0, 2022):
            ts = [t for t in range(4 * (y - Y0), 4 * (y - Y0) + 4) if t in main_q]
            if ts and rng.random() < 0.12:
                s = None
                while s is None or s in mains or s in quarters[pik]:
                    s = list(seins)[int(rng.integers(len(seins)))]
                t0 = ts[0] + int(rng.integers(0, 2))
                add_spell(pik, s, t0, min(T - 1, t0 + int(rng.integers(0, 6))), a_eff, side_of=main_q)
                if not quarters[pik][s]:
                    del quarters[pik][s]
        researchers.append(r)

    decoys = []
    for i in range(n_decoy):
        pik = new_pik()
        a_eff = rng.normal()
        t, prev = int(rng.integers(0, 60)), None
        for _ in range(int(rng.integers(1, 4))):
            if t >= T:
                break
            pool = aca_seins if rng.random() < 0.5 else ind_seins
            sein = prev
            while sein == prev:
                sein = pool[int(rng.integers(len(pool)))]
            end = min(T - 1, t + int(rng.geometric(0.05)) - 1)
            add_spell(pik, sein, t, end, a_eff)
            prev, t = sein, end + 1
        decoys.append(pik)
    workers_at = {}
    for (pik, firm, y) in jobs:
        workers_at.setdefault(firm, set()).add(pik)
    workers_at = {f: sorted(v) for f, v in workers_at.items()}
    all_res_piks = [r["pik"] for r in researchers]

    # ------------------------------------------------ MAG papers, fields, PVS output
    papers, fields, pvs = [], [], []
    paper_authors = {}       # paper -> [author]
    top_field = {}
    by_author = {r["author"]: r for r in researchers}
    pid = 2000000
    for r in researchers:
        n = 1 + int(rng.poisson(0.9 * (2021 - r["fy"] + 1)))
        n = min(n, 60)
        for j in range(n):
            pid += int(rng.integers(1, 5))
            year = r["fy"] if j == 0 else int(rng.integers(r["fy"], 2022))
            papers.append((pid, year))
            p_ai = 0.72 if r["ai_type"] else 0.18
            top = int(rng.choice(AI)) if rng.random() < p_ai else int(rng.choice(OTHER))
            ts = round(float(rng.uniform(0.5, 0.95)), 6)
            fields.append((pid, top, ts))
            others = set()
            for _ in range(int(rng.integers(0, 3))):
                f = int(rng.choice(AI + OTHER))
                if f != top and f not in others:
                    others.add(f)
                    fields.append((pid, f, round(float(rng.uniform(0.1, ts - 0.01)), 6)))
            top_field[pid] = top
            auth = [r["author"]]
            if rng.random() < 0.3:
                co = researchers[int(rng.integers(len(researchers)))]["author"]
                if co not in auth:
                    auth.append(co)
            paper_authors[pid] = (year, auth)
    firm_of_aff = {v: f for f, v in aff_of_firm.items()}
    for pid_, (year, auth) in paper_authors.items():
        for au in auth:
            r = by_author[au]
            firm_now = None
            for sein, t0, t1 in r["main"]:
                if yq(t0)[0] <= year <= yq(t1)[0]:
                    firm_now = seins[sein][0]
            u = rng.random()
            if firm_now is not None and u < 0.85:
                affs = [aff_of_firm[firm_now]]
            elif rng.random() < 0.6:
                affs = [int(rng.choice(foreign_affs))]
            else:
                affs = [aff_of_firm[firms[int(rng.integers(len(firms)))]]]
            if rng.random() < 0.05:
                affs.append(aff_of_firm[firms[int(rng.integers(len(firms)))]])
            for aff in affs:
                if rng.random() < 0.07:
                    pvs.append((pid_, au, aff, ""))
                    continue
                cands = [r["pik"]]
                k = int(rng.choice([0, 1, 2], p=[0.55, 0.33, 0.12]))
                firm = firm_of_aff.get(aff)
                for _ in range(k):
                    if firm is not None and firm in workers_at and rng.random() < 0.6:
                        c = workers_at[firm][int(rng.integers(len(workers_at[firm])))]
                    elif rng.random() < 0.2:
                        c = all_res_piks[int(rng.integers(len(all_res_piks)))]
                    else:
                        c = decoys[int(rng.integers(len(decoys)))]
                    if c not in cands:
                        cands.append(c)
                for c in cands:
                    pvs.append((pid_, au, aff, c))

    # ------------------------------------------------ write data
    dd, td = os.path.join(a.out, "data"), os.path.join(a.out, "truth")
    os.makedirs(dd, exist_ok=True)
    os.makedirs(td, exist_ok=True)

    def w(name, header, rows, folder=dd):
        with open(os.path.join(folder, name), "w", newline="") as f:
            cw = csv.writer(f)
            cw.writerow(header)
            cw.writerows(rows)

    w("papers.csv", ["paper_id", "year"], sorted(papers))
    w("paper_fields.csv", ["paper_id", "field_id", "score"], sorted(fields))
    w("pvs_candidates.csv", ["paper_id", "author_id", "affiliation_id", "pik"], sorted(pvs))
    w("aff_firmid.csv", ["affiliation_id", "firmid"], sorted((v, f) for f, v in aff_of_firm.items()))
    w("ecf.csv", ["sein", "firmid", "naics"], sorted((s, v[0], v[1] or "") for s, v in seins.items()))
    ehf = []
    for pik in sorted(quarters):
        for sein in sorted(quarters[pik]):
            for t in sorted(quarters[pik][sein]):
                y, q = yq(t)
                ehf.append((pik, sein, y, q, quarters[pik][sein][t]))
    w("ehf.csv", ["pik", "sein", "year", "quarter", "earn"], ehf)
    os.makedirs(os.path.join(a.out, "paper"), exist_ok=True)   # the field list the tests give the chain
    with open(os.path.join(a.out, "paper", "1.txt"), "w") as f:
        f.write("Made-up stand-in for Table B.1, written by test/make_fake.py\nMAG fieldid\nField description\n")
        f.write("".join(f"{x}\nfield {k + 1}\n" for k, x in enumerate(AI)) + "Table B.1: made-up AI fields\n")
    open(os.path.join(dd, "MADE-UP.txt"), "w").write("Made-up files from test/make_fake.py. They mean nothing about the study.\n")

    # ------------------------------------------------ truth (from the generator's own spells and draws)
    aff_firm = {v: f for f, v in aff_of_firm.items()}
    rec = {}
    for pid_, au, aff, pik in pvs:
        rec.setdefault((pid_, au), []).append((aff, pik))
    author_piks = {}
    for (pid_, au), lst in rec.items():
        year = paper_authors[pid_][0]
        kept = set()
        for aff, pik in lst:
            firm = aff_firm.get(aff)
            if pik and firm and any((pik, firm, yy) in jobs for yy in range(year - 2, year + 3)):
                kept.add(pik)
        if len(kept) == 1:
            author_piks.setdefault(au, set()).update(kept)
    author_pik = {au: next(iter(s)) for au, s in author_piks.items() if len(s) == 1}
    papers_of_author = {}
    for pid_, (year, auth) in paper_authors.items():
        for au in auth:
            papers_of_author.setdefault(au, []).append(pid_)
    person_papers = {}
    for au, pik in author_pik.items():
        person_papers.setdefault(pik, set()).update(papers_of_author[au])
    year_of = {p: y for p, y in papers}
    ai_set = set(AI)
    people = []
    for pik, ps in person_papers.items():
        cnt = {}
        for p in ps:
            cnt[top_field[p]] = cnt.get(top_field[p], 0) + 1
        mx = max(cnt.values())
        tied = [f for f, c in cnt.items() if c == mx]
        people.append((pik, int(all(f in ai_set for f in tied)), min(year_of[p] for p in ps)))
    w("truth_people.csv", ["pik", "ai", "first_year"], sorted(people), td)
    w("truth_links.csv", ["author_id", "pik"], sorted(author_pik.items()), td)

    ann = []
    for pik, ai, fy in people:
        if not ai:
            continue
        d = quarters.get(pik, {})
        picked = {}
        for t in range(T):
            boq = [s for s, qs in d.items() if t in qs and (t - 1) in qs]
            if not boq:
                continue
            dom = sorted(boq, key=lambda s: (-d[s][t], s))[0]
            if (t + 1) in d[dom]:
                y, q = yq(t)
                picked.setdefault(y, {}).setdefault(dom, []).append(d[dom][t] * cpi[(y, q)])
        for y, jobs_y in picked.items():
            means = sorted(((sum(v) / len(v), s) for s, v in jobs_y.items()), key=lambda z: (-z[0], z[1]))
            m, s = means[0]
            ann.append((pik, y, s, repr(m), seins[s][2] or ""))
    w("truth_annual.csv", ["pik", "year", "sein", "q_real", "sector"], sorted(ann), td)
    print(f"made-up: {len(researchers)} researchers, {len(decoys)} other workers, {len(papers)} papers, "
          f"{len(pvs)} PVS rows, {len(ehf)} job-quarters; truth: {sum(p[1] for p in people)} AI persons linked")


if __name__ == "__main__":
    main()
