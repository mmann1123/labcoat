# Dogfood: labcoat on a real crop-classification benchmark

This is a 27-model study: crop-type classification from Sentinel-2 monthly time series in the Western Cape, trained on two tiles and tested on an adjacent tile. It went to a journal with an in-region versus out-of-region ranking inversion as its headline. After submission the authors found that the inversion was an artifact. September was missing for 41.5% of holdout pixels and never missing in training. Most raw-sequence pipelines filled it with 0 reflectance before a training-fitted scaler, while TabNet filled it with the holdout's own median.

labcoat was run against a read-only copy of the project's provenance layer and data (2026-11-20). The question was whether labcoat would have caught each failure.

## 1. The missing month that passed for a transfer failure

Data checks (`lc audit E-001`) ran on the published pipelines, written out as a `contract.json`, with profiles of the real training and holdout files:

```
ERROR [D3] [L-TAE pixel, published] fill value 0 on the inference path lies outside the training range of 4 column(s)
           where it fills real gaps: B2_September [0.0119, 0.262], B6_September [0.0483, 0.517], ...
ERROR [D1] [TabNet pixel, published] impute step on the inference path is fitted on holdout
ERROR [D2] [TabNet pixel, published] impute on *: fit_on differs between training ('train') and inference ('holdout')
ERROR [K5] [TabNet pixel, published] impute fitted on holdout: holdout statistics leak into the model
WARNING [D4] B2_September: missing 0.0% in training vs 41.5% in test; a missingness shift. Score test on observed and
             missing subsets ...
```

- The corrected pipeline, which fills from training medians on both paths, passes the data checks.
- EVI is not flagged by D3, because 0 lies inside its training range. That is the correct outcome for this rule.
- A code grep for `fillna(0)` (rule D8, since removed) also fired here, but five of its six hits on this code were harmless lines; the model-input checks (M1, M2) now catch the actual consequence.
- D2 does not fire for L-TAE, because training and inference both used `fillna(0)`. The code was "consistent"; the problem was that the gap and the out-of-range value existed only in the holdout. D3 and D4 are the rules that catch this case.

**Blind read (gate 4).** A reviewer agent got only the published results table, the inference code and the data. It did not see findings or notes. It named the September fill as the confound on its own, and rebuilt the observed/missing split: L-TAE scored 0.643 on September-observed fields and 0.270 on September-missing ones. It also made one wrong objection: it said the fill module was absent, but the module lives in `deep_learn/src/`. Its answer line would read `refuted`, which is why every objection needs an answer.

## 2. Literature read through the thesis

A blind briefer was given the question-specific template, but not the hypotheses. It briefed Belgiu and Drăguţ 2016 and quoted p. 28:
- RF accuracy "decreases when the algorithm is trained on different study areas"
- Juel et al.'s RF model "was not transferable to new areas"

Its verdict was "Bearing on SQ1: mixed". The submitted draft had cited this paper for trees *surviving* transfer.

## 3. Numbers drifting from results

The paper already had a hand-built provenance layer. labcoat imported it: 34 allowlisted sources, 40 figures and tables.

- `lc check numbers --strict` found nothing wrong except one false positive, `\arraystretch{1.15}`, which was fixed in the checker.
- It reported that the 367 macros are not recomputable cell by cell. They come from a script without per-number selectors (N6).
- A planted edit to `table1_filled.csv` fired N3 on the source and N2 on every table built from it.

## 4. Prior art found late

The prior-art hunter (gate 2) did not find Pham et al. 2024, the cross-year observation-dropout paper the authors had missed. It did find two relevant papers that were not in the project's corpus: Agronomy 2024 (10.3390/agronomy14051084) on cloud-quality shift in cross-regional crop classification, and an IDA 2025 study of temporal dropout. It ran 13 OpenAlex and Crossref queries, with no web search and no citation chasing. The gate-2 brief now requires at least 15 queries across sources, every axis of the claim (region, year, sensor), the mechanism in other fields' vocabulary, and citation chasing both ways from the three closest hits.

## 5. Wrong or missing citations

`lc check cites` ran against the draft and the existing 79 briefers.

- After matching by key, DOI and then title, 16 cited keys had no briefer.
- Five of these are datasets, software or self-citations, which `cite_exempt` handles.
- The other 11 are real gaps: papers cited in the draft that nobody had briefed, among them BreizhCrops, Hoppe 2024 and van Tricht 2023.
- 35 briefers name no PDF, and 105 cited sentences have no checked claim yet.

## Found along the way

The spatial leakage check (K1, K3) ran on field centroids. It found that field 187813 (wheat, identical area) is in both the training set and the "spatially disjoint" holdout: it straddles the tile edge. 22 holdout fields lie within 500 m of a training field, and 73 within 1 km. This is small (1 of 2,417 holdout fields duplicated), but it should be stated or removed.
