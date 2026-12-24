from backend.agents.planner import planner                       # the Planner node function, used on its own (no graph)
from backend.tools.profiler import load_csv, profile_dataframe   # the same two helpers the graph's first node uses

df = load_csv("backend/eval/titanic.csv")                        # read the Titanic CSV into a table
profile = profile_dataframe(df)                                  # build the data summary (row count, columns, missing values...)

state = {                                                        # a small pretend notebook with only what the Planner reads
    "user_goal": "Predict who survived using the other columns and tell me how accurate it is",   # a goal that needs a model, with the 'alive' trap in the data
    "dataset_profile": profile,                                  # the summary we just built
}

result = planner(state)                                          # call the Planner directly; one Gemini call
plan = result["plan"]                                            # the plain dictionary it returned

print("STEPS:")                                                  # heading
for number, step in enumerate(plan["steps"], start=1):           # go through the steps, numbering from 1
    print(" ", number, step)                                     # e.g. "  1 Fill missing ages with the median"
print()                                                          # blank line for readability
print("USES MODEL:", plan["uses_model"])                         # True or False
print("TARGET COLUMN:", plan["target_column"])                   # the column to predict, or None
print("EXCLUDED COLUMNS:", plan["excluded_columns"])             # columns the model must not use
print("ASSUMPTIONS:", plan["assumptions"])                       # what the Planner assumed