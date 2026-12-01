"""Call Routing Outline  -  SY Communications
Upload a collector export (.json) -> customer-friendly call routing outline + PDF."""
import json
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

import render
from routing import Model, tidy

HERE = Path(__file__).parent
st.set_page_config(page_title="Call Routing Outline", page_icon="📞", layout="wide")

# ---------- optional password (set APP_PASSWORD in Streamlit Secrets to turn on) ----------
try:
    pw = st.secrets.get("APP_PASSWORD", "")
except Exception:
    pw = ""
if pw and not st.session_state.get("authed"):
    st.title("Call Routing Outline")
    if st.text_input("Password", type="password") == pw:
        st.session_state.authed = True
        st.rerun()
    st.stop()

st.markdown("""<style>
.block-container{padding-top:2rem;max-width:1200px}
div[data-testid="stMetricValue"]{font-size:1.6rem}
</style>""", unsafe_allow_html=True)

st.title("Call Routing Outline")
st.caption("Upload a routing export from the collector and get a customer-ready outline and PDF.")

# ---------- 1. the file ----------
c1, c2 = st.columns([3, 1])
with c1:
    up = st.file_uploader("Routing export (.json from the collector)", type=["json"])
with c2:
    st.write("")
    use_sample = st.toggle("Use the sample (Currans)", value=False)

with st.expander("📋 How to collect a phone system's routing", expanded=not up and not use_sample):
    st.markdown(
        "1. Log into the customer's phone system in **Chrome** as normal and open any page of it.\n"
        "2. Press **F12**, then click the **Console** tab.\n"
        "3. Click the copy icon on the code below, click in the Console, paste (**Ctrl+V**) and press **Enter**.\n"
        "   - The first time, Chrome may ask you to type `allow pasting` and press Enter. Then paste again.\n"
        "4. Enter the customer name when asked. A green box shows progress and the file lands in your **Downloads**.\n"
        "5. Upload that file here.\n\n"
        "It only **reads** settings, using the login you're already signed in with. Nothing is changed or sent anywhere else.")
    st.code((HERE / "collector" / "browser_collector.js").read_text(encoding="utf-8"), language="javascript")

if up:
    raw = up.getvalue()
elif use_sample:
    raw = (HERE / "sample" / "Currans_sample.json").read_bytes()
else:
    st.info("Run the **browser collector** above on the customer's phone system, then upload the file it downloads.")
    st.stop()

try:
    data = json.loads(raw.decode("utf-8"))
    assert "inbound_routes" in data
except Exception:
    st.error("That file isn't a collector export. Upload the .json the collector saved.")
    st.stop()

file_key = f"{data.get('host')}-{data.get('collected_at')}"
if st.session_state.get("file_key") != file_key:
    st.session_state.file_key = file_key
    st.session_state.pop("names", None)

# ---------- 2. settings ----------
collected = data.get("collected_at", "")
try:
    when = datetime.fromisoformat(collected).strftime("%-d %B %Y")
except Exception:
    when = datetime.now().strftime("%-d %B %Y")

s1, s2, s3 = st.columns(3)
customer = s1.text_input("Customer name", tidy(data.get("customer", "")) or "Customer")
brand = s2.selectbox("Brand on the outline", list(render.BRANDS))
when = s3.text_input("Date shown", when)

# ---------- which numbers (for shared / multi-tenant systems) ----------
base = Model(data)
all_routes = base.routes()
labels = {r["sys"]: f'{tidy(r["sys"])}  ({", ".join(r["numbers"][:3])}{"…" if len(r["numbers"]) > 3 else ""})'
          for r in all_routes}
if len(all_routes) > 1:
    with st.expander(f"Which numbers belong to this customer? ({len(all_routes)} on this system)",
                     expanded=len(all_routes) > 8):
        st.caption("On a shared (multi-tenant) system, pick just this customer's numbers. The outline then only "
                   "follows those calls, so other customers' groups, menus and people never appear.")
        quick = st.text_input("Quick select: name or number contains", key="quick",
                              placeholder="e.g. Chester, or 01244")
        q = quick.strip().lower().replace(" ", "")
        default = [s for s, l in labels.items() if not q or q in l.lower().replace(" ", "")]
        picked = st.multiselect("Numbers on this outline", list(labels), default=default,
                                format_func=lambda s: labels[s], key=f"pick_{file_key}_{q}")
else:
    picked = list(labels)
if not picked:
    st.warning("Pick at least one number.")
    st.stop()
only = set(picked)

