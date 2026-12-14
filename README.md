# ImpactTrace: Requirement-to-Code Impact Analyzer

Change a requirement and see every function, test and safety level (ASIL) it touches.

Impact is found by a deterministic call graph plus shared-signal data-flow graph over a C repo.
An LLM is only used to explain the result and draft tests (cached in `data/cached_llm.json`, so the demo works offline).

## Run

```bash
python3 -m venv .venv
.venv/bin/pip install streamlit networkx
.venv/bin/streamlit run app.py
```

## Layout
- `analyzer.py`: parser, graph, impact and risk scoring, report generation
- `app.py`: Streamlit single-screen UI
- `repo/`: synthetic powertrain C repo (functions tagged with `/* REQ: ... | ASIL: ... */`)
- `data/`: requirements, change scenarios with labelled ground truth, cached LLM output

## Accuracy
The demo repo is synthetic, and we wrote its answer key ourselves, so it says nothing about real-world accuracy.
On open-source code it had never seen (CANopenNode), this version found 3% of affected functions, and 40% of its flags were right.
A newer engine, not included here yet, found 44%, with 22% of its flags right. This is an early prototype.

## Contributors
- **DhruvJoshi007**
- **goksking**
