from langgraph.graph import StateGraph, START, END
from backend.state import AnalystState
from backend.tools.profiler import load_csv, profile_dataframe
from backend.agents.data_scientist import data_scientist   # bring the node function in from its own file
from backend.agents.auditor import auditor              # the Auditor node function we wrote in auditor.py
from backend.config import MAX_REJECTION_ROUNDS
from backend.agents.planner import planner                  # the Planner node function we wrote in planner.py

def load_and_profile_data(state: AnalystState):
    df = load_csv(state["dataset_path"])
    profile = profile_dataframe(df)
    return {"dataset_profile": profile}

def route_after_audit(state: AnalystState):                  # decides where to go after the Auditor; returns a node name or END
    verdicts = state["audit_verdicts"]                       # the list of all verdicts so far
    latest = verdicts[-1]                                    # the newest verdict (the one just made)
    if latest["approved"]:                                   # the Auditor is happy
        return END                                           # finish
    if len(verdicts) >= MAX_REJECTION_ROUNDS:                # rejected, but we've already had 3 verdicts
        return END                                           # give up and finish (warning comes later)
    if latest["fix_by"] == "planner":                        # NEW: the Auditor says the plan itself is the problem
        return "planner"                                     # NEW: send the work back to the Planner
    return "data_scientist"                                  # otherwise: send it back to the Data Scientist

def route_after_data_scientist(state: AnalystState):      # decides where to go after the Data Scientist
    last = state["code_history"][-1]                      # the most recent attempt (a dictionary)
    if last["success"]:                                   # the script ran without crashing
        return "auditor"                                  # so there is real work to review
    return END                                            # every attempt crashed, nothing to audit: finish


builder = StateGraph(AnalystState)
builder.add_node("load_and_profile_data", load_and_profile_data)
builder.add_node("data_scientist", data_scientist)             # add a second box: (its label, the function it runs)
builder.add_node("planner", planner)                        # register the Planner under the name "planner"
builder.add_node("auditor", auditor)                    # register the Auditor under the name "auditor"

builder.add_edge(START, "load_and_profile_data")              # arrow: start ──> profiling box
builder.add_edge("load_and_profile_data", "planner")          # arrow: profiling box ──> Planner
builder.add_edge("planner", "data_scientist")                 # arrow: Planner ──> Data Scientist
builder.add_conditional_edges("data_scientist", route_after_data_scientist)   # after the Data Scientist, ask the function where to go

builder.add_conditional_edges("auditor", route_after_audit)   # after the Auditor, ask route_after_audit where to go

graph = builder.compile()