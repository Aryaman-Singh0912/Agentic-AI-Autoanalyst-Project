from langgraph.graph import StateGraph, START, END
from backend.state import AnalystState
from backend.tools.profiler import load_csv, profile_dataframe

def load_and_profile_data(state: AnalystState):
    df = load_csv(state["dataset_path"])
    profile = profile_dataframe(df)
    return {"dataset_profile": profile}

builder = StateGraph(AnalystState)
builder.add_node("load_and_profile_data", load_and_profile_data)

builder.add_edge(START, "load_and_profile_data")
builder.add_edge("load_and_profile_data", END)

graph = builder.compile()