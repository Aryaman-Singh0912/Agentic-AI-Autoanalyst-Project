from backend.agents.planner import planner                       # the Planner node function, used on its own (no graph)
from backend.tools.profiler import load_csv, profile_dataframe   # the same helpers the graph's first node uses

df = load_csv("backend/eval/titanic.csv")                        # read the Titanic CSV into a table
profile = profile_dataframe(df)                                  # build the real data summary

bad_plan = {                                                     # a pretend OLD plan that made a mistake
    "steps": [                                                   # the steps it wrongly chose
        "Fill missing ages with the median.",                    # a fine step
        "Encode text columns as numbers.",                       # only needed for a model
        "Train a random forest to predict survived.",            # the mistake: the goal needs no model
        "Report the model accuracy.",                            # also unneeded
    ],
    "uses_model": True,                                          # wrongly says a model is needed
    "target_column": "survived",                                 # a target for a model nobody asked for
    "excluded_columns": ["alive"],                               # leakage guard for that unneeded model
    "assumptions": ["A model gives the best answer."],           # the faulty assumption
}

state = {                                                        # a pretend notebook with only what the Planner reads
    "user_goal": "Show the survival rate by passenger class",    # a goal that only needs grouping and counting
    "dataset_profile": profile,                                  # the real summary
    "plan": bad_plan,                                            # the old plan that will be replaced
    "audit_verdicts": [{                                         # one pretend rejection from the Auditor
        "approved": False,                                       # the work was rejected
        "complaints": ["The plan trains a model, but the goal only asks for survival rates by class, so no model is needed."],   # why
        "fix_by": "planner",                                     # the Auditor blames the plan
    }],
}

result = planner(state)                                          # call the Planner directly; one Gemini call
plan = result["plan"]                                            # the new plan it returned (a dictionary)

print("NEW STEPS:")                                              # heading
for number, step in enumerate(plan["steps"], start=1):           # go through the steps, numbering from 1
    print(" ", number, step)                                     # e.g. "  1 Group passengers by class"
print()                                                          # blank line for readability
print("USES MODEL:", plan["uses_model"])                         # we hope False
print("TARGET COLUMN:", plan["target_column"])                   # we hope None
print("EXCLUDED COLUMNS:", plan["excluded_columns"])             # we hope an empty list
print("ASSUMPTIONS:", plan["assumptions"])                       # what it assumed this time