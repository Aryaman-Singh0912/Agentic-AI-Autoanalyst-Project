from backend.agents.auditor import auditor                       # the Auditor node function, used on its own (no graph)

fake_code = """
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
df = pd.read_csv('titanic.csv')
df = df.fillna(0)
X = pd.get_dummies(df.drop(columns=['survived']))
y = df['survived']
X_train, X_test, y_train, y_test = train_test_split(X, y, random_state=0)
model = RandomForestClassifier().fit(X_train, y_train)
print('Test accuracy:', model.score(X_test, y_test))
"""                                                              # a pretend script: it trains on EVERY column except 'survived', including 'alive' (the leak)

fake_state = {                                                   # a pretend notebook, with only the fields the Auditor reads
    "dataset_profile": {"num_rows": 891, "columns": [            # the row count plus a pretend column list
        {"name": "survived", "dtype": "int64", "samples": [0, 1, 1]},          # the answer column (1 = survived)
        {"name": "alive", "dtype": "str", "samples": ["no", "yes", "yes"]},    # a copy of the answer in words: the leak
        {"name": "age", "dtype": "float64", "samples": [22.0, 38.0, 26.0]},    # an ordinary column
    ]},                        # the original row count
    "cleaning_log": ["CLEANING: Filled missing values with 0."], # pretend cleaning line
    "model_results": {"model": "RandomForest", "train_score": 1.0, "test_score": 1.0},   # suspiciously perfect scores
    "code_history": [{                                           # one pretend attempt
        "attempt": 1,                                            # which try this was
        "code": fake_code,                                       # the pretend script from above
        "success": True,                                         # it "ran fine"
        "output": "CLEANING: Filled missing values with 0.\nTest accuracy: 1.0",   # what it "printed"
        "error": "",                                             # no error
    }],
}

result = auditor(fake_state)                                     # call the Auditor directly; one Gemini call
verdict = result["audit_verdicts"][0]                            # the first (only) verdict in the returned list

print("approved:", verdict["approved"])                          # True or False
print("fix_by:", verdict["fix_by"])                              # who should fix it
for complaint in verdict["complaints"]:                          # each complaint on its own line
    print("complaint:", complaint)