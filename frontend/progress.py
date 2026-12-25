import streamlit as st

STEP_ORDER = ["load_and_profile_data", "planner", "human_approval", "data_scientist",
              "auditor", "finalize_report", "followup"]

NODE_INFO = {                                                    # words shown to the user for each step
    "load_and_profile_data": {
        "icon": "📂", "title": "Read the data",
        "doing": "Reading your CSV and measuring it",
        "details": "Opens your file and builds a summary: how many rows and columns there are, the type of each column, "
                   "how many values are missing, and a few sample values. The AI agents work from this summary, "
                   "not from your whole file.",
        "makes": "A data summary",
    },
    "planner": {
        "icon": "🧭", "title": "Planner",
        "doing": "Planning the analysis",
        "details": "Reads the summary and your goal, then writes a short step-by-step plan: how to clean the data, "
                   "whether a prediction model is needed, which column to predict, which columns must stay out of the "
                   "model, and which charts to draw. It writes a new plan if you ask for changes, or if the Auditor "
                   "finds that the plan itself was the problem.",
        "makes": "A plan",
    },
    "human_approval": {
        "icon": "🙋", "title": "You approve",
        "doing": "Waiting for your decision",
        "details": "The run pauses here. Nothing is executed until you approve the plan or describe what to change.",
        "makes": "Your approval or feedback",
    },
    "data_scientist": {
        "icon": "🧪", "title": "Data Scientist",
        "doing": "Writing and running the analysis code",
        "details": "Gemini writes a Python script that follows the plan. The script runs in a temporary folder with a "
                   "time limit. If it crashes, the error goes back to Gemini and it tries again, up to 3 attempts. "
                   "The script cleans the data, draws the charts and, if the plan needs one, trains a model and "
                   "prints its scores.",
        "makes": "A cleaning log, charts, cleaned data and model scores",
    },
    "auditor": {
        "icon": "🔍", "title": "Auditor",
        "doing": "Reviewing the work",
        "details": "A separate reviewer checks the results for overfitting, data leakage, over-aggressive cleaning, "
                   "claims the numbers do not support, and samples that are too small. If it finds problems, it sends "
                   "the work back to the code or to the plan. There are at most 3 review rounds.",
        "makes": "A verdict: approved, or a list of complaints",
    },
    "finalize_report": {
        "icon": "📝", "title": "Report Writer",
        "doing": "Writing your report",
        "details": "Turns the checked results into a plain-English report. Every number in it must come from the "
                   "code's printed output. If the Auditor still had unresolved issues, a warning is added at the top.",
        "makes": "The final report",
    },
    "followup": {
        "icon": "💬", "title": "Follow-up Assistant",
        "doing": "Answering your question",
        "details": "After the report, you can ask questions. This step answers only from the saved analysis and your "
                   "earlier questions. It does not re-run anything, so questions that need new work need a new analysis.",
        "makes": "An answer",
    },
}

DIAGRAM_NODES = {                                                # key -> (title, subtitle) drawn inside each box
    "START": ("Start", ""),
    "load_and_profile_data": ("Read the data", "summarises your CSV"),
    "planner": ("Planner", "writes the plan"),
    "human_approval": ("You approve", "approve or give feedback"),
    "data_scientist": ("Data Scientist", "writes and runs the code"),
    "auditor": ("Auditor", "checks the work"),
    "finalize_report": ("Report Writer", "explains the results"),
    "followup": ("Follow-up Assistant", "answers your questions"),
    "END": ("Finish", ""),
}

EDGES = [                                                        # (from, to, label, is_back_arrow)
    ("START", "load_and_profile_data", "new analysis", False),
    ("load_and_profile_data", "planner", "", False),
    ("planner", "human_approval", "plan ready", False),
    ("human_approval", "planner", "changes requested", True),
    ("human_approval", "data_scientist", "approved", False),
    ("data_scientist", "auditor", "code ran", False),
    ("data_scientist", "END", "every attempt crashed", False),
    ("auditor", "data_scientist", "fix the code", True),
    ("auditor", "planner", "plan was the problem", True),
    ("auditor", "finalize_report", "approved, or 3 rounds used", False),
    ("finalize_report", "END", "", False),
    ("START", "followup", "follow-up question", False),
    ("followup", "END", "", True),
]


def new_progress():                                              # a blank tracker for one analysis
    return {"visits": {}, "traveled": [], "active": None, "log": [], "started": None}


def _node_line(key, count, is_active):
    title, sub = DIAGRAM_NODES[key]
    label = title if count < 2 else f"{title}  (x{count})"
    if sub:
        label += "\\n" + sub                                     # a DOT line break
    if is_active:
        colors = 'fillcolor="#F59E0B", fontcolor="#111827", color="#B45309", penwidth=3'
    elif count > 0:
        colors = 'fillcolor="#166534", fontcolor="#ECFDF5", color="#22C55E", penwidth=1.5'
    else:
        colors = 'fillcolor="#374151", fontcolor="#D1D5DB", color="#6B7280", penwidth=1'
    oval = key in ("START", "END")
    shape = "oval" if oval else "box"
    style = "filled" if oval else "rounded,filled"
    return f'{key} [label="{label}", shape={shape}, style="{style}", {colors}];'


def _edge_line(src, dst, label, back, traveled, last):
    if (src, dst) == last:                                       # the arrow just traced
        style = 'color="#EF4444", fontcolor="#EF4444", penwidth=4, arrowsize=1.3'
    elif (src, dst) in traveled:                                 # arrows traced earlier
        style = 'color="#22C55E", fontcolor="#22C55E", penwidth=2.5'
    else:                                                        # arrows not used (yet)
        style = 'color="#6B7280", style=dashed, penwidth=1.2'
    extra = ", constraint=false" if back else ""
    return f'{src} -> {dst} [label="{label}", {style}{extra}];'


def build_dot(progress):                                         # the whole diagram as Graphviz text
    visits = progress["visits"]
    active = progress["active"]
    traveled = [tuple(e) for e in progress["traveled"]]
    last = traveled[-1] if traveled else None
    out = [
        "digraph G {",
        '  rankdir=TB; bgcolor="transparent"; pad=0.2; nodesep=0.45; ranksep=0.6; size="7,12";',
        '  node [fontname="Helvetica", fontsize=12, margin="0.2,0.12"];',
        '  edge [fontname="Helvetica", fontsize=10, fontcolor="#9CA3AF"];',
    ]
    for key in DIAGRAM_NODES:
        out.append("  " + _node_line(key, visits.get(key, 0), key == active))
    out.append("  { rank=same; load_and_profile_data; followup; }")
    for src, dst, label, back in EDGES:
        out.append("  " + _edge_line(src, dst, label, back, traveled, last))
    out.append("}")
    return "\n".join(out)


def draw_diagram(slot, progress):                                # draw (or redraw) the diagram inside a placeholder
    slot.graphviz_chart(build_dot(progress))


def show_legend():
    st.caption("🟩 finished   🟧 running now   ⬜ not reached yet   🟥 red arrow = the step just taken")


def show_step_guide():
    with st.expander("What does each step do?"):
        for key in STEP_ORDER:
            info = NODE_INFO[key]
            st.markdown(f"**{info['icon']} {info['title']}**  \n{info['details']}  \n*Produces:* {info['makes']}")