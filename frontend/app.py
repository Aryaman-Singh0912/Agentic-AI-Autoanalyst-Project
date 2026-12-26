import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # project root, so "backend" can be imported

import streamlit as st

from frontend import screens, report_view, progress, live_run

st.set_page_config(page_title="AutoAnalyst", page_icon="📊", layout="wide")
st.markdown("""
<style>
.stMarkdown p,
.stMarkdown li,
.stMarkdown li p,
[data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li,
[data-testid="stMarkdownContainer"] li p {
    font-size: 1.15rem !important;
    line-height: 1.55 !important;
}
[data-testid="stCaptionContainer"],
[data-testid="stCaptionContainer"] p {
    font-size: 1rem !important;
}
.stButton button p,
.stDownloadButton button p {
    font-size: 1.05rem !important;
    white-space: normal !important;
}
[data-testid="stChatInput"] textarea {
    font-size: 1.1rem !important;
}
[data-testid="stSidebar"] {
    width: 230px !important;
    min-width: 230px !important;
    max-width: 230px !important;
}
[data-testid="stSidebar"] > div:first-child {
    width: 230px !important;
}
[data-stale="true"],
.stale-element {
    opacity: 1 !important;
    transition: none !important;
}
</style>
""", unsafe_allow_html=True)


@st.cache_resource                                               # build the graph ONCE, so its MemorySaver survives reruns
def get_graph():
    from backend.graph import graph
    return graph


def init_state():
    defaults = {"stage": "input", "thread_id": None, "result": None, "plan_round": 0,
                "progress": progress.new_progress(), "pending_run": None}
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def reset():
    for key in list(st.session_state.keys()):
        del st.session_state[key]


init_state()

with st.sidebar:
    st.title("📊 AutoAnalyst")
    st.caption("Upload a CSV, state your goal, approve the plan, get a report.")
    if st.button("New analysis"):
        reset()
        st.rerun()

st.title("AutoAnalyst")
graph = get_graph()
stage = st.session_state.stage
pending = st.session_state.pending_run

left, right = st.columns([1, 1], gap="large")

with right:
    st.markdown("#### How AutoAnalyst works")
    progress.show_legend()
    diagram_slot = st.empty()
    progress.draw_diagram(diagram_slot, st.session_state.progress)
    progress.show_step_guide()

with left:
    if pending and pending["mode"] == "followup":                # keep the report on screen while the question runs
        if report_view.show_results_screen():
            report_view.show_followup_history()
        live_run.run_pending(graph, diagram_slot)
    elif pending:
        live_run.run_pending(graph, diagram_slot)
    elif stage == "input":
        screens.show_input_screen(graph)
    elif stage == "approval":
        screens.show_approval_screen(graph)
    else:
        if report_view.show_results_screen():
            report_view.show_followup_history()

result = st.session_state.result
if stage == "done" and not st.session_state.pending_run and result is not None and result.get("final_report"):
    report_view.handle_followup_input(graph)                     # the chat box must sit outside the columns