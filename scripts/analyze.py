#!/usr/bin/env python3
"""Parse ECML PKDD 2026 author list and produce a gender / diversity dataset."""
import xml.etree.ElementTree as ET
import re, json, collections

SRC = "/root/.claude/uploads/0a5813e0-9f25-5d5e-9249-bda60fbace58/a252330c-Papers_3.xls"
NS = {"ss": "urn:schemas-microsoft-com:office:spreadsheet"}

# ---------- 1. read rows ----------
rows = []
for r in ET.parse(SRC).getroot().findall(".//ss:Row", NS):
    c = r.find("ss:Cell/ss:Data", NS)
    if c is not None and c.text:
        rows.append(c.text)
# drop header
papers = [r for r in rows if r.strip().lower() != "authors"]

# ---------- 2. parse authors ----------
def clean(s):
    return re.sub(r"\s+", " ", s).strip()

def split_authors(paper):
    """Split a paper string into (name, affiliation, is_corresponding) tuples."""
    out = []
    for chunk in paper.split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        corr = "*" in chunk
        # affiliation is the FIRST parenthesised group
        m = re.match(r"^(.*?)\((.*)\)\s*\*?\s*$", chunk)
        if m:
            name = m.group(1)
            aff = m.group(2)
        else:
            name = chunk
            aff = ""
        name = clean(name.replace("*", ""))
        aff = clean(aff.replace("*", ""))
        if name:
            out.append((name, aff, corr))
    return out

paper_authors = [split_authors(p) for p in papers]

# flatten -> instance level (every appearance = one "attendee slot")
instances = []          # (name, aff, corr, paper_idx)
for i, pa in enumerate(paper_authors):
    for (n, a, c) in pa:
        instances.append((n, a, c, i))

# ---------- 3. gender inference ----------
from names_dataset import NameDataset
nd = NameDataset()

def first_name(full):
    toks = [t for t in re.split(r"[\s\.]+", full) if t]
    # skip single-letter initials to reach a real given name
    for t in toks:
        if len(t) > 1:
            return t
    return toks[0] if toks else ""

CACHE = {}
def infer_gender(full):
    fn = first_name(full)
    key = fn.lower()
    if key in CACHE:
        return CACHE[key]
    res = ("Unknown", 0.0, None)
    if fn:
        try:
            s = nd.search(fn)
        except Exception:
            s = None
        if s and s.get("first_name"):
            g = s["first_name"].get("gender") or {}
            country = s["first_name"].get("country") or {}
            top_country = max(country, key=country.get) if country else None
            if g:
                lab = max(g, key=g.get)
                p = g[lab]
                if p >= 0.60:
                    res = (lab, round(p, 3), top_country)
                else:
                    res = ("Unknown", round(p, 3), top_country)
    CACHE[key] = res
    return res

# ---------- 4. aggregate ----------
# unique authors (by normalized name)
def norm(n):
    return re.sub(r"[^a-z ]", "", n.lower()).strip()

uniq = {}   # norm -> {name, count, gender, prob, country, affs:set}
for (n, a, c, pi) in instances:
    k = norm(n)
    if not k:
        continue
    if k not in uniq:
        lab, p, ctry = infer_gender(n)
        uniq[k] = {"name": n, "count": 0, "gender": lab, "prob": p,
                   "country": ctry, "affs": set(), "corr": 0}
    uniq[k]["count"] += 1
    if a:
        uniq[k]["affs"].add(a)
    if c:
        uniq[k]["corr"] += 1

def gender_counts(items):
    c = collections.Counter(x["gender"] for x in items)
    return {"Female": c.get("Female", 0), "Male": c.get("Male", 0),
            "Unknown": c.get("Unknown", 0)}

unique_list = list(uniq.values())
inst_genders = [uniq[norm(n)]["gender"] for (n, a, c, pi) in instances if norm(n)]

