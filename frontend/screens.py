import streamlit as st

from frontend import helpers, progress, limits

def show_input_screen(graph):
    st.subheader("1. Upload your data and describe your goal")
    uploaded = st.file_uploader("CSV file (max 20 MB)", type=["csv"])
    goal = st.text_area("What do you want to find out?", placeholder="e.g. Predict which customers will churn")
    st.caption(limits.remaining_text())
    if st.button("Start analysis", type="primary"):
        if uploaded is None:
            st.warning("Please upload a CSV file first.")
            return
        if not goal.strip():
            st.warning("Please type your goal.")
            return
        blocked = limits.take("analysis")
        if blocked:
            st.error(blocked)
            return
        st.session_state.thread_id = helpers.new_thread_id()
        st.session_state.progress = progress.new_progress()      # a clean tracker for this analysis
        path = helpers.save_upload(uploaded)
        st.session_state.pending_run = {"mode": "start", "path": path, "goal": goal.strip()}
        st.rerun()


def show_approval_screen(graph):
    plan = helpers.get_pause_plan(st.session_state.result)
    if plan is None:
        st.session_state.stage = "done"
        st.rerun()
    st.subheader("2. Review the plan")
    for i, step in enumerate(plan["steps"], start=1):
        st.markdown(f"{i}. {step}")
    st.markdown(f"**Uses a prediction model:** {'Yes' if plan['uses_model'] else 'No'}")
    if plan["uses_model"]:
        st.markdown(f"**Column to predict:** {plan['target_column']}")
        if plan["excluded_columns"]:
            st.markdown("**Columns kept out of the model:** " + ", ".join(plan["excluded_columns"]))
    if plan["assumptions"]:
        st.markdown("**Assumptions:**")
        for a in plan["assumptions"]:
            st.markdown(f"- {a}")

    st.divider()
    if st.button("Approve plan", type="primary"):
        st.session_state.pending_run = {"mode": "resume", "answer": "approve"}
        st.rerun()
    feedback = st.text_area("Want changes? Describe them here", key=f"plan_feedback_{st.session_state.plan_round}")
    if st.button("Send feedback"):
        if not feedback.strip():
            st.warning("Please type your feedback first.")
        else:
            st.session_state.plan_round += 1                     # new key for the feedback box, so it starts empty
            st.session_state.pending_run = {"mode": "resume", "answer": feedback.strip()}
            st.rerun()