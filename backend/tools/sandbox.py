import ast                                         # reads Python code as a structure, so we can inspect it without running it
import os                                          # file paths, folders and environment variables
import sys                                         # gives us sys.executable, the path of the Python running this project
import shutil                                      # copying files
import subprocess                                  # starting a second Python process to run the AI's code
import tempfile                                    # making uniquely named throwaway folders
from backend.config import SANDBOX_TIMEOUT_SECONDS  # the time limit from config.py


WORKSPACE_DIR = "backend/workspace"   # folder that holds every throwaway run folder, relative to the project root

# The child process only gets these environment variables. Your API key is NOT one of them,
# so code written by the AI can never print it.
SAFE_ENV_KEYS = ("PATH", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "TEMP", "TMP", "TMPDIR",
                 "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "LANG", "LC_ALL")

# ---- Extra code check, used ONLY on the public demo (AUTOANALYST_PUBLIC=1). Local runs and the benchmark are unchanged.
ALLOWED_IMPORTS = {"pandas", "numpy", "sklearn", "matplotlib", "math", "json", "re", "textwrap", "warnings",
                   "datetime", "collections", "itertools", "statistics", "random", "string", "typing",
                   "functools", "numbers", "decimal"}
BLOCKED_NAMES = {"open", "eval", "exec", "compile", "__import__", "getattr", "setattr", "globals",
                 "locals", "vars", "input", "breakpoint"}
BLOCKED_CALLS = {"read_pickle", "read_html", "read_sql", "read_sql_query", "read_sql_table", "read_clipboard"}
FILE_CALLS = {"to_csv", "to_excel", "to_json", "to_pickle", "to_parquet", "to_html", "to_feather", "to_hdf",
              "savefig", "loadtxt", "genfromtxt", "load", "fromfile"}
PATH_KEYWORDS = {"filepath_or_buffer", "path", "fname", "path_or_buf", "io"}


def _bad_path(text):                               # only plain file names in the current folder are allowed
    return "/" in text or "\\" in text or ".." in text or ":" in text or text.startswith("~")


def check_code(code):                              # returns an error message if the code is not allowed, else None
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return None                                # let Python report ordinary syntax errors itself
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] not in ALLOWED_IMPORTS:
                    return f"Blocked: importing '{alias.name}' is not allowed. Use only pandas, numpy, scikit-learn and matplotlib."
        elif isinstance(node, ast.ImportFrom):
            if node.level or (node.module or "").split(".")[0] not in ALLOWED_IMPORTS:
                return f"Blocked: importing from '{node.module}' is not allowed. Use only pandas, numpy, scikit-learn and matplotlib."
        elif isinstance(node, ast.Name) and node.id in BLOCKED_NAMES:
            return f"Blocked: '{node.id}' is not allowed."
        elif isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            return "Blocked: attributes that start with a double underscore are not allowed."
        elif isinstance(node, ast.Call):
            name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
            if name in BLOCKED_CALLS:
                return f"Blocked: '{name}' is not allowed."
            if name.startswith("read_") or name in FILE_CALLS:
                values = list(node.args[:1]) + [k.value for k in node.keywords if k.arg in PATH_KEYWORDS]
                for v in values:
                    if isinstance(v, ast.Constant) and isinstance(v.value, str) and _bad_path(v.value):
                        return "Blocked: files may only be read or written in the current folder (use plain names like data.csv)."
    return None


def _clean_env():                                  # a stripped-down copy of the environment, without any secrets
    env = {k: v for k, v in os.environ.items() if k in SAFE_ENV_KEYS}
    env["MPLBACKEND"] = "Agg"                      # charts are saved to files, never shown on a screen
    mpl_dir = os.path.abspath(os.path.join(WORKSPACE_DIR, ".mplconfig"))   # one shared chart-font cache, so runs stay fast
    os.makedirs(mpl_dir, exist_ok=True)
    env["MPLCONFIGDIR"] = mpl_dir
    return env


def run_code(code, dataset_path):                  # code = the AI's Python as text, dataset_path = where the original CSV is

    os.makedirs(WORKSPACE_DIR, exist_ok=True)      # create backend/workspace if missing; no error if it already exists

    run_dir = tempfile.mkdtemp(dir=WORKSPACE_DIR)  # make a new randomly named folder inside workspace for THIS run only

    shutil.copy(dataset_path, os.path.join(run_dir, "data.csv"))  # copy the CSV in as "data.csv"; the original stays untouched

    script_path = os.path.join(run_dir, "script.py")  # the address where the AI's code will be saved as a file

    with open(script_path, "w", encoding="utf-8") as f:  # open that file for writing; "with" closes it automatically afterwards
        f.write(code)                              # save the AI's code text into script.py

    if os.environ.get("AUTOANALYST_PUBLIC") == "1":    # NEW: extra safety checks, only on the public demo
        problem = check_code(code)
        if problem:                                # refuse to run it; the Data Scientist reads this message and rewrites the code
            return {"success": False, "output": "", "error": problem, "run_dir": run_dir}

    try:                                           # attempt the run, and watch for a timeout
        result = subprocess.run(                   # start a second Python process and wait for it to finish
            [sys.executable, "script.py"],         # the command: run script.py using this venv's Python
            cwd=run_dir,                           # start inside the temp folder, where data.csv and script.py live
            capture_output=True,                   # collect what the script prints and its error messages
            text=True,                             # give that output back as normal text, not raw bytes
            timeout=SANDBOX_TIMEOUT_SECONDS,       # kill the script if it runs longer than the limit
            env=_clean_env(),                      # NEW: the script cannot see your API key or other secrets
        )
    except subprocess.TimeoutExpired:              # runs ONLY if the script was killed for taking too long
        return {                                   # report the timeout as a normal failure instead of crashing
            "success": False,                      # it did not succeed
            "output": "",                          # a killed script has no trustworthy output
            "error": f"Timed out after {SANDBOX_TIMEOUT_SECONDS} seconds",  # the message the AI will read
            "run_dir": run_dir,                    # same folder path as always
        }

    return {                                       # hand back a labelled report of what happened
        "success": result.returncode == 0,         # True if the script finished cleanly (return code 0), False if it crashed
        "output": result.stdout,                   # everything the script printed: the numbers we'll trust
        "error": result.stderr,                    # the error traceback if it crashed (empty if it worked)
        "run_dir": run_dir,                        # the folder path, so charts or files the code saved can be picked up
    }