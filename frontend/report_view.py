import os

import streamlit as st

from frontend import helpers


def show_results_screen():                                       # returns True if a report was shown
    state = st.session_state.result
    report = state.get("final_report")
    history = state.get("code_history", [])

    if not report:                                               # every attempt to run the code failed
        st.error("The analysis could not finish because every attempt to run the code failed.")
        if history:
            with st.expander("Show the last error"):
                st.code((history[-1].get("error") or "No error text.")[-1500:])
        return False

    st.subheader("3. Your report")
    st.markdown(report)

    charts = [p for p in state.get("charts", []) if os.path.exists(p)]
    if charts:
        st.subheader("Charts")
        for path in charts:
            st.image(path, caption=os.path.basename(path))

    st.subheader("Downloads")
    last = history[-1]
    col1, col2, col3 = st.columns(3)
    with col1:
        st.download_button("Report (.md)", data=report, file_name="report.md", mime="text/markdown")
    with col2:
        st.download_button("Analysis code (.py)", data=last["code"], file_name="analysis_script.py", mime="text/x-python")
    with col3:
        run_dir = last.get("run_dir") or ""
        cleaned_path = os.path.join(run_dir, "cleaned.csv")
        if run_dir and os.path.exists(cleaned_path):
            with open(cleaned_path, "rb") as f:
                st.download_button("Cleaned data (.csv)", data=f.read(), file_name="cleaned.csv", mime="text/csv")
        else:
            st.caption("No cleaned CSV was saved for this run.")
    return True


def show_followup_history():                                     # the earlier questions and answers
    st.divider()
    st.subheader("4. Ask a follow-up question")
    st.caption("Type your question in the box at the bottom of the page.")
    for pair in st.session_state.result.get("conversation_memory", []):
        with st.chat_message("user"):
            st.write(pair["question"])
        with st.chat_message("assistant"):
            st.write(pair["answer"])


def handle_followup_input(graph):                                # the chat box itself (top level, not in a column)
    question = st.chat_input("Ask about this analysis")
    if question:
        try:
            with st.spinner("Thinking..."):
                result = helpers.ask_followup(graph, st.session_state.thread_id, question)
        except Exception as e:
            st.error(f"Something went wrong: {e}")
            return
        st.session_state.result = result
        st.rerun()