# ---------- friendly names (only the things this outline mentions) ----------
if "names" not in st.session_state:
    st.session_state.names = pd.DataFrame(
        [{"Type": t, "Name on the system": n, "Name on the outline": tidy(n)} for t, n in base.group_names()])
probe = Model(data)
probe.routes(only)
used = {f"{k}|{n}" for k, n in probe.used}
names = st.session_state.names
mask = [f"{t}|{n}" in used for t, n in zip(names["Type"], names["Name on the system"])]

with st.expander("Friendly names — rename anything the customer will see", expanded=False):
    st.caption("System names like *Chester_OOH* read better as *Chester out-of-hours voicemail*. Only the right-hand column changes.")
    edited = st.data_editor(names[mask], hide_index=True, width="stretch",
                            disabled=["Type", "Name on the system"], key=f"names_editor_{len(used)}")
    names.loc[edited.index, "Name on the outline"] = edited["Name on the outline"]
    st.session_state.names = names
    st.download_button("Save these names (.json)",
                       st.session_state.names.to_json(orient="records"), f"{customer}_names.json",
                       help="Load them next time with the box below so you don't retype them.")
    names_up = st.file_uploader("Load saved names", type=["json"], key="names_up")
    if names_up:
        saved = {(r["Type"], r["Name on the system"]): r["Name on the outline"] for r in json.loads(names_up.getvalue())}
        df = st.session_state.names.copy()
        df["Name on the outline"] = [saved.get((t, n), o) for t, n, o in
                                     zip(df["Type"], df["Name on the system"], df["Name on the outline"])]
        st.session_state.names = df

overrides = {f"{r['Type']}|{r['Name on the system']}": r["Name on the outline"]
             for _, r in st.session_state.names.iterrows() if str(r["Name on the outline"]).strip()}

# ---------- how each menu (IVR) appears ----------
if "ivr_modes" not in st.session_state:
    st.session_state.ivr_modes = {}
ivr_rows = probe.ivr_table()
if ivr_rows:
    with st.expander(f"Menus (IVR) — how they appear ({len(ivr_rows)})", expanded=False):
        st.caption("Engineers often use a menu just to play a 'we're closed' greeting. *Auto* shows a menu with no "
                   "real options as a recorded message. Change it here, and optionally type what the message says.")
        df = pd.DataFrame([{"Menu on the system": n, "Detected": det,
                            "Show as": st.session_state.ivr_modes.get(n, {}).get("mode", "Auto"),
                            "What the message says (optional)": st.session_state.ivr_modes.get(n, {}).get("text", "")}
                           for n, det in ivr_rows])
        ed = st.data_editor(df, hide_index=True, width="stretch", key=f"ivr_editor_{len(ivr_rows)}",
                            disabled=["Menu on the system", "Detected"],
                            column_config={"Show as": st.column_config.SelectboxColumn(
                                options=["Auto", "Menu with options", "Recorded message"], required=True)})
        for _, r in ed.iterrows():
            st.session_state.ivr_modes[r["Menu on the system"]] = {
                "mode": r["Show as"], "text": r["What the message says (optional)"] or ""}

model = Model(data, overrides, st.session_state.ivr_modes)
routes = model.routes(only)
checks = model.checks(routes)

# ---------- 3. summary, checks, outputs ----------
m1, m2, m3, m4 = st.columns(4)
m1.metric("Numbers / routes", len(routes))
m2.metric("Ring groups", sum(1 for k, _ in model.used if k == "Ring group"))
m3.metric("Menus (IVR)", sum(1 for k, _ in model.used if k == "Menu (IVR)"))
m4.metric("Things to check", len(checks))

if checks:
    with st.expander(f"⚠️ Things to check ({len(checks)}) — for you, not shown to the customer", expanded=True):
        for c in checks:
            st.markdown(f"- {c}")

html = render.build_html(routes, customer, brand, when)
safe = "".join(ch if ch.isalnum() else "-" for ch in customer).strip("-")
d1, d2, _ = st.columns([1, 1, 2])
with d1:
    try:
        pdf = render.build_pdf(routes, customer, brand, when)
        st.download_button("⬇️ Download PDF", pdf, f"{safe}-Call-Routing.pdf", "application/pdf",
                           type="primary", width="stretch")
    except Exception as ex:
        st.error(f"PDF couldn't be made here: {ex}")
with d2:
    st.download_button("Download as web page", html, f"{safe}-Call-Routing.html", "text/html",
                       width="stretch")

st.subheader("Preview")
if hasattr(st, "iframe"):
    st.iframe(html, height=900 + 640 * len(routes))  # all customer data is HTML-escaped in render.py
else:
    components.html(html, height=900 + 640 * len(routes), scrolling=True)
