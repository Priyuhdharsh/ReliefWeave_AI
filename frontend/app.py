"""ReliefWeave AI — Emergency Response Command Center UI."""
import sys
import re
from pathlib import Path
PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import streamlit as st
from frontend import api_client as api
from frontend.api_client import APIError
from frontend.components.dashboard import render_dashboard
from frontend.components.hospitals import render_hospitals
from frontend.components.data_modules import render_data_module

st.set_page_config(page_title="ReliefWeave AI | Command Center", page_icon="🌊", layout="wide", initial_sidebar_state="expanded")

NAVIGATION = {
    "Coordinator": ["Dashboard", "Incidents", "Resources", "Hospitals", "Shelters", "AI Assistant", "Agent Monitor", "RAG Pipeline", "Evaluations", "Analytics", "Reports", "MCP Tools", "Settings", "Audit Logs", "Profile"],
    "Hospital": ["Dashboard", "Incidents", "Resources", "Hospitals", "Shelters", "Reports", "Settings", "Profile"],
    "Stakeholder": ["Dashboard", "Incidents", "Resources", "Hospitals", "Shelters", "Analytics", "Reports", "Settings", "Profile"],
}

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@400;500;600;700;800&display=swap');
:root{--bg:#080d1b;--panel:#10182b;--panel2:#141f35;--line:#24314a;--muted:#91a0ba;--text:#edf2ff;--purple:#9275ff;--cyan:#45c9e8}
html,body,[class*="css"]{font-family:'DM Sans',sans-serif;color:var(--text)}
.stApp{background:radial-gradient(ellipse at 75% 0%,#1b2040 0%,#0b1223 42%,#080d1b 100%)}
.block-container{padding-top:.75rem;padding-bottom:2rem;max-width:1600px}
/* Remove Streamlit's reserved top chrome so the product header is not pushed down or clipped. */
header[data-testid='stHeader']{display:flex!important;visibility:visible!important;background:transparent!important;height:2.5rem!important}
[data-testid='stToolbar'],#MainMenu,footer{visibility:hidden!important;height:0!important}
[data-testid='stAppViewContainer']>.main{padding-top:0!important}
button[kind='header']{visibility:visible!important}
/* Preserve the original Streamlit sidebar and keep its reopen control visible. */
header[data-testid="stHeader"]{display:flex!important;visibility:visible!important;opacity:1!important;z-index:999999!important}
header[data-testid="stHeader"] button,
[data-testid="collapsedControl"],
[data-testid="stSidebarCollapsedControl"],
[data-testid="stSidebarCollapseButton"],
[data-testid="stSidebarExpandButton"]{
    display:flex!important;visibility:visible!important;opacity:1!important;
    pointer-events:auto!important;z-index:1000000!important;color:#edf2ff!important;
}
[data-testid="collapsedControl"],
[data-testid="stSidebarCollapsedControl"]{
    position:fixed!important;top:3.1rem!important;left:.5rem!important;
    background:#17243b!important;border:1px solid #657de0!important;
    border-radius:9px!important;min-width:36px!important;min-height:36px!important;
}
[data-testid='stMainBlockContainer']{padding-top:.65rem!important}
section[data-testid="stSidebar"]{background:linear-gradient(180deg,#111a2d,#0b1221);border-right:1px solid #26324a}
section[data-testid="stSidebar"] .block-container{padding-top:1.5rem}
section[data-testid="stSidebar"] [data-testid="stRadio"] label{padding:8px 10px;border-radius:9px;font-weight:600}
section[data-testid="stSidebar"] [data-testid="stRadio"] label:hover{background:#1c2942}
section[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"]{gap:3px}
h1,h2,h3{font-family:'Manrope',sans-serif!important;letter-spacing:-.5px}
h1{font-size:1.8rem!important;font-weight:800!important}
h2{font-size:1.25rem!important;font-weight:750!important}
h3{font-size:1rem!important;font-weight:700!important}
p,.stCaption{color:var(--muted)}
div[data-testid="stMetric"]{background:linear-gradient(145deg,#17233b,#111a2d);border:1px solid #2a3955;padding:16px 18px;border-radius:15px;box-shadow:0 8px 22px #0002}
div[data-testid="stMetricLabel"]{color:#a9b8d2;font-weight:600}
div[data-testid="stMetricValue"]{color:#f5f7ff;font-family:'Manrope';font-weight:800}
div[data-testid="stForm"],div[data-testid="stExpander"],div[data-testid="stDataFrame"]{border-color:#2a3955!important}
.stButton>button,div[data-testid="stFormSubmitButton"] button{border-radius:10px!important;border:1px solid #657de0!important;background:linear-gradient(100deg,#7659e8,#4e7fe0)!important;color:#ffffff!important;font-weight:700!important;min-height:44px!important;opacity:1!important;filter:none!important}
div[data-testid="stButton"] button{opacity:1!important;filter:none!important;cursor:pointer!important;pointer-events:auto!important}
div[data-testid="stButton"] button:hover{border-color:#a99aff!important;box-shadow:0 0 0 2px #9275ff33!important;transform:translateY(-1px)}
.stTextInput input,.stTextArea textarea,.stSelectbox div[data-baseweb="select"]>div,.stNumberInput input{background:#111d32;color:#f4f6ff;border-color:#30415f;border-radius:9px}
div[data-testid="stAlert"]{border-radius:12px}
.rw-top{display:flex;justify-content:space-between;align-items:center;gap:16px;padding:12px 0 16px;border-bottom:1px solid #26334c;margin:0 0 18px}
.rw-top-left{display:flex;align-items:center;gap:12px}.rw-top-logo{width:38px;height:38px;border-radius:12px;display:grid;place-items:center;background:linear-gradient(140deg,#745ce0,#2c9fc3);font-size:1.15rem;box-shadow:0 5px 18px #6555d655}
.rw-top-brand{font:800 1.02rem Manrope;color:#f3f5ff;letter-spacing:.2px}.rw-top-brand span{color:#a995ff}.rw-top-sub{font-size:.66rem;color:#899bb9;margin-top:2px}.rw-top-right{display:flex;align-items:center;gap:9px;flex-wrap:wrap;justify-content:flex-end}
@media(max-width:760px){.rw-top{align-items:flex-start;flex-direction:column}.rw-top-right{justify-content:flex-start}.rw-command-head{flex-direction:column}.rw-head-right{justify-content:flex-start}}
.rw-brand{font-family:Manrope;font-weight:800;font-size:1.22rem;letter-spacing:-.5px}.rw-brand span{color:#9b83ff}
.rw-status{display:inline-flex;align-items:center;gap:8px;border:1px solid #285d54;background:#102b2a;color:#72e2b8;padding:7px 12px;border-radius:30px;font-size:.78rem;font-weight:700}
.rw-dot{width:7px;height:7px;border-radius:50%;background:#42d6a0;box-shadow:0 0 10px #42d6a0}
.rw-card{background:linear-gradient(145deg,#17233a,#10182a);border:1px solid #2a3955;border-radius:15px;padding:17px 18px;min-height:112px}
.rw-card-label{font-size:.78rem;color:#a7b5cd;font-weight:600}.rw-card-value{font-family:Manrope;font-size:1.8rem;font-weight:800;margin-top:8px;color:#f3f6ff}.rw-card-note{font-size:.72rem;color:#8192b0;margin-top:3px}
.rw-section{font-family:Manrope;font-size:1.05rem;font-weight:800;margin:8px 0 12px}
.rw-chip{display:inline-block;padding:4px 9px;border-radius:20px;background:#202d48;border:1px solid #344565;color:#bfcdf0;font-size:.72rem;margin:2px}
.rw-muted{color:#8fa0bd;font-size:.82rem}.rw-kicker{font-size:.72rem;letter-spacing:1.4px;color:#8d9db8;font-weight:800;text-transform:uppercase}
[data-testid="stTabs"] button{color:#aebbd2}.stProgress>div>div>div>div{background:#9275ff}
/* Command-centre visual system */
.rw-command-head{display:flex;justify-content:space-between;gap:18px;align-items:flex-start;padding:4px 0 20px;margin-bottom:14px;border-bottom:1px solid #283550}
.rw-eyebrow{font-size:.66rem;letter-spacing:1.7px;color:#9d8cff;font-weight:800;margin-bottom:7px}
.rw-command-title{font:800 1.8rem Manrope;color:#f4f5ff;letter-spacing:-.8px}
.rw-subtitle{color:#91a1bd;font-size:.82rem;margin-top:4px}
.rw-head-right{display:flex;align-items:center;gap:10px;flex-wrap:wrap;justify-content:flex-end}
.rw-alert-pill{font-size:.68rem;font-weight:800;color:#ff9caf;background:#3a1d32;border:1px solid #71334e;border-radius:30px;padding:8px 11px;white-space:nowrap}
.rw-alert-pill b{display:inline-block;width:7px;height:7px;border-radius:50%;background:#ff6688;margin-right:5px}
.rw-head-date,.rw-user-pill{font-size:.7rem;color:#b5c1d8;background:#141f34;border:1px solid #2b3a56;border-radius:25px;padding:8px 10px;white-space:nowrap}
.rw-section-heading{font:800 .95rem Manrope;color:#e9edfb;margin:17px 0 11px;display:flex;justify-content:space-between;align-items:center}
.rw-section-heading span{font:700 .58rem 'DM Sans';letter-spacing:1.2px;color:#7184a5}
.rw-metric{background:linear-gradient(145deg,#1b2942,#111a2d);border:1px solid #2b3a56;border-top:2px solid var(--accent);border-radius:13px;padding:13px 13px 12px;min-height:118px;box-shadow:0 9px 25px #0002}
.rw-metric-top{font-size:.68rem;color:#b5c3dc;font-weight:700;min-height:29px;display:flex;justify-content:space-between;gap:4px}
.rw-metric-value{font:800 1.55rem Manrope;color:#f6f7ff;margin-top:5px;white-space:nowrap}
.rw-metric-note{font-size:.62rem;color:#8192b0;margin-top:3px;line-height:1.35}
.rw-panel-title{font:800 .88rem Manrope;color:#e8edff;display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:12px}
.rw-panel-title small{font:700 .56rem 'DM Sans';letter-spacing:.8px;color:#7e91b2;text-align:right}
.rw-assistant-copy,.rw-system-summary{font-size:.76rem;color:#9eacc6;line-height:1.6;margin-bottom:10px}
.rw-inline-stats{display:flex;gap:7px;flex-wrap:wrap;margin-top:12px;font-size:.61rem;color:#8fa2c2}
.rw-inline-stats span{padding:5px 8px;background:#17253b;border:1px solid #2a3b59;border-radius:20px}
.rw-incident-row{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:10px 0;border-bottom:1px solid #26334c}
.rw-incident-row:last-child{border-bottom:0}.rw-incident-row b{font-size:.75rem;color:#e7edff}.rw-incident-row small{display:block;color:#8193b1;font-size:.64rem;margin-top:4px}
.rw-severity{font-size:.57rem;font-weight:800;padding:5px 8px;border-radius:20px;white-space:nowrap}.rw-severity.critical{background:#482338;color:#ff9bad}.rw-severity.moderate{background:#463722;color:#ffd18a}
.rw-empty-state{padding:16px;border-radius:10px;background:#123329;color:#8de0c0;font-size:.75rem}
.rw-map-preview{height:250px;border-radius:11px;position:relative;overflow:hidden;background:linear-gradient(135deg,#172f42,#1c3440 45%,#243a42);border:1px solid #344b59}
.rw-map-grid{position:absolute;inset:0;background-image:linear-gradient(#91b3b322 1px,transparent 1px),linear-gradient(90deg,#91b3b322 1px,transparent 1px);background-size:28px 28px;opacity:.55}
.rw-map-coast{position:absolute;right:-5%;top:-15%;height:135%;width:40%;background:#102b3c;border-left:3px solid #4b8290;transform:rotate(12deg);border-radius:45% 0 0 45%}
.rw-map-label{position:absolute;color:#c8dce0;font-size:.65rem;font-weight:800;letter-spacing:2px}.rw-map-chennai{top:32%;left:33%}
.rw-map-note{position:absolute;left:12px;bottom:43px;max-width:80%;background:#0c1725e8;border:1px solid #41566a;border-radius:8px;padding:9px 11px;color:#91a7bd;font-size:.63rem;line-height:1.5}.rw-map-note b{color:#f3c978}
.rw-map-legend{position:absolute;bottom:9px;left:12px;display:flex;gap:12px;color:#bdcbd9;font-size:.57rem}.rw-map-legend i{display:inline-block;width:6px;height:6px;border-radius:50%;margin-right:4px}
.rw-agent-line,.rw-stage,.rw-tool-row,.rw-eval-row{display:flex;align-items:center;gap:9px;padding:8px 0;border-bottom:1px solid #26334c}.rw-agent-line:last-child,.rw-stage:last-child,.rw-tool-row:last-child,.rw-eval-row:last-child{border-bottom:0}
.rw-agent-icon{color:#a68bff;font-size:1rem}.rw-agent-line div{flex:1}.rw-agent-line b{font-size:.72rem;color:#e6ecff;display:block}.rw-agent-line small{font-size:.61rem;color:#8294b2;display:block;margin-top:2px}.rw-not-connected{font-size:.54rem;font-weight:800;color:#e6bb75;background:#3a3020;border-radius:20px;padding:4px 7px;white-space:nowrap}
.rw-stage b{font-size:.65rem;color:#9d8aff}.rw-stage span{font-size:.67rem;color:#c6d0e4;flex:1}.rw-stage i{font-style:normal;font-size:.52rem;color:#7e91ad}
.rw-tool-row,.rw-eval-row{justify-content:space-between;font-size:.68rem;color:#c4cfe2}.rw-tool-row b{font-size:.54rem;color:#d8b77b}.rw-eval-row b{color:#899ab6;font-size:.85rem}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

for key, default in {"authenticated": False, "username": None, "role": None, "selected_page": "Dashboard"}.items():
    if key not in st.session_state: st.session_state[key] = default


def login_page():
    st.markdown("<div style='height:8vh'></div><div style='text-align:center'><div style='font-size:3rem'>🌊</div><div style='font:800 2.2rem Manrope;color:#a995ff'>RELIEFWEAVE AI</div><div style='color:#9baac4;letter-spacing:2px'>EMERGENCY RESPONSE COMMAND CENTER</div></div>", unsafe_allow_html=True)
    _, center, _ = st.columns([1, .85, 1])
    with center:
        st.markdown("<div style='height:25px'></div>", unsafe_allow_html=True)
        with st.container(border=True):
            st.subheader("Secure sign in")
            st.caption("Sign in with your ReliefWeave account. Access is controlled by your assigned role.")
            username = st.text_input("Username", placeholder="Enter username", key="login_username")
            password = st.text_input("Password", type="password", placeholder="Enter password", key="login_password")
            # Keep the submit control outside a Streamlit form: the button remains
            # clickable after typing and uses the latest widget values on rerun.
            submitted = st.button("Sign in to command center", type="primary", use_container_width=True, key="login_submit")
            if submitted:
                if not username.strip() or not password: st.error("Enter your username and password.")
                else:
                    try:
                        api.login(username.strip(), password); st.session_state.selected_page = "Dashboard"; st.rerun()
                    except APIError as error:
                        if error.status_code == 401:
                            st.error("Invalid username or password. Please check your credentials.")
                        elif error.status_code == 0:
                            st.error("Cannot reach the backend. Start FastAPI first, then try signing in again.")
                        else:
                            st.error(f"Sign-in failed ({error.status_code}): {error.message}")


def render_sidebar():
    with st.sidebar:
        st.markdown("<div style='font:800 1.25rem Manrope;color:#a995ff'>🌊 ReliefWeave</div><div style='font-size:.72rem;color:#8494b1;letter-spacing:1px'>COMMAND CENTER</div>", unsafe_allow_html=True)
        st.divider()
        st.markdown(f"**{st.session_state.username}**  <span class='rw-chip'>{st.session_state.role}</span>", unsafe_allow_html=True)
        pages = NAVIGATION.get(st.session_state.role, ["Dashboard"])
        if st.session_state.selected_page not in pages: st.session_state.selected_page = "Dashboard"
        selected = st.radio("WORKSPACE", pages, index=pages.index(st.session_state.selected_page), label_visibility="visible", key=f"navigation_radio_{st.session_state.role}")
        st.session_state.selected_page = selected
        st.divider()
        st.caption("SYSTEM STATUS")
        st.markdown("<span class='rw-chip'>● API session authenticated</span>", unsafe_allow_html=True)
        if st.button("↪  Sign out", use_container_width=True): api.clear_session(); st.rerun()
    return selected


def _compact_ai_answer(value, max_chars=2200):
    """Create a readable operational summary without repeating identical paragraphs."""
    if value is None:
        return "The coordination workflow did not return a final summary."
    if isinstance(value, (dict, list)):
        return "Structured findings were returned. Review the evidence details below."
    raw = str(value).replace("\\r\\n", "\\n").replace("\\r", "\\n").strip()
    paragraphs = [re.sub(r"\\s+", " ", p).strip() for p in re.split(r"\\n\\s*\\n", raw)]
    seen, unique = set(), []
    for paragraph in paragraphs:
        if not paragraph:
            continue
        key = re.sub(r"[^a-z0-9]+", "", paragraph.lower())
        if key not in seen:
            seen.add(key)
            unique.append(paragraph)
    answer = "\\n\\n".join(unique)
    if len(answer) > max_chars:
        answer = answer[:max_chars].rsplit(" ", 1)[0].rstrip() + "…"
    return answer or "The workflow completed without a readable summary. Review the evidence details below."


def render_ai_assistant():
    # A reliable in-page route back to the dashboard, even if the sidebar is collapsed.
    back_col, _ = st.columns([1, 5])
    with back_col:
        if st.button("← Back to Dashboard", key="ai_back_dashboard", use_container_width=True):
            st.session_state.pending_navigation = "Dashboard"
            st.rerun()

    st.markdown("<div class='rw-kicker'>INTELLIGENCE & COORDINATION</div>", unsafe_allow_html=True)
    st.title("AI Emergency Assistant")
    st.caption("Submit an emergency objective and review a concise, evidence-aware coordination result.")
    if "ai_chat_history" not in st.session_state:
        st.session_state.ai_chat_history = []
    if "last_coordination" not in st.session_state:
        st.session_state.last_coordination = None

    with st.container(border=True):
        st.markdown("**Suggested emergency objectives**")
        prompts = [
            "Assess a flood incident and identify affected people.",
            "Find available hospital beds and medical support.",
            "Review available shelters and relief resources.",
        ]
        pcols = st.columns(3)
        for i, prompt in enumerate(prompts):
            with pcols[i]:
                if st.button(prompt, key=f"ai_suggestion_{i}", use_container_width=True):
                    st.session_state.ai_pending_message = prompt
                    st.rerun()

    for message in st.session_state.ai_chat_history:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    pending = st.session_state.pop("ai_pending_message", None)
    user_prompt = st.chat_input("Describe the emergency objective…")
    if pending or user_prompt:
        prompt = (pending or user_prompt).strip()
        if not prompt:
            st.warning("Please enter an emergency objective.")
        else:
            st.session_state.ai_chat_history.append({"role": "user", "content": prompt})
            with st.chat_message("user"):
                st.markdown(prompt)
            with st.chat_message("assistant"):
                with st.spinner("Analysing objective and coordinating response…"):
                    try:
                        result = api.post("/emergency/coordinate", {"goal": prompt})
                        st.session_state.last_coordination = result
                        raw_answer = result.get("final_response")
                        answer = _compact_ai_answer(raw_answer)
                        st.markdown(answer)
                        if raw_answer and str(raw_answer) != answer:
                            with st.expander("View full technical response"):
                                st.markdown(str(raw_answer))
                        st.session_state.ai_chat_history.append({"role": "assistant", "content": answer})
                    except APIError as error:
                        answer = f"Coordination could not be completed ({error.status_code}): {error.message}"
                        st.error(answer)
                        st.session_state.ai_chat_history.append({"role": "assistant", "content": answer})
            st.rerun()

    result = st.session_state.get("last_coordination")
    if result:
        st.markdown("### Execution outcome")
        raw_status = str(result.get("goal_status", "not_assessed")).lower()
        status_labels = {
            "completed": "Completed",
            "partially_completed": "Partially completed",
            "not_completed": "Not completed",
            "not_assessed": "Not assessed",
            "unknown": "Not assessed",
        }
        status = status_labels.get(raw_status, raw_status.replace("_", " ").title())
        validation = str(result.get("validation_status", "not returned")).replace("_", " ").title()
        research = result.get("research_results") or []
        completed_count = sum(item.get("status") == "completed" for item in research)
        blocked_count = sum(item.get("status") in {"failed", "blocked"} for item in research)
        a, b, c = st.columns(3)
        a.metric("Goal status", status)
        b.metric("Evidence validation", validation)
        c.metric("Research tasks", f"{completed_count}/{len(research)} completed")

        if raw_status == "partially_completed":
            st.info("Some requested information was found, but one or more items could not be verified. Review the missing information before making an operational decision.")
        elif raw_status == "completed":
            st.success("The requested tasks were completed according to the available evidence.")
        elif raw_status in {"not_completed", "not_assessed"}:
            st.warning("The request could not be fully verified from the available evidence. Review the details before acting.")

        # Keep the coordinator-facing validation explanation visible by default.
        st.markdown("### Validation summary")
        validation_reason = result.get("validation_reason") or "No validation explanation was returned."
        st.info(validation_reason)

        # The consolidated analysis is the useful operational reading layer.
        analysis = result.get("analysis")
        if analysis and str(analysis).strip():
            st.markdown("### Operational assessment")
            st.markdown(str(analysis))
        else:
            st.caption("No separate operational assessment was returned by the Analysis Agent.")

        # Keep raw task payloads and source-level evidence available, but out of the default view.
        with st.expander("View detailed resource and agent evidence"):
            st.markdown("**Research results**")
            if research:
                st.json(research)
            else:
                st.caption("No research result records were returned.")
            blocked = result.get("blocked_results") or []
            if blocked:
                st.markdown("**Blocked tasks**")
                st.json(blocked)
            st.caption(f"Failed or blocked research tasks: {blocked_count}")

        with st.expander("Technical response checks"):
            checks = [
                ("User objective received", bool(result.get("goal"))),
                ("Goal status returned", bool(result.get("goal_status"))),
                ("Final summary returned", bool(result.get("final_response"))),
                ("Validation outcome returned", bool(result.get("validation_status"))),
                ("Analysis returned", bool(result.get("analysis"))),
                ("Research results returned", bool(result.get("research_results"))),
            ]
            for label, passed in checks:
                st.write(("✓ " if passed else "! ") + label)


def render_connected_status(page):
    info = {
        "Agent Monitor": ("AGENT EXECUTION / OBSERVABILITY", "Agent architecture and execution components in the repository. Live per-agent telemetry is not exposed by the current API.", ["Supervisor / planner", "Incident analysis", "Resource coordination", "Knowledge retrieval", "Response validation"]),
        "RAG Pipeline": ("RETRIEVAL OBSERVABILITY", "The pipeline view reflects the implemented project stages. Runtime timings and per-stage traces require a telemetry endpoint.", ["Query understanding", "Query decomposition / rewrite", "Hybrid retrieval · BM25 + FAISS", "Cross-encoder reranking", "Context distillation & citations", "Generation & validation"]),
        "Evaluations": ("QUALITY & EVALUATION", "Evaluation modules exist in the project. Live RAGAS scores are not exposed by an API endpoint yet.", ["Faithfulness", "Answer relevancy", "Context precision", "Context recall"]),
        "MCP Tools": ("MODEL CONTEXT PROTOCOL", "MCP implementation exists in the repository. Connection health and actual tool-call results are not available through the current API.", ["Knowledge search", "Resource lookup", "Hospital lookup"]),
        "Audit Logs": ("GOVERNANCE & TRACEABILITY", "The current backend does not expose an audit-log endpoint. This screen does not fabricate user actions or timestamps.", []),
        "Reports": ("OPERATIONAL REPORTING", "Export a snapshot of the operational registers currently returned by the API.", []),
        "Analytics": ("OPERATIONAL INSIGHTS", "Current totals are calculated from authenticated API records. Historical trends need a time-series endpoint.", []),
        "Settings": ("PLATFORM CONFIGURATION", "Runtime secrets and provider configuration remain server-side. This screen is read-only for the current release.", []),
        "Profile": ("ACCOUNT & ACCESS", "Authenticated account details returned by the backend.", []),
    }
    title, description, stages = info[page]
    st.markdown(f"<div class='rw-kicker'>{title}</div>", unsafe_allow_html=True)
    st.title(page)
    st.caption(description)

    if page == "Profile":
        user = st.session_state.get("user", {})
        a, b = st.columns([1, 2])
        with a:
            with st.container(border=True):
                st.markdown("<div style='font-size:2.4rem;text-align:center'>◉</div><div style='text-align:center;font:800 1rem Manrope'>" + str(user.get("username", "User")) + "</div><div style='text-align:center;color:#9c8bff;font-size:.7rem'>" + str(user.get("role", "—")) + "</div>", unsafe_allow_html=True)
        with b:
            with st.container(border=True):
                st.write("**Username**", user.get("username", "—"))
                st.write("**Assigned role**", user.get("role", "—"))
                st.write("**Hospital assignment**", user.get("hospital_id") or "Not assigned")
                st.caption("Permissions are enforced by the FastAPI backend.")
    elif page == "Analytics":
        try:
            incidents=api.get('/incidents') or []; resources=api.get('/resources') or []; shelters=api.get('/shelters') or []; summary=api.get('/hospitals/summary') or {}
            active=[x for x in incidents if str(x.get('status','')).upper() not in ('RESOLVED','CLOSED')]
            affected=sum(int(x.get('affected_people') or 0) for x in incidents)
            a,b,c,d=st.columns(4)
            a.metric("Active incidents",len(active)); b.metric("People affected",f"{affected:,}"); c.metric("Available beds",summary.get('available_beds',0)); d.metric("Resource records",len(resources))
            l,r=st.columns(2)
            with l, st.container(border=True):
                st.markdown("**Incident severity distribution**")
                counts={k:sum(str(x.get('severity','')).upper()==k for x in incidents) for k in ['CRITICAL','HIGH','MEDIUM','LOW']}
                if sum(counts.values()): st.bar_chart(counts)
                else: st.info("No incident severity data available.")
            with r, st.container(border=True):
                st.markdown("**Shelter occupancy**")
                occupancy=[{"Shelter":x.get('shelter_name','Shelter'),"Occupied":int(x.get('occupied_count') or 0),"Capacity":int(x.get('capacity') or 0)} for x in shelters]
                if occupancy: st.dataframe(occupancy,use_container_width=True,hide_index=True)
                else: st.info("No shelter records available.")
            st.caption("These are current snapshots, not historical trends.")
        except APIError as e: st.error(e.message)
    elif page == "Reports":
        try:
            inc=api.get('/incidents') or []; res=api.get('/resources') or []; hos=api.get('/hospitals') or []; sh=api.get('/shelters') or []
            snapshot=[{"Register":"Incidents","Records":len(inc)},{"Register":"Resources","Records":len(res)},{"Register":"Hospitals","Records":len(hos)},{"Register":"Shelters","Records":len(sh)}]
            st.markdown("### Operational snapshot")
            st.dataframe(snapshot,use_container_width=True,hide_index=True)
            csv="Register,Records\n"+"\n".join(f"{x['Register']},{x['Records']}" for x in snapshot)
            st.download_button("↓  Download operational snapshot (CSV)",csv,"reliefweave_operational_snapshot.csv","text/csv",type="primary")
        except APIError as e: st.error(e.message)
    elif page == "Agent Monitor":
        st.markdown("### Agent execution architecture")
        cols=st.columns(2)
        descriptions=[("Supervisor / Planner","Analyses the goal and plans required work."),("Incident Analyst","Interprets incident context and severity."),("Resource Coordinator","Checks resource and facility availability."),("RAG Researcher","Retrieves supporting knowledge and evidence."),("Response Validator","Checks response support and completion.")]
        for i,(name,desc) in enumerate(descriptions):
            with cols[i%2], st.container(border=True):
                st.markdown(f"**✧ {name}**")
                st.caption(desc)
                st.markdown("<span class='rw-chip'>IMPLEMENTED COMPONENT</span> <span class='rw-chip'>LIVE TRACE NOT EXPOSED</span>",unsafe_allow_html=True)
        st.info("Agent run IDs, token usage, latency and per-agent success/failure require a backend telemetry endpoint. No execution status is inferred here.")
    elif page == "RAG Pipeline":
        st.markdown("### Retrieval and generation flow")
        for i,stage in enumerate(stages,1):
            st.markdown(f"<div class='rw-stage' style='padding:13px 10px;background:#121e32;border:1px solid #293956;border-radius:9px;margin:7px 0'><b>{i:02}</b><span>{stage}</span><i>PROJECT STAGE</i></div>",unsafe_allow_html=True)
        st.info("Live retrieved chunk counts, reranker scores, citation coverage and stage timings will appear when workflow traces are exposed by the backend.")
    elif page == "Evaluations":
        st.markdown("### RAG quality scorecard")
        cols=st.columns(4)
        for col,metric in zip(cols,stages):
            with col, st.container(border=True):
                st.markdown(f"**{metric}**")
                st.markdown("<div style='font:800 1.8rem Manrope;color:#aebbd2'>—</div><span class='rw-chip'>NO LIVE SCORE</span>",unsafe_allow_html=True)
        st.info("RAGAS evaluation runs and their datasets are not currently served by a backend endpoint. Scores are intentionally left blank.")
    elif page == "MCP Tools":
        st.markdown("### MCP tool catalogue")
        for tool,desc in [("Knowledge search","Search the ReliefWeave knowledge corpus."),("Resource lookup","Retrieve operational resource records."),("Hospital lookup","Retrieve hospital and bed availability records.")]:
            with st.container(border=True):
                l,r=st.columns([3,1])
                with l: st.markdown(f"**◇ {tool}**"); st.caption(desc)
                with r: st.markdown("<span class='rw-chip'>HEALTH UNKNOWN</span>",unsafe_allow_html=True)
        st.info("MCP server ping, registered tool schema and invocation history are not yet exposed to this UI.")
    elif page == "Audit Logs":
        with st.container(border=True):
            st.markdown("**Audit event stream unavailable**")
            st.caption("The backend currently has no audit-log read endpoint. This page will display authenticated event records after that API is implemented.")
    elif page == "Settings":
        with st.container(border=True):
            st.markdown("**API connection**")
            st.write("Backend URL", api.api_base_url())
            st.write("Session", "Authenticated" if st.session_state.get("access_token") else "Not authenticated")
            st.write("Role", st.session_state.get("role", "—"))
        st.warning("Provider keys, JWT secrets and database credentials are server-side settings and are not editable from the browser.")
    else:
        with st.container(border=True):
            st.markdown("**System integration status**")
            st.write(description)
            for stage in stages: st.markdown(f"<span class='rw-chip'>{stage}</span>",unsafe_allow_html=True)
            st.caption("This panel intentionally does not invent live statuses, timings, scores or execution traces.")


def render_page(page):
    role=st.session_state.role
    if page=="Dashboard": render_dashboard(st.session_state.username,role)
    elif page=="Hospitals": render_hospitals(role)
    elif page in ("Incidents","Resources","Shelters"): render_data_module(page,role)
    elif page=="AI Assistant": render_ai_assistant()
    else: render_connected_status(page)


def main():
    if not st.session_state.get("authenticated") or not st.session_state.get("access_token"):
        login_page(); return

    # Apply requested navigation before render_sidebar creates its keyed radio.
    pending_page = st.session_state.pop("pending_navigation", None)
    if pending_page:
        role = st.session_state.get("role", "Coordinator")
        allowed_pages = NAVIGATION.get(role, ["Dashboard"])
        if pending_page in allowed_pages:
            st.session_state.selected_page = pending_page
            # Safe here: the radio widget has not been instantiated this rerun.
            st.session_state[f"navigation_radio_{role}"] = pending_page

    try: api.current_user()
    except APIError as error:
        api.clear_session(); st.warning(error.message); st.rerun(); return
    page=render_sidebar()
    st.markdown("<div class='rw-top'><div class='rw-top-left'><div class='rw-top-logo'>🌊</div><div><div class='rw-top-brand'>RELIEFWEAVE <span>AI</span></div><div class='rw-top-sub'>EMERGENCY RESPONSE COMMAND CENTER</div></div></div><div class='rw-top-right'><span class='rw-alert-pill'><b></b> ACTIVE DISASTER · FLOOD / CHENNAI</span><span class='rw-head-date'>" + __import__('datetime').datetime.now().strftime('%d %b %Y · %I:%M %p') + "</span><span class='rw-user-pill'>◉ " + str(st.session_state.username) + " · " + str(st.session_state.role) + "</span><span class='rw-status'><span class='rw-dot'></span> SESSION ACTIVE</span></div></div>",unsafe_allow_html=True)
    render_page(page)

if __name__=="__main__": main()
