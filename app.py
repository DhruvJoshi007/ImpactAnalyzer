import json
from pathlib import Path

import pandas as pd
import streamlit as st

import analyzer as A

ROOT = Path(__file__).parent
st.set_page_config(page_title="ImpactTrace | Requirement-to-Code Impact Analyzer", layout="wide")

st.markdown("""
<style>
.block-container {padding-top: 1.4rem;}
.card {background:#1e2024;border:1px solid #33363b;border-radius:12px;padding:14px 18px;}
.big {font-size:2rem;font-weight:700;line-height:1.1;}
.lbl {color:#9aa0a6;font-size:.8rem;text-transform:uppercase;letter-spacing:.05em;}
.red{color:#ff6b6b}.org{color:#f4a261}.grn{color:#b7f34d}
.hero {border-left:5px solid #b7f34d;padding-left:14px;margin-bottom:10px;}
</style>
""", unsafe_allow_html=True)


@st.cache_data
def load():
    funcs, params = A.parse_repo(ROOT / "repo")
    scen = json.loads((ROOT / "data/scenarios.json").read_text())
    reqs = json.loads((ROOT / "data/requirements.json").read_text())
    llm = json.loads((ROOT / "data/cached_llm.json").read_text())
    return funcs, params, scen, reqs, llm


funcs, params, scenarios, reqs, llm_cache = load()

st.markdown("""<div class="hero"><h2 style="margin:0">ImpactTrace</h2>
<span style="color:#9aa0a6">Change a requirement. See every function, test and safety level it touches, in seconds, not days.</span></div>""",
            unsafe_allow_html=True)

with st.sidebar:
    st.header("Requirement change")
    sid = st.selectbox("Pick a change request", [s["id"] for s in scenarios],
                       format_func=lambda i: next(s["title"] for s in scenarios if s["id"] == i))
    depth = st.slider("Propagation depth", 1, 3, 2, help="How many hops of callers / data-flow to follow.")
    st.divider()
    st.caption(f"Repo: {len(funcs)} functions, {len(params)} calibration params, "
               f"{sum(1 for f in funcs.values() if f['tests'])} tested functions")
    st.caption("Impact comes from a deterministic code + data-flow graph. The LLM only explains and drafts tests.")

sc = next(s for s in scenarios if s["id"] == sid)
res = A.analyze(funcs, sc, depth)
rows = res["rows"]
df = pd.DataFrame(rows)

# --- change card
st.markdown(f"""<div class="card"><span class="lbl">Change request</span><br>
<b style="font-size:1.2rem">{sc['title']}</b><br>
<span style="color:#9aa0a6">{reqs.get(sc['requirement'], '')}</span><br>
<span style="color:#9aa0a6"><i>Why:</i> {sc['reason']}</span></div>""", unsafe_allow_html=True)
st.write("")

# --- metrics
untested = int((~df["tested"]).sum())
critical = int((df["severity"] == "Critical").sum())
asil_cd = int(df["asil"].isin(["C", "D"]).sum())
n_reqs = len({q.strip() for r in rows for q in r["reqs"].split(",") if q.strip()})
cols = st.columns(6)
metrics = [("Impacted functions", len(rows), ""), ("Critical", critical, "red"), ("Untested impacted", untested, "org"),
           ("ASIL C/D hit", asil_cd, "org"), ("Requirements to re-verify", n_reqs, ""),
           ("Analysis time", f"{res['elapsed']*1000:.0f} ms", "grn")]
for c, (lbl, val, cls) in zip(cols, metrics):
    c.markdown(f'<div class="card"><div class="lbl">{lbl}</div><div class="big {cls}">{val}</div></div>', unsafe_allow_html=True)

st.caption("**Tested on real code:** on open-source code it had never seen (CANopenNode), this version found 3% of "
           "affected functions, and 40% of its flags were right. A newer engine, not in this app yet, found 44%, "
           "with 22% of its flags right. This is an early prototype.")

st.write("")
left, right = st.columns([3, 2])

with left:
    st.subheader("Impact graph")
    st.caption("Solid = function call. Dashed cyan = shared signal (data flow). Bright = impacted, colour = ASIL level "
               "(red D, orange C, yellow B, green A, grey QM).")
    st.graphviz_chart(A.to_dot(funcs, {r["function"] for r in rows}), width="stretch")

with right:
    st.subheader("Impacted functions")
    show = df.copy()
    show["tested"] = show["tested"].map({True: "yes", False: "NO"})
    st.dataframe(show[["function", "asil", "severity", "tested", "reason"]], hide_index=True, width="stretch",
                 height=360)
    other = sorted({q.strip() for r in rows for q in r["reqs"].split(",") if q.strip()} - {sc["requirement"]})
    if other:
        st.warning(f"Changing {sc['requirement']} also pulls in {len(other)} other requirements that a manual trace "
                   "often misses: " + ", ".join(f"`{q}`" for q in other))

tab1, tab2, tab3, tab4 = st.tabs(["Missing tests", "Why impacted (trace)", "AI explanation and patch", "Change report"])

with tab1:
    miss = [r for r in rows if not r["tested"]]
    if miss:
        st.error(f"{len(miss)} impacted functions have no unit test. Verification gap before this change can ship.")
        st.dataframe(pd.DataFrame(miss)[["function", "file", "asil", "severity", "reqs"]], hide_index=True,
                     width="stretch")
    else:
        st.success("Every impacted function has at least one test.")

with tab2:
    pick = st.selectbox("Function", [r["function"] for r in rows])
    r = next(x for x in rows if x["function"] == pick)
    chain, cur = [], pick
    info = {x["function"]: x for x in rows}
    while cur:
        chain.append(cur)
        cur = info[cur]["via"]
    st.markdown(f"**Reason:** {r['reason']}  \n**Path:** " + " ← ".join(f"`{c}`" for c in chain) +
                f"  \n**ASIL {r['asil']}**, severity **{r['severity']}**, tests: {r['tests']}")
    st.code(funcs[pick]["body"], language="c")

llm = llm_cache.get(sc["id"])
with tab3:
    if llm:
        st.caption("Pre-generated and cached, so the demo works offline. Plug in any LLM for new changes.")
        st.markdown(llm["summary"])
        st.code(llm["patch"], language="diff")
        st.markdown("**Suggested new tests**")
        for t in llm["tests"]:
            st.markdown(f"- {t}")
    else:
        st.info("No cached explanation for this change.")

with tab4:
    md = A.report_md(sc, res, llm, reqs)
    st.download_button("Download report (Markdown)", md, file_name=f"impact_{sc['id']}.md")
    st.markdown(md)
