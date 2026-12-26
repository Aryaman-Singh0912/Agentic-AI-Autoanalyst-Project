import html

import streamlit as st
import streamlit.components.v1 as components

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

TIPS = {key: f"{info['title']}: {info['details']}" for key, info in NODE_INFO.items()}
TIPS["START"] = "Where a new analysis begins."
TIPS["END"] = "The analysis is finished."


W, H = 810, 1045                                                 # size of the drawing
BOX_H = 76
FONT = "Arial, Helvetica, sans-serif"

NODES = {                                                        # key: (title, subtitle, centre x, centre y, width, shape)
    "START": ("Start", "", 280, 35, 100, "oval"),
    "load_and_profile_data": ("Read the data", "summarises your CSV", 280, 155, 250, "box"),
    "planner": ("Planner", "writes the plan", 280, 295, 250, "box"),
    "human_approval": ("You approve", "approve or give feedback", 280, 435, 250, "box"),
    "data_scientist": ("Data Scientist", "writes and runs the code", 280, 585, 250, "box"),
    "auditor": ("Auditor", "checks the work", 280, 735, 250, "box"),
    "finalize_report": ("Report Writer", "explains the results", 280, 880, 250, "box"),
    "followup": ("Follow-up", "answers questions", 690, 155, 190, "box"),
    "END": ("Finish", "", 280, 1000, 110, "oval"),
}

EDGES = [                                                        # (from, to, points, label, label x, label y, label rotated)
    ("START", "load_and_profile_data", [(280, 59), (280, 117)], "new analysis", 292, 93, False),
    ("load_and_profile_data", "planner", [(280, 193), (280, 257)], "", 0, 0, False),
    ("planner", "human_approval", [(280, 333), (280, 397)], "plan ready", 292, 372, False),
    ("human_approval", "planner", [(155, 435), (105, 435), (105, 308), (155, 308)], "changes requested", 95, 380, True),
    ("human_approval", "data_scientist", [(280, 473), (280, 547)], "approved", 292, 517, False),
    ("data_scientist", "auditor", [(280, 623), (280, 697)], "code ran", 292, 667, False),
    ("data_scientist", "END", [(405, 585), (545, 585), (545, 990), (335, 990)], "every attempt crashed", 537, 788, True),
    ("auditor", "data_scientist", [(155, 725), (105, 725), (105, 585), (155, 585)], "fix the code", 95, 655, True),
    ("auditor", "planner", [(155, 747), (40, 747), (40, 282), (155, 282)], "plan was the problem", 30, 515, True),
    ("auditor", "finalize_report", [(280, 773), (280, 842)], "approved or 3 rounds", 292, 815, False),
    ("finalize_report", "END", [(280, 918), (280, 976)], "", 0, 0, False),
    ("START", "followup", [(330, 35), (690, 35), (690, 117)], "follow-up question", 400, 27, False),
    ("followup", "END", [(690, 193), (690, 1010), (335, 1010)], "", 0, 0, False),
]

STYLE = {                                                        # state -> (colour, width, dash, arrow marker, css class)
    "last": ("#EF4444", 4, "", "ah-red", "last"),
    "done": ("#22C55E", 2.5, "", "ah-green", "done"),
    "idle": ("#6B7280", 1.6, ' stroke-dasharray="6 5"', "ah-gray", "idle"),
}

DEFS = (
    "<defs>"
    + "".join(
        f'<marker id="{mid}" viewBox="0 0 12 12" refX="11" refY="6" markerWidth="12" markerHeight="12" '
        f'markerUnits="userSpaceOnUse" orient="auto"><path d="M0,1 L11,6 L0,11 z" fill="{col}"/></marker>'
        for mid, col in (("ah-gray", "#6B7280"), ("ah-green", "#22C55E"), ("ah-red", "#EF4444"))
    )
    + "</defs>"
)

CSS = (
    "html,body{margin:0;background:transparent;overflow:hidden;}"
    "svg{width:100%;max-width:810px;height:auto;display:block;margin:0 auto;}"
    ".node{cursor:help;}"
    ".node:hover rect,.node:hover ellipse{filter:brightness(1.3);}"
    ".node.active rect,.node.active ellipse{animation:pulse 1.3s ease-in-out infinite;"
    "filter:drop-shadow(0 0 7px rgba(245,158,11,.9));}"
    "@keyframes pulse{0%,100%{stroke-width:3;}50%{stroke-width:8;}}"
    ".edge.last{stroke-dasharray:12 7;animation:flow .7s linear infinite;}"
    "@keyframes flow{to{stroke-dashoffset:-19;}}"
)


