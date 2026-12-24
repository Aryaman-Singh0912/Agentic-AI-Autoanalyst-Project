from backend.graph import route_after_audit, route_after_data_scientist, END   # the two decision functions, plus the END marker


def verdict(approved, fix_by):                                   # builds one pretend Auditor verdict
    return {"approved": approved, "complaints": ["pretend complaint"], "fix_by": fix_by}   # same three boxes as the real one


def attempt(success):                                            # builds one pretend Data Scientist attempt
    return {"attempt": 1, "code": "", "success": success, "output": "", "error": ""}   # same boxes as a real code_history entry


cases = [                                                        # each case: (description, function to test, pretend state, expected answer)
    ("approved on round 1",          route_after_audit, {"audit_verdicts": [verdict(True, "none")]}, END),
    ("rejected, blames the plan",    route_after_audit, {"audit_verdicts": [verdict(False, "planner")]}, "planner"),
    ("rejected, blames the script",  route_after_audit, {"audit_verdicts": [verdict(False, "data_scientist")]}, "data_scientist"),
    ("3rd rejection, blames plan",   route_after_audit, {"audit_verdicts": [verdict(False, "planner")] * 3}, END),
    ("script ran fine",              route_after_data_scientist, {"code_history": [attempt(True)]}, "auditor"),
    ("script crashed every time",    route_after_data_scientist, {"code_history": [attempt(False)]}, END),
]

for name, function, state, expected in cases:                    # go through the cases one at a time
    got = function(state)                                        # call the decision function with the pretend state
    status = "PASS" if got == expected else "FAIL"               # did we get the answer we expected?
    print(status, "|", name, "| got:", got, "| expected:", expected)   # one result line per case