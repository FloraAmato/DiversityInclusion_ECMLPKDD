# ECML PKDD 2026 — Diversity & Inclusion Dashboard

An elegant, self-contained web dashboard characterizing the **gender diversity and
inclusion** of the ECML PKDD 2026 Research Track authorship.

👉 Open **[`index.html`](index.html)** in any browser (no server, no internet
connection required — Chart.js and all data are bundled locally).

![overview](docs/preview.png)

## What it shows

| Panel | Question it answers |
|-------|---------------------|
| **Headline KPIs** | How many papers, authors and appearances? What share are women? |
| **Overall gender balance** | The women / men / undetermined split across all distinct authors. |
| **Representation by seniority** | Does the share of women change between *all authors*, *first authors* and *corresponding authors*? |
| **Composition by team size** | Gender mix of solo vs. small vs. large author teams. |
| **Inclusion at the paper level** | How many papers include at least one woman. |
| **Institutions** | Gender balance of the 15 most-represented affiliations. |
| **Cultural & linguistic diversity** | Approximate onomastic (name-based) origin of the community. |

## Key figures

- **1,259** papers · **4,841** authorship appearances · **4,102** distinct authors.
- **24.3 %** of authors *whose gender could be inferred* are women.
- Women's share is **essentially flat across roles** — 24.3 % of all authors,
  24.6 % of first authors, 24.4 % of corresponding authors — i.e. no visible
  drop-off at the more senior, more visible positions.
- **51.6 %** of papers (650 / 1,259) include at least one woman.

## Data & method

- **Source:** ECML PKDD 2026 Research Track author list (`Papers_3.xls`, Excel XML).
- **Gender inference:** given names are matched against an open, multi-national
  names dictionary ([`names-dataset`](https://pypi.org/project/names-dataset/),
  100+ countries). A name is labelled *woman* / *man* only when the dominant
  probability is ≥ 60 %; otherwise it is *undetermined*. Percentages of women are
  reported **among names whose gender could be inferred**, so the many
  undetermined entries (initials, transliterated names) do not dilute the signal.
- **Limitations:** name-based inference is probabilistic and binary; it cannot
  capture non-binary identities or self-identification. Figures are indicative of
  aggregate representation, never statements about any individual.

## Reproducing the figures

```bash
pip install names-dataset
python scripts/analyze.py        # regenerates data/di_data.json
```

Then re-embed the JSON into `index.html` (the `const DATA = …` block) if the
source list changes.

## Repository layout

```
index.html            # the dashboard (data embedded inline)
assets/chart.umd.js   # vendored Chart.js 4 (offline)
data/di_data.json     # aggregated figures produced by the pipeline
scripts/analyze.py    # parsing + gender-inference pipeline
```

## Note on the Organisation Chairs

The request also referenced the ECML PKDD 2026
[Organisation Chairs page](https://ecmlpkdd.org/2026/organisation-chairs/).
That host was **not reachable** from the build environment (blocked by the
network policy), so the chair-level breakdown could not be included. The pipeline
in `scripts/analyze.py` can be pointed at that list to add a dedicated panel once
the data is available.
