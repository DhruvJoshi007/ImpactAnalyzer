"""Requirement-to-code impact analysis on a C repo. Deterministic: no LLM decides the impact."""
import re, time
from collections import deque
from pathlib import Path

ASIL_W = {"QM": 0, "A": 1, "B": 2, "C": 3, "D": 4}
PROX = {0: 1.0, 1: 0.7, 2: 0.5, 3: 0.3}

FUNC_RE = re.compile(
    r"/\*\s*REQ:\s*([\w\-, ]+?)\s*\|\s*ASIL:\s*(\w+)\s*\*/\s*\n\s*(?:static\s+)?[\w\s\*]*?\b(\w+)\s*\(([^)]*)\)\s*\{")
PLAIN_RE = re.compile(r"^(?:static\s+)?(?:int|void)\s+(\w+)\s*\(([^)]*)\)\s*\{", re.M)
WRITE_RE = re.compile(r"\b(g_\w+)\s*=(?!=)")
G_RE = re.compile(r"\b(g_\w+)\b")
CALL_RE = re.compile(r"\b(\w+)\s*\(")


def _body(text, open_idx):
    depth = 0
    for i in range(open_idx, len(text)):
        if text[i] == "{": depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[open_idx:i + 1]
    return text[open_idx:]


def parse_repo(root):
    root = Path(root)
    params = dict(re.findall(r"#define\s+(\w+)\s+(\S+)", (root / "src/config.h").read_text()))
    funcs = {}
    for f in sorted((root / "src").glob("*.c")):
        text = f.read_text()
        spans = []
        for m in FUNC_RE.finditer(text):
            spans.append((m.start(), m.end() - 1, m.group(3), m.group(1), m.group(2)))
        seen = {s[2] for s in spans}
        for m in PLAIN_RE.finditer(text):  # untagged helpers
            if m.group(1) not in seen:
                spans.append((m.start(), m.end() - 1, m.group(1), "", "QM"))
        for _, brace, name, reqs, asil in spans:
            body = _body(text, brace)
            funcs[name] = dict(name=name, file=f.name, reqs=[r.strip() for r in reqs.split(",") if r.strip()],
                               asil=asil, body=body)
    names = set(funcs)
    tests = {}
    for f in sorted((root / "tests").glob("*.c")):
        m = re.search(r"TESTS:\s*(.+?)\s*\*/", f.read_text())
        for fn in (m.group(1).split(",") if m else []):
            tests.setdefault(fn.strip(), []).append(f.name)
    for fn in funcs.values():
        body = fn["body"]
        writes = set(WRITE_RE.findall(body))
        reads = set(G_RE.findall(WRITE_RE.sub("", body)))
        fn["writes"], fn["reads"] = writes, reads
        fn["calls"] = {c for c in CALL_RE.findall(body) if c in names and c != fn["name"]}
        fn["params"] = {p for p in params if re.search(rf"\b{p}\b", body)}
        fn["tests"] = tests.get(fn["name"], [])
    return funcs, params


def edges(funcs):
    call = [(a, b) for a, f in funcs.items() for b in f["calls"]]
    flow = [(w, r, g) for w, fw in funcs.items() for g in fw["writes"]
            for r, fr in funcs.items() if r != w and g in fr["reads"]]
    return call, flow


