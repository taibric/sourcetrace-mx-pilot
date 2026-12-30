# SourceTrace-MX · pilot (v0.1)

A three-case pilot of SourceTrace-MX, a proposed benchmark of whether AI agents apply the right Mexican official rule, at the right date, using only the evidence available at that date.

Each question carries two clocks:

- **as-of date:** the date the answer must be true for.
- **evidence cutoff:** the last date whose documents the agent may use.

An answer is correct only if the value, status or operative date is right **and** the cited document supports the answer, is known, and was published by the cutoff. Where the file does not support an answer, the correct output is to abstain.

## What is in the pilot

| Case | Official sources | What it tests |
| --- | --- | --- |
| UMA-2026 | INEGI bulletins 2025 and 2026, DOF notice of 9 Jan 2026, LDVUMA art. 5 | Published vs. in force (8 Jan vs. 1 Feb), future-evidence leakage, abstention when a value is due to change |
| SM-2027 | DOF resolution of 21 Dec 2026 (CONASAMI) | Published in December, in force 1 Jan 2027; refusing to apply next year's amount early |
| LFDA-ISP-2026 | DOF decree of 18 Dec 2026 (evening edition) | Operative date computed from a transitory provision: 180 calendar days after publication |

The source documents are public, but the experiment runs on manually curated structured facts, not on raw documents or retrieval. The primary sources for the scored questions were checked on 30 Dec 2026. Raw files and document hashes are not included; the corpus is not yet frozen. Future as-of dates are projections under the evidence cutoff, not independently verified subsequent outcomes.

## Layout

- `schema/case.schema.json`: case format (typed temporal status, effective rules, gold labels).
- `cases/`: the three cases, 11 questions.
- `runner/stmx.py`: operative-date engine, three zero-cost baselines and deterministic validators.
- `tests/`: unit tests, including deliberately corrupted outputs.
- `docs/annotation_rules.md`: counting and labelling rules.
- `results/`: baseline results.

## Run

```
python3 runner/stmx.py
python3 -m unittest discover -s tests -v
```

No network access, API key or paid model is needed.

## Baseline results (8 source-checked questions; 3 provisional separately)

| Baseline | Source-checked | Provisional | Future evidence citations |
| --- | --- | --- | --- |
| naive_latest_document | 2/8 | 0/3 | 2 |
| asof_rule_based | 7/8 | 3/3 | 0 |
| gold-label oracle (harness check only) | 8/8 | 3/3 | 0 |

The source-checked subset is not independently double-annotated. These are deterministic fixture results, not model accuracy, generalization evidence, or legal advice.

- **naive_latest_document** takes the newest document and treats publication as entry into force. It fails almost everything and cites evidence published after the cutoff twice.
- **asof_rule_based** respects the cutoff and computes operative dates from transitory rules, but has no notion of when a value stops applying. It carries the 2025 UMA forward to 1 Feb 2026, although LDVUMA art. 5 says a new value takes effect that day. That stale-value failure is the kind the full benchmark targets.
- **oracle** returns the gold labels and checks the harness.

Model baselines are not run in this pilot; `model_adapter_stub` marks where they plug in.

## Status and limits

- The three LFDA answers are provisional. The date calculation assumes day 1 is the day after publication (16 June 2027 is day 180); a qualified legal reviewer must confirm the interpretation. Neither interpretation is established as legal advice by this pilot.
- The schema describes the format; the runtime scores controlled fixture fields but does not verify arbitrary citations or retrieve source documents. Full schema enforcement, document hashing, supersession, and legal review are future work.
- The deliberately simple as-of baseline has a known stale-value error. This is a test of the harness, not a model result. See the audit note for repaired scoring and test coverage.

## Authorship

Project concept and direction: Natalia Briseño Campillo. Initial implementation generated with Claude; separate validator audit and candidate fixes prepared with ChatGPT (Jenni). Publication of this independent pilot was approved by Natalia on 30 December 2026.

## License

Code (runner, tests and schema) is available under the MIT License (see LICENSE). Original annotations and accompanying documentation are licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), with attribution to Natalia Briseño Campillo / SourceTrace-MX. This does not apply to any third-party material or underlying public documents, which retain their respective legal status. No rights to other projects are granted.
