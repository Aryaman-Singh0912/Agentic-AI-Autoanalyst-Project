from typing import TypedDict                                     # lets us describe the shape of the state
from langgraph.graph import StateGraph, START, END               # the same graph tools we use in graph.py
from langgraph.checkpoint.memory import MemorySaver              # the checkpointer: a notebook that saves the state while paused
from langgraph.types import interrupt, Command                   # interrupt = pause; Command = how we resume


class DemoState(TypedDict):                                      # the blueprint of this tiny notebook
    plan: str                                                    # a pretend plan
    decision: str                                                # what the human answered


def make_plan(state: DemoState):                                 # node 1: writes a pretend plan
    return {"plan": "1. clean data   2. train model"}            # put the plan into the notebook


def ask_human(state: DemoState):                                 # node 2: the one that pauses
    answer = interrupt({"question": "Approve this plan?", "plan": state["plan"]})   # STOP here and show this message to the human
    return {"decision": answer}                                  # after resuming, 'answer' is whatever the human sent back


def finish(state: DemoState):                                    # node 3: runs only after the human answers
    print("RESUMED. The human said:", state["decision"])         # prove we got the human's answer
    return {}                                                    # nothing to change in the notebook


builder = StateGraph(DemoState)                                  # start a graph with this notebook shape
builder.add_node("make_plan", make_plan)                         # register the three nodes
builder.add_node("ask_human", ask_human)
builder.add_node("finish", finish)
builder.add_edge(START, "make_plan")                             # arrows: start -> make_plan -> ask_human -> finish -> end
builder.add_edge("make_plan", "ask_human")
builder.add_edge("ask_human", "finish")
builder.add_edge("finish", END)

graph = builder.compile(checkpointer=MemorySaver())              # build it WITH a checkpointer, or pausing is impossible
config = {"configurable": {"thread_id": "demo-1"}}               # the name tag for this run

first = graph.invoke({"plan": "", "decision": ""}, config)       # run until the pause
print("PAUSED. Message for the human:", first.get("__interrupt__"))   # the interrupt message comes back here
print("Next node waiting:", graph.get_state(config).next)        # which node is paused
answer = input("Type 'approve', or type feedback for the Planner: ")   # the program STOPS here until you type and press Enter
final = graph.invoke(Command(resume=answer), config)             # resume the SAME run (same thread_id) with whatever you typed
print("FINAL STATE:", final)                                     # the finished notebook