stats = {
    "n_papers": len(papers),
    "n_authorship_slots": len(instances),
    "n_unique_authors": len(unique_list),
    "avg_authors_per_paper": round(len(instances) / len(papers), 2),
    "gender_unique": gender_counts(unique_list),
    "gender_instances": dict(collections.Counter(inst_genders)),
    "n_corresponding": sum(1 for i in instances if i[2]),
}

# corresponding-author gender (leadership proxy)
corr_genders = []
for (n, a, c, pi) in instances:
    if c and norm(n):
        corr_genders.append(uniq[norm(n)]["gender"])
stats["gender_corresponding"] = dict(collections.Counter(corr_genders))

# per-paper first-author gender (first listed author)
first_author_genders = []
solo_female = solo_male = 0
for pa in paper_authors:
    if not pa:
        continue
    fa = pa[0][0]
    if norm(fa):
        first_author_genders.append(uniq[norm(fa)]["gender"])
stats["gender_first_author"] = dict(collections.Counter(first_author_genders))

# country distribution (from name-inferred nationality of unique authors)
country_counter = collections.Counter(
    x["country"] for x in unique_list if x["country"])
stats["top_countries"] = country_counter.most_common(15)

# top affiliations (by authorship slots)
aff_counter = collections.Counter()
aff_gender = collections.defaultdict(lambda: collections.Counter())
def norm_aff(a):
    a = a.lower()
    # collapse common variants
    a = re.sub(r"\s+", " ", a).strip()
    return a
for (n, a, c, pi) in instances:
    if a and norm(n):
        na = a.strip()
        aff_counter[na] += 1
        aff_gender[na][uniq[norm(n)]["gender"]] += 1
stats["top_affiliations"] = [
    {"name": a, "count": ct,
     "female": aff_gender[a]["Female"], "male": aff_gender[a]["Male"],
     "unknown": aff_gender[a]["Unknown"]}
    for a, ct in aff_counter.most_common(20)]

# gender split by team size
size_gender = collections.defaultdict(lambda: collections.Counter())
for pa in paper_authors:
    size = len(pa)
    bucket = "1 (solo)" if size == 1 else "2-3" if size <= 3 else "4-6" if size <= 6 else "7+"
    for (n, a, c) in pa:
        if norm(n):
            size_gender[bucket][uniq[norm(n)]["gender"]] += 1
stats["gender_by_teamsize"] = {k: dict(v) for k, v in size_gender.items()}

# share of papers with >=1 female (instance-level)
papers_with_female = 0
papers_all_male = 0
for pa in paper_authors:
    gs = [uniq[norm(n)]["gender"] for (n, a, c) in pa if norm(n)]
    if "Female" in gs:
        papers_with_female += 1
    elif gs and all(g == "Male" for g in gs):
        papers_all_male += 1
stats["papers_with_female"] = papers_with_female
stats["papers_all_male"] = papers_all_male

# ---------- 5. dump ----------
out = {
    "stats": stats,
    "generated_from": "ECML PKDD 2026 Research Track author list (Papers_3.xls)",
}
with open("data.json", "w") as f:
    json.dump(out, f, indent=1)

# console summary
gu = stats["gender_unique"]
tot = sum(gu.values())
print("Papers:", stats["n_papers"])
print("Authorship slots:", stats["n_authorship_slots"])
print("Unique authors:", stats["n_unique_authors"])
print("Unique gender:", gu)
kn = gu["Female"] + gu["Male"]
print(f"  Female share (of gendered): {gu['Female']/kn*100:.1f}%")
print(f"  Male share   (of gendered): {gu['Male']/kn*100:.1f}%")
print(f"  Unknown/undetermined: {gu['Unknown']/tot*100:.1f}%")
print("Instances gender:", stats["gender_instances"])
print("Corresponding:", stats["gender_corresponding"])
print("First author:", stats["gender_first_author"])
print("Top countries:", stats["top_countries"][:8])
print("Papers with >=1 female:", papers_with_female, "/", stats["n_papers"])
