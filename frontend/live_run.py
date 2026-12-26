import time

import streamlit as st
from langgraph.graph import END
from langgraph.types import Command

from backend.graph import route_after_approval, route_after_audit, route_after_data_scientist
from frontend import helpers, progress


def _fmt(seconds):                                               # 75 -> "1m 15s"
    seconds = int(seconds)
    if seconds >= 60:
        return f"{seconds // 60}m {seconds % 60}s"
    return f"{seconds}s"


def _safe_route(fn, merged, fallback):                           # call a router; use the fallback if data is missing
    try:
        target = fn(merged)
    except Exception:
        return fallback
    return "END" if target == END else target


def next_node(node, merged):                                     # which step the graph moves to after `node`
    if node == "load_and_profile_data":
        return "planner"
    if node == "planner":
        return "human_approval"
    if node == "human_approval":
        return _safe_route(route_after_approval, merged, "data_scientist")
    if node == "data_scientist":
        return _safe_route(route_after_data_scientist, merged, "auditor")
    if node == "auditor":
        return _safe_route(route_after_audit, merged, "finalize_report")
    return "END"


def summarize(node, update):                                     # one plain sentence about what a step just produced
    update = update or {}
    if node == "load_and_profile_data":
        p = update.get("dataset_profile", {}) or {}
        rows = p.get("num_rows")
        cols = p.get("num_columns") or len(p.get("columns", []) or [])
        parts = []
        if rows is not None:
            parts.append(f"{rows} rows")
        if cols:
            parts.append(f"{cols} columns")
        return "Read the file: " + " and ".join(parts) + "." if parts else "Read and summarised the file."
    if node == "planner":
        plan = update.get("plan", {}) or {}
        n = len(plan.get("steps", []))
        if plan.get("uses_model"):
            return f"Wrote a {n}-step plan with a prediction model (column to predict: {plan.get('target_column')})."
        return f"Wrote a {n}-step plan with no prediction model."
    if node == "human_approval":
        fb = update.get("human_feedback", "")
        return "You approved the plan." if not fb else f"You asked for changes: \u201c{fb[:150]}\u201d"
    if node == "data_scientist":
        history = update.get("code_history", []) or []
        last = history[-1] if history else {}
        status = "ran fine" if last.get("success") else "crashed"
        text = (f"Script {status}. {len(update.get('charts', []) or [])} charts, "
                f"{len(update.get('cleaning_log', []) or [])} cleaning steps.")
        mr = update.get("model_results") or {}
        if mr:
            text += f" Model scores: train {mr.get('train_score')}, test {mr.get('test_score')}."
        return text
    if node == "auditor":
        verdicts = update.get("audit_verdicts", []) or []
        if not verdicts:
            return "Reviewed the work."
        v = verdicts[-1]
        if v.get("approved"):
            return f"Review round {len(verdicts)}: approved."
        where = "the plan" if v.get("fix_by") == "planner" else "the code"
        complaints = v.get("complaints", []) or []
        first = f" {complaints[0]}" if complaints else ""
        return f"Round {len(verdicts)}: sent back. Problem is in {where}.{first}"
    if node == "finalize_report":
        report = update.get("final_report", "") or ""
        warn = " It carries a warning about unresolved issues." if report.startswith("> **Warning") else ""
        return f"Report written ({len(report)} characters).{warn}"
    if node == "followup":
        pairs = update.get("conversation_memory", []) or []
        question = pairs[-1]["question"] if pairs else ""
        return f"Answered your question: \u201c{question[:120]}\u201d"
    return "Done."


BAR_STEPS = ["load_and_profile_data", "planner", "human_approval",
             "data_scientist", "auditor", "finalize_report"]

SHORT = {                                                        # one-line description per step
    "load_and_profile_data": "Reading your file.",
    "planner": "Writing the plan.",
    "human_approval": "Waiting for your approval.",
    "data_scientist": "Writing and running the code. This is the slowest step.",
    "auditor": "Checking the work for mistakes.",
    "finalize_report": "Writing your report.",
    "followup": "Answering your question.",
}


def _clock_html(step_seconds, run_seconds):                      # a clock that ticks in the browser
    return f"""
    <div style="font-family:Arial,sans-serif;color:#E5E7EB;font-size:20px;">
      ⏱ This step: <b id="s"></b> &nbsp;·&nbsp; Whole run: <b id="r"></b>
    </div>
    <script>
      var t0 = Date.now();
      var s0 = {int(step_seconds)}, r0 = {int(run_seconds)};
      function f(x) {{ var m = Math.floor(x / 60); return m > 0 ? m + "m " + (x % 60) + "s" : x + "s"; }}
      function tick() {{
        var d = Math.floor((Date.now() - t0) / 1000);
        document.getElementById("s").textContent = f(s0 + d);
        document.getElementById("r").textContent = f(r0 + d);
      }}
      tick(); setInterval(tick, 1000);
    </script>"""


def _row(entry):                                                 # one finished step, two short lines
    info = progress.NODE_INFO.get(entry["node"], {"icon": "•", "title": entry["node"]})
    st.markdown(f"✅ **{info['title']}** · {_fmt(entry['seconds'])}")
    st.caption(entry["summary"])


