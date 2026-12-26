import json                                                      # turns dictionaries into text for the message
from langchain_google_genai import ChatGoogleGenerativeAI        # the connection to Gemini
from backend.config import MODEL_NAME                            # which Gemini model to use
from backend.state import AnalystState                           # the notebook blueprint (label on the node's input)
import os                                                        # lets us cut a long file path down to just the file name

REPORTER_PROMPT_PATH = "backend/prompts/report_writer.txt"       # address of the Report Writer's rules file

def load_reporter_prompt():                                      # a recipe that needs no input
    with open(REPORTER_PROMPT_PATH, "r", encoding="utf-8") as f: # open the rules file for reading; "with" closes it for us
        return f.read()                                          # give back the whole file as one string of text


    

def build_report_message(state):                                 # takes the whole state, gives back one string for Gemini
    num_rows = state["dataset_profile"]["num_rows"]              # how many rows the dataset has (for the small-data caution)
    plan = state.get("plan")                                     # the approved plan, or None if there is none
    plan_text = json.dumps(plan, indent=2) if plan else "No plan was made."   # dictionary -> neat text
    cleaning_text = "\n".join(state.get("cleaning_log", [])) or "No cleaning was logged."   # one line per cleaning step
    model_results = state.get("model_results", {})               # scores from the model, or an empty dictionary
    model_text = json.dumps(model_results) if model_results else "No model was trained."   # dictionary -> text
    chart_names = [os.path.basename(p) for p in state.get("charts", [])]   # full paths -> just the file names
    chart_text = "\n".join(f"- {n}" for n in chart_names) or "No charts were made."   # one "- name" line per chart
    last = state["code_history"][-1]                             # the newest script attempt (a dictionary)
    verdicts = state.get("audit_verdicts", [])                   # every Auditor verdict so far
    if verdicts and not verdicts[-1]["approved"]:                # the newest verdict is a rejection
        issues_text = "\n".join(f"- {c}" for c in verdicts[-1]["complaints"])   # its complaints, one per line
    else:                                                        # approved, or the Auditor never ran
        issues_text = "None."
    return (                                                     # glue everything into one string and hand it back
        f"USER GOAL: {state['user_goal']}\n\n"
        f"DATASET ROW COUNT: {num_rows}\n\n"
        f"PLAN:\n{plan_text}\n\n"
        f"CLEANING LOG:\n{cleaning_text}\n\n"
        f"MODEL RESULTS:\n{model_text}\n\n"
        f"PRINTED OUTPUT OF THE FINAL SCRIPT:\n{last['output']}\n\n"
        f"CHART FILES:\n{chart_text}\n\n"
        f"UNRESOLVED ISSUES:\n{issues_text}\n\n"
        "Write the report now."
    )


def finalize_report(state: AnalystState):                        # the node: LangGraph hands it the shared state
    llm = ChatGoogleGenerativeAI(model=MODEL_NAME, max_retries=2, timeout=120)               # plain Gemini connection; the report is free text, so no special form
    system_prompt = load_reporter_prompt()                       # the Report Writer's rules from report_writer.txt
    facts = build_report_message(state)                          # this run's facts, packed into one string
    messages = [("system", system_prompt), ("human", facts)]     # rules first, then the facts
    response = llm.invoke(messages)                              # ask Gemini to write the report
    report = response.text                                       # the report as a clean string

    verdicts = state.get("audit_verdicts", [])                   # every Auditor verdict so far
    if verdicts and not verdicts[-1]["approved"]:                # the newest verdict is a rejection, so we stopped at the cap
        warning = (                                              # a fixed warning written by Python, not by Gemini
            f"> **Warning:** the reviewer still had unresolved issues after {len(verdicts)} rounds of review. "
            "Treat these results with caution and read the Limitations section.\n\n"
        )
        report = warning + report                                # put the warning above the report

    return {"final_report": report}                              # save the report in the state's final_report box