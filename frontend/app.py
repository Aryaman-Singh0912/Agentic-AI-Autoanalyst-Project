import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # project root, so "backend" can be imported

import streamlit as st

from frontend import screens

st.set_page_config(page_title="AutoAnalyst", page_icon="📊", layout="wide")


@st.cache_resource                                               # build the graph ONCE, so its MemorySaver survives reruns
def get_graph():
    from backend.graph import graph
    return graph


def init_state():
    defaults = {"stage": "input", "thread_id": None, "result": None, "plan_round": 0}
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

if stage == "input":
    screens.show_input_screen(graph)
elif stage == "approval":
    screens.show_approval_screen(graph)
else:
    st.success("Analysis finished. (The results page comes in the next commit.)")