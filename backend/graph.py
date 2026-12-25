from langgraph.graph import StateGraph, START, END
from backend.state import AnalystState
from backend.tools.profiler import load_csv, profile_dataframe
from backend.agents.data_scientist import data_scientist   # bring the node function in from its own file
from backend.agents.auditor import auditor              # the Auditor node function we wrote in auditor.py
from backend.config import MAX_REJECTION_ROUNDS
from backend.agents.planner import planner                  # the Planner node function we wrote in planner.py
from langgraph.types import interrupt   # the pause tool you used in try_pause.py
from langgraph.checkpoint.memory import MemorySaver   # the in-memory save slot, same one as try_pause.py
from backend.agents.reporter import finalize_report        
from backend.agents.followup import followup               # the follow-up node we just wrote in followup.py

def human_approval(state: AnalystState):                  # a node, like every other node
    answer = interrupt({"plan": state["plan"]})           # FIRST line: pause and hand the plan out
    answer = str(answer).strip()                          # make sure it is text, trim extra spaces
    if answer.lower() == "approve":                       # the human said approve (any capitalisation)
        return {"human_feedback": ""}                     # clear the feedback box, nothing to fix
    return {"human_feedback": answer}                     # anything else is feedback: store it


def route_at_start(state: AnalystState):                  # a router for the very first step; returns a node name
    if state.get("followup_question", ""):                # text in this box means the user asked a follow-up question
        return "followup"                                 # answer it from the saved facts
    return "load_and_profile_data"                        # no question means a normal new analysis


def route_after_approval(state: AnalystState):            # a router: returns the NAME of the next node
    feedback = state.get("human_feedback", "")            # read the feedback box (empty text if missing)
    if feedback:                                          # text inside means the human asked for changes
        return "planner"                                  # go back to the Planner to re-plan
    return "data_scientist"                               # empty box means approved, start the work

def load_and_profile_data(state: AnalystState):
    df = load_csv(state["dataset_path"])
    profile = profile_dataframe(df)
    return {"dataset_profile": profile}

def route_after_audit(state: AnalystState):                  # decides where to go after the Auditor; returns a node name
    verdicts = state["audit_verdicts"]                       # the list of all verdicts so far
    latest = verdicts[-1]                                    # the newest verdict (the one just made)
    if latest["approved"]:                                   # the Auditor is happy
        return "finalize_report"                             # CHANGED: write the report instead of stopping
    if len(verdicts) >= MAX_REJECTION_ROUNDS:                # rejected, but we've already had 3 verdicts
        return "finalize_report"                             # CHANGED: write the report anyway (it will carry a warning)
    if latest["fix_by"] == "planner":                        # the Auditor says the plan itself is the problem
        return "planner"                                     # send the work back to the Planner
    return "data_scientist"                                  # otherwise: send it back to the Data Scientist

def route_after_data_scientist(state: AnalystState):      # decides where to go after the Data Scientist
    last = state["code_history"][-1]                      # the most recent attempt (a dictionary)
    if last["success"]:                                   # the script ran without crashing
        return "auditor"                                  # so there is real work to review
    return END                                            # every attempt crashed, nothing to audit: finish


builder = StateGraph(AnalystState)
builder.add_node("followup", followup)                    # register the follow-up node under the name "followup"
builder.add_node("human_approval", human_approval)   # name the graph uses, then the function
builder.add_node("load_and_profile_data", load_and_profile_data)
builder.add_node("data_scientist", data_scientist)             # add a second box: (its label, the function it runs)
builder.add_node("planner", planner)                        # register the Planner under the name "planner"
builder.add_node("auditor", auditor)                    # register the Auditor under the name "auditor"

builder.add_node("finalize_report", finalize_report)       # register the report node under the name "finalize_report"

builder.add_conditional_edges(START, route_at_start)      # at the very start, ask route_at_start which way to go
builder.add_edge("load_and_profile_data", "planner")
builder.add_edge("planner", "human_approval")        # the plan now goes to the human first

builder.add_conditional_edges("human_approval", route_after_approval)   # after approval, ask the router where to go
builder.add_conditional_edges("data_scientist", route_after_data_scientist)   # after the Data Scientist, ask the router: auditor, or END if every attempt crashed
builder.add_conditional_edges("auditor", route_after_audit)   # after the Auditor, ask route_after_audit where to go
builder.add_edge("finalize_report", END)                   # after the report is written, the run is finished
builder.add_edge("followup", END)                         # after the answer is written, the run is finished

graph = builder.compile(checkpointer=MemorySaver())   # compile the graph WITH a save slot so it can pause and resume