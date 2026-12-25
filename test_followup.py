from langgraph.types import Command                              # the resume wrapper
from backend.graph import graph                                  # the compiled graph (with the checkpointer)

config = {"configurable": {"thread_id": "followup-test-1"}}      # ONE thread for the analysis AND all the follow-ups

start = {                                                        # the user's two inputs for the analysis
    "dataset_path": "backend/eval/titanic.csv",                  # which CSV
    "user_goal": "Predict who survived on the Titanic",          # a model goal
}

result = graph.invoke(start, config)                             # run until the human_approval pause
while "__interrupt__" in result:                                 # for every pause the graph makes
    result = graph.invoke(Command(resume="approve"), config)     # auto-approve and carry on

print("ANALYSIS DONE. Report starts with:")
print(result["final_report"][:300])                              # first 300 characters, just to prove it exists

questions = [                                                    # the follow-ups, asked one after another
    "Which columns were left out of the model, and why?",        # 1: answerable from the saved facts
    "Which of those was a copy of the answer?",                  # 2: only makes sense if question 1 is remembered
    "What is the capital of France?",                            # 3: unrelated, should be politely declined
    "Please add a scatter plot of age versus fare.",             # 4: needs new work, should suggest a new analysis
]

for q in questions:                                              # one follow-up at a time
    result = graph.invoke({"followup_question": q}, config)      # SAME config; only the question box is named
    print("\nQ:", q)
    print("A:", result["conversation_memory"][-1]["answer"])     # the newest pair's answer

print("\nPAIRS IN MEMORY:", len(result["conversation_memory"]))  # should be 4
print("QUESTION BOX AFTER:", repr(result["followup_question"]))  # should be '' (empty)