def analyze(funcs, scenario, max_depth=2):
    t0 = time.perf_counter()
    req, param = scenario["requirement"], scenario["param"]
    seeds = {}
    for n, f in funcs.items():
        why = []
        if param in f["params"]: why.append(f"reads {param}")
        if req in f["reqs"]: why.append(f"implements {req}")
        if why: seeds[n] = "; ".join(why)
    # reverse-call and data-flow neighbours
    nbrs = {n: [] for n in funcs}
    for a, b in edges(funcs)[0]:
        nbrs[b].append((a, f"calls {b}()"))
    for w, r, g in edges(funcs)[1]:
        nbrs[w].append((r, f"reads {g} written by {w}()"))
    impact = {n: dict(depth=0, reason=why, via=None) for n, why in seeds.items()}
    q = deque(seeds)
    while q:
        cur = q.popleft()
        d = impact[cur]["depth"]
        if d >= max_depth: continue
        for nxt, why in nbrs[cur]:
            if nxt not in impact:
                impact[nxt] = dict(depth=d + 1, reason=why, via=cur)
                q.append(nxt)
    rows = []
    for n, info in impact.items():
        f = funcs[n]
        aw = ASIL_W.get(f["asil"], 0)
        untested = not f["tests"]
        score = aw * PROX.get(info["depth"], 0.3) + (1.5 if untested and aw >= 2 else 0.5 if untested else 0)
        sev = "Critical" if (score >= 4 or (aw >= 3 and untested)) else "High" if score >= 2.5 else "Medium" if score >= 1 else "Low"
        rows.append(dict(function=n, file=f["file"], asil=f["asil"], depth=info["depth"], reason=info["reason"],
                         via=info["via"], tested=not untested, tests=", ".join(f["tests"]) or "none",
                         reqs=", ".join(f["reqs"]), score=round(score, 2), severity=sev))
    order = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
    rows.sort(key=lambda r: (order[r["severity"]], -r["score"]))
    gt = set(scenario.get("ground_truth", []))
    found = {r["function"] for r in rows}
    return dict(rows=rows, elapsed=time.perf_counter() - t0,
                recall=(len(gt & found) / len(gt)) if gt else None,
                precision=(len(gt & found) / len(found)) if gt and found else None,
                missed=sorted(gt - found), extra=sorted(found - gt))


def to_dot(funcs, impacted):
    col = {"D": "#e63946", "C": "#f4a261", "B": "#f9c74f", "A": "#90be6d", "QM": "#adb5bd"}
    by_file = {}
    for n, f in funcs.items(): by_file.setdefault(f["file"], []).append(n)
    out = ['digraph G {rankdir=LR; bgcolor="transparent"; node [shape=box, style="filled,rounded", fontname="Helvetica", fontsize=11];',
           'edge [color="#6c757d"];']
    for i, (file, names) in enumerate(sorted(by_file.items())):
        out.append(f'subgraph cluster_{i} {{label="{file}"; fontcolor="#adb5bd"; color="#495057"; style=rounded;')
        for n in names:
            f = funcs[n]
            if n in impacted:
                out.append(f'"{n}" [label="{n}\\nASIL {f["asil"]}", fillcolor="{col[f["asil"]]}", color="#ffffff", penwidth=3, fontcolor="#111111"];')
            else:
                out.append(f'"{n}" [label="{n}", fillcolor="#2b2d31", fontcolor="#777777", color="#444444"];')
        out.append("}")
    call, flow = edges(funcs)
    for a, b in call:
        hot = a in impacted and b in impacted
        out.append(f'"{a}" -> "{b}" [color="{"#ffffff" if hot else "#444444"}"];')
    for w, r, g in flow:
        hot = w in impacted and r in impacted
        out.append(f'"{w}" -> "{r}" [style=dashed, color="{"#4cc9f0" if hot else "#3a3f44"}", label="{g[2:] if hot else ""}", fontsize=9, fontcolor="#4cc9f0"];')
    out.append("}")
    return "\n".join(out)


def report_md(scenario, result, llm, reqs):
    rows = result["rows"]
    L = [f"# Change Impact Report: {scenario['title']}", "", f"**Reason for change:** {scenario['reason']}", "",
         f"- Impacted functions: **{len(rows)}**",
         f"- Untested impacted functions: **{sum(not r['tested'] for r in rows)}**",
         f"- ASIL C/D functions impacted: **{sum(r['asil'] in ('C', 'D') for r in rows)}**",
         f"- Analysis time: {result['elapsed']*1000:.1f} ms", "", "## Impacted functions", "",
         "| Function | File | ASIL | Severity | Why | Tests |", "|---|---|---|---|---|---|"]
    L += [f"| {r['function']} | {r['file']} | {r['asil']} | {r['severity']} | {r['reason']} | {r['tests']} |" for r in rows]
    rq = sorted({q.strip() for r in rows for q in r["reqs"].split(",") if q.strip()})
    L += ["", "## Requirements to re-verify", ""] + [f"- **{q}**: {reqs.get(q, '')}" for q in rq]
    if llm:
        L += ["", "## Summary", "", llm["summary"], "", "## Suggested change", "", "```diff", llm["patch"], "```",
              "", "## Suggested new tests", ""] + [f"- {t}" for t in llm["tests"]]
    return "\n".join(L)
