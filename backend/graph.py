from langgraph.graph import StateGraph, START, END
from backend.state import AnalystState
from backend.tools.profiler import load_csv, profile_dataframe
from backend.agents.data_scientist import data_scientist   # bring the node function in from its own file

def load_and_profile_data(state: AnalystState):
    df = load_csv(state["dataset_path"])
    profile = profile_dataframe(df)
    return {"dataset_profile": profile}

builder = StateGraph(AnalystState)
builder.add_node("load_and_profile_data", load_and_profile_data)
builder.add_node("data_scientist", data_scientist)             # add a second box: (its label, the function it runs)

builder.add_edge(START, "load_and_profile_data")              # arrow: start ──> profiling box
builder.add_edge("load_and_profile_data", "data_scientist")   # arrow: profiling box ──> Data Scientist box
builder.add_edge("data_scientist", END)                       # arrow: Data Scientist box ──> end

graph = builder.compile()