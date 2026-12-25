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
        status = "ran successfully" if last.get("success") else "crashed"
        text = f"The latest script {status} (scripts written so far: {len(history)})."
        text += f" Cleaning steps logged: {len(update.get('cleaning_log', []) or [])}."
        text += f" Charts: {len(update.get('charts', []) or [])}."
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
        first = f" First complaint: {complaints[0][:160]}" if complaints else ""
        return f"Review round {len(verdicts)}: sent back, the problem is in {where} ({len(complaints)} complaint(s)).{first}"
    if node == "finalize_report":
        report = update.get("final_report", "") or ""
        warn = " It carries a warning about unresolved issues." if report.startswith("> **Warning") else ""
        return f"Report written ({len(report)} characters).{warn}"
    return "Done."


def _render_panel(now_slot, log_slot, prog):                     # the "right now" box and the finished-steps list
    active = prog["active"]
    with now_slot.container():
        if active in progress.NODE_INFO:
            info = progress.NODE_INFO[active]
            st.markdown(f"### {info['icon']} Now: {info['doing']}")
            st.info(info["details"])
            if active in ("data_scientist", "auditor"):
                st.caption("This is usually the slowest part. It can take a few minutes if the code needs retries "
                           "or the Auditor sends the work back.")
        else:
            st.markdown("### \u2705 All steps finished")
        st.caption(f"Time since this run started: {_fmt(time.time() - prog['run_started'])} "
                   "(updated each time a step finishes)")
    with log_slot.container():
        if prog["log"]:
            st.markdown("#### Steps finished")
            for entry in reversed(prog["log"]):
                info = progress.NODE_INFO.get(entry["node"], {"icon": "\u2022", "title": entry["node"]})
                st.success(f"**{info['icon']} {info['title']}** \u00b7 {_fmt(entry['seconds'])}  \n{entry['summary']}")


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


def run_pending(graph, diagram_slot):                            # runs the analysis step the user just asked for
    pending = st.session_state.pending_run
    if pending.get("started"):                                   # the page restarted while a run was going
        st.session_state.pending_run = None
        st.warning("The run was interrupted, because the page was reloaded or something was clicked while it was "
                   "running. Please click 'New analysis' in the sidebar and start again.")
        return
    st.session_state.pending_run = {**pending, "started": True}

    prog = st.session_state.progress
    config = helpers.make_config(st.session_state.thread_id)
    prog["run_started"] = time.time()
    prog["step_started"] = time.time()

    if pending["mode"] == "start":
        graph_input = {"dataset_path": pending["path"], "user_goal": pending["goal"]}
        title = "Analysis in progress"
        prog["visits"]["START"] = 1
        prog["traveled"].append(["START", "load_and_profile_data"])
        prog["active"] = "load_and_profile_data"
    else:
        graph_input = Command(resume=pending["answer"])
        title = "Running the analysis" if pending["answer"] == "approve" else "Updating the plan"

    st.subheader(title)
    st.warning("Please don't click anything or close this tab until it finishes. A click restarts the page and stops the run.")
    now_slot = st.empty()
    log_slot = st.empty()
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