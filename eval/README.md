<h1 align="center">Evaluation</h1>

# 1. Purpose

Measures field-level accuracy and, more importantly, **silent errors**: fields that are wrong and were not sent to a person. It also plants wrong values (invented evidence, bad unit, impossible range, empty name) to prove validation catches them.

# 2. Contents

| Path | What it is |
| --- | --- |
| `run_eval.py` | Runs the evaluation, writes results, exits with an error if a gate fails |
| `results/` | Latest metrics and report |

# 3. Usage

```bash
python eval/run_eval.py
```

Gates: field accuracy at least 95%, zero silent errors, 100% of planted errors caught.
