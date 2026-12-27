import json, os, glob, streamlit as st
from facts import facts
from agents import ROLES, debate, prompt, size
st.set_page_config(page_title="Bull vs bear", layout="centered"); st.title("Bull vs bear, with a referee")
st.caption("Roles argue over figures filed with the SEC. A claim with a figure that is not in the collected facts scores zero. Not investment advice.")
saved = sorted(glob.glob(os.path.join(os.path.dirname(__file__), "debates", "*.json"))); mode = st.radio("Source", ["Saved debate", "New debate"], horizontal=True); d = None
if mode == "Saved debate" and saved: d = json.load(open(st.selectbox("Debate", saved, format_func=os.path.basename)))
elif mode == "New debate":
    t = st.text_input("US ticker", "VRT").upper().strip(); key = os.environ.get("ANTHROPIC_API_KEY")
    if st.button("Run", type="primary"):
        with st.spinner("Reading SEC filings"): f = facts(t)
        if key:
            with st.status("Debating") as s: d = debate(f, log=lambda r: s.write(r))
            os.makedirs("debates", exist_ok=True); json.dump(d, open(f"debates/{t}_{f['date']}.json", "w"), indent=1)
        else:
            st.info("No ANTHROPIC_API_KEY found. Paste these prompts into Claude one by one."); st.dataframe(f["facts"])
            for r in ROLES: st.expander(r).code(prompt(r, f), language=None)
if d:
    v = d["verdict"]; st.subheader(f"{d['name']}: {v['verdict']}"); a, b, c = st.columns(3); a.metric("Bull", f"{v['bull_score']}/10"); b.metric("Bear", f"{v['bear_score']}/10"); c.metric("Price", f"${d['facts']['price_usd']}")
    st.write(v["reason"]); st.caption(d.get("written_by", "Written by an AI model, one request per role.")); st.markdown("**What would change it**"); [st.markdown(f"- {x}") for x in v["would_change_it"]]
    for tab, r in zip(st.tabs(list(d["statements"])), d["statements"]):
        with tab:
            for p in d["statements"][r]["points"]:
                st.markdown(p["claim"].replace("$", r"\$")); st.caption(f"Strength {p['strength']}/5. " + "; ".join(f"{k} = {d['facts'].get(k)} ({d['sources'].get(k)})" for k in p["facts"]))
                if p.get("unsupported"): st.warning("Not in the facts: " + ", ".join(p["unsupported"]))
            st.markdown(f"**Weakest link:** {d['statements'][r]['weakest_link']}".replace("$", r"\$"))
    acc = st.number_input("Paper account, USD", 1000, 1_000_000, 100_000); s = size(d, acc); st.write(f"Risking 1%: {s['shares']} shares, stop ${s['stop']}, position ${s['position']:,}, loss at the stop ${s['loss_at_stop']:,}.".replace("$", r"\$"))