def _render_panel(now_slot, log_slot, prog):
    active = prog["active"]
    now = time.time()
    with now_slot.container():
        if active in progress.NODE_INFO:
            info = progress.NODE_INFO[active]
            st.markdown(f"### {info['icon']} {info['doing']}")
            if active in BAR_STEPS:
                position = BAR_STEPS.index(active)
                st.progress(position / len(BAR_STEPS), text=f"Step {position + 1} of {len(BAR_STEPS)}")
            st.caption(SHORT.get(active, ""))
            st.iframe(_clock_html(now - prog["step_started"], now - prog["run_started"]), height=45)
            with st.expander("What is this step doing?"):
                st.write(info["details"])
        else:
            st.markdown(f"### ✅ All done in {_fmt(now - prog['run_started'])}")
    with log_slot.container():
        if prog["log"]:
            st.markdown("#### Steps finished")
            entries = list(reversed(prog["log"]))
            for entry in entries[:2]:
                _row(entry)
            if len(entries) > 2:
                with st.expander(f"Earlier steps ({len(entries) - 2})"):
                    for entry in entries[2:]:
                        _row(entry)


def _stream(graph, graph_input, config, prog, now_slot, log_slot, diagram_slot):
    try:
        merged = dict(graph.get_state(config).values)            # what the graph already knows (empty for a new run)
    except Exception:
        merged = {}
    interrupts = None
    last_values = None
    for mode, chunk in graph.stream(graph_input, config, stream_mode=["updates", "values"]):
        if "__interrupt__" in chunk:                             # the graph paused and is waiting for the human
            interrupts = chunk["__interrupt__"]
            continue
        if mode == "values":                                     # a full snapshot of the state
            last_values = chunk
            continue
        for node, update in chunk.items():                       # a step just finished
            now = time.time()
            update = update or {}
            merged.update(update)
            target = next_node(node, merged)
            prog["visits"][node] = prog["visits"].get(node, 0) + 1
            prog["traveled"].append([node, target])
            prog["active"] = None if target == "END" else target
            if target == "END":
                prog["visits"]["END"] = prog["visits"].get("END", 0) + 1
            prog["log"].append({"node": node, "summary": summarize(node, update), "seconds": now - prog["step_started"]})
            prog["step_started"] = now
            _render_panel(now_slot, log_slot, prog)
            progress.draw_diagram(diagram_slot, prog)
    result = dict(last_values) if last_values else dict(graph.get_state(config).values)
    if interrupts:
        result["__interrupt__"] = interrupts                     # same shape that graph.invoke used to return
    return result


def run_pending(graph, diagram_slot):                            # runs the step the user just asked for
    pending = st.session_state.pending_run
    mode = pending["mode"]
    if pending.get("started"):                                   # the page restarted while a run was going
        st.session_state.pending_run = None
        if mode == "followup":
            st.warning("Your question was interrupted because the page was reloaded or clicked while it was "
                       "working. Please ask it again.")
        else:
            st.warning("The run was interrupted, because the page was reloaded or something was clicked while it "
                       "was running. Please click 'New analysis' in the sidebar and start again.")
        return
    st.session_state.pending_run = {**pending, "started": True}

    prog = st.session_state.progress
    config = helpers.make_config(st.session_state.thread_id)
    prog["run_started"] = time.time()
    prog["step_started"] = time.time()

    if mode == "start":
        graph_input = {"dataset_path": pending["path"], "user_goal": pending["goal"]}
        title = "Analysis in progress"
        prog["visits"]["START"] = 1
        prog["traveled"].append(["START", "load_and_profile_data"])
        prog["active"] = "load_and_profile_data"
    elif mode == "followup":
        graph_input = {"followup_question": pending["question"]}
        title = "Answering your question"
        prog["log"] = []                                         # show only this question's step
        prog["visits"].setdefault("START", 1)
        prog["traveled"].append(["START", "followup"])
        prog["active"] = "followup"
        with st.chat_message("user"):
            st.write(pending["question"])
    else:
        graph_input = Command(resume=pending["answer"])
        title = "Running the analysis" if pending["answer"] == "approve" else "Updating the plan"

    st.subheader(title)
    st.caption("⚠️ Don't click anything until this finishes. A click stops the run.")
    if mode == "resume" and st.session_state.get("result"):
        plan = helpers.get_pause_plan(st.session_state.result)
        if plan:
            with st.expander("The plan"):
                for i, step in enumerate(plan["steps"], start=1):
                    st.markdown(f"{i}. {step}")
    now_slot = st.empty()
    log_slot = st.empty()
    for _ in range(40):                                          # blank out leftovers from the previous screen
        st.empty()
    _render_panel(now_slot, log_slot, prog)
    progress.draw_diagram(diagram_slot, prog)

    try:
        result = _stream(graph, graph_input, config, prog, now_slot, log_slot, diagram_slot)
    except Exception as e:
        st.session_state.pending_run = None
        st.error(f"Something went wrong: {e}")
        st.caption("If this keeps happening, click 'New analysis' in the sidebar and start again.")
        if st.button("Go back"):
            st.rerun()
        return

    st.session_state.result = result
    st.session_state.stage = "approval" if "__interrupt__" in result else "done"
    st.session_state.pending_run = None
    st.rerun()