"""Build docs/index.html: a self-contained static demo of ImpactTrace (for GitHub Pages).
Run: .venv/bin/python static_build.py
All analysis is precomputed here with analyzer.py, so the page needs no server and no network."""
import json
from pathlib import Path

import analyzer as A

ROOT = Path(__file__).parent
funcs, params = A.parse_repo(ROOT / "repo")
scenarios = json.loads((ROOT / "data/scenarios.json").read_text())
reqs = json.loads((ROOT / "data/requirements.json").read_text())
llm = json.loads((ROOT / "data/cached_llm.json").read_text())
calls, flows = A.edges(funcs)

# layered layout: longest path over call + data-flow edges
layer = {n: 0 for n in funcs}
for _ in range(len(funcs)):
    for a, b in calls:
        layer[b] = max(layer[b], layer[a] + 1)
    for w, r, _g in flows:
        layer[r] = max(layer[r], layer[w] + 1)
W, H = 1040, 560
maxl = max(layer.values())
cols = {}
for n in sorted(funcs):
    cols.setdefault(layer[n], []).append(n)
pos = {}
for l, names in cols.items():
    for i, n in enumerate(names):
        pos[n] = [60 + l * (W - 200) / max(maxl, 1), 40 + (i + 0.5) * (H - 60) / len(names)]

graph = dict(
    nodes=[dict(id=n, file=f["file"], asil=f["asil"], tested=bool(f["tests"]), tests=f["tests"],
                reqs=f["reqs"], body=f["body"], x=round(pos[n][0]), y=round(pos[n][1])) for n, f in funcs.items()],
    calls=[list(e) for e in calls],
    flows=[[w, r, g] for w, r, g in flows])

out = []
for sc in scenarios:
    res = A.analyze(funcs, sc, 2)
    rows = res["rows"]
    other = sorted({q.strip() for r in rows for q in r["reqs"].split(",") if q.strip()} - {sc["requirement"]})
    out.append(dict(
        id=sc["id"], title=sc["title"], requirement=sc["requirement"], req_text=reqs[sc["requirement"]],
        reason=sc["reason"], rows=rows, ms=round(res["elapsed"] * 1000, 1), recall=res["recall"],
        precision=res["precision"], other=other, llm=llm.get(sc["id"]),
        report=A.report_md(sc, res, llm.get(sc["id"]), reqs)))

data = json.dumps(dict(graph=graph, scenarios=out, reqs=reqs, nfuncs=len(funcs)), ensure_ascii=False).replace("</", "<\\/")
html = (ROOT / "static_template.html").read_text().replace("/*DATA*/null", data)
(ROOT / "docs").mkdir(exist_ok=True)
(ROOT / "docs/index.html").write_text(html)
print("wrote docs/index.html", len(html) // 1024, "KB")