def new_progress():                                              # a blank tracker for one analysis
    return {"visits": {}, "traveled": [], "active": None, "log": [], "started": None}

def _node_svg(key, count, is_active):
    title, sub, cx, cy, width, shape = NODES[key]
    if is_active:
        fill, stroke, sw, tc = "#F59E0B", "#B45309", 3, "#111827"
    elif count > 0:
        fill, stroke, sw, tc = "#166534", "#22C55E", 1.5, "#ECFDF5"
    else:
        fill, stroke, sw, tc = "#374151", "#6B7280", 1, "#D1D5DB"
    label = title if count < 2 else f"{title} (x{count})"
    if shape == "oval":
        body = (f'<ellipse cx="{cx}" cy="{cy}" rx="{width / 2}" ry="24" fill="{fill}" '
                f'stroke="{stroke}" stroke-width="{sw}"/>')
    else:
        body = (f'<rect x="{cx - width / 2}" y="{cy - BOX_H / 2}" width="{width}" height="{BOX_H}" rx="12" '
                f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')
    if sub:
        text = (f'<text x="{cx}" y="{cy - 4}" text-anchor="middle" font-family="{FONT}" font-size="22" '
                f'font-weight="700" fill="{tc}">{html.escape(label)}</text>'
                f'<text x="{cx}" y="{cy + 18}" text-anchor="middle" font-family="{FONT}" font-size="17" '
                f'fill="{tc}">{html.escape(sub)}</text>')
    else:
        text = (f'<text x="{cx}" y="{cy + 8}" text-anchor="middle" font-family="{FONT}" font-size="22" '
                f'font-weight="700" fill="{tc}">{html.escape(label)}</text>')
    css_class = "node active" if is_active else "node"
    return f'<g class="{css_class}"><title>{html.escape(TIPS.get(key, ""))}</title>{body}{text}</g>'


def _edge_svg(edge, state):
    src, dst, pts, label, lx, ly, rotated = edge
    color, width, dash, marker, cls = STYLE[state]
    points = " ".join(f"{x},{y}" for x, y in pts)
    parts = [f'<polyline class="edge {cls}" points="{points}" fill="none" stroke="{color}" '
             f'stroke-width="{width}"{dash} stroke-linejoin="round" marker-end="url(#{marker})"/>']
    if label:
        label_color = "#9CA3AF" if state == "idle" else color
        transform = f' transform="rotate(-90 {lx} {ly})"' if rotated else ""
        anchor = "middle" if rotated else "start"
        parts.append(f'<text x="{lx}" y="{ly}" text-anchor="{anchor}" font-family="{FONT}" font-size="20" '
                     f'fill="{label_color}"{transform}>{html.escape(label)}</text>')
    if state == "last":                                          # a dot travelling along the arrow just taken
        d = "M" + " L".join(f"{x},{y}" for x, y in pts)
        parts.append(f'<circle r="7" fill="#EF4444"><animateMotion dur="1.4s" repeatCount="indefinite" path="{d}"/></circle>')
    return "".join(parts)

def build_svg(progress):
    visits = progress["visits"]
    active = progress["active"]
    traveled = [tuple(e) for e in progress["traveled"]]
    last = traveled[-1] if traveled else None
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}">', DEFS]
    for edge in EDGES:                                           # arrows first, so the boxes sit on top of them
        pair = (edge[0], edge[1])
        state = "last" if pair == last else ("done" if pair in traveled else "idle")
        parts.append(_edge_svg(edge, state))
    for key in NODES:
        parts.append(_node_svg(key, visits.get(key, 0), key == active))
    parts.append("</svg>")
    return "".join(parts)


def build_page(progress):
    return ("<!DOCTYPE html><html><head><meta charset='utf-8'><style>" + CSS + "</style></head><body>"
            + build_svg(progress) + "</body></html>")


def draw_diagram(slot, progress):                                # draw (or redraw) the diagram inside a placeholder
    with slot.container():
        st.iframe(build_page(progress), height=950)


def show_legend():
    st.caption("🟩 finished   🟧 running now   ⬜ not reached yet   🟥 red arrow = the step just taken.  "
               "Hover over a box to see what it does.")


def show_step_guide():
    with st.expander("What does each step do?"):
        for key in STEP_ORDER:
            info = NODE_INFO[key]
            st.markdown(f"**{info['icon']} {info['title']}**  \n{info['details']}  \n*Produces:* {info['makes']}")