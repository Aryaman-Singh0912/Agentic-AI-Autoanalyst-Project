from backend.tools.sandbox import run_code      # load your sandbox function


code = """
while True:
    pass
"""                                             # the "AI's" script, as one piece of text


result = run_code(code, "backend/eval/sample.csv")   # run it in the sandbox on your sample CSV
print(result)                                   # show the report that comes back