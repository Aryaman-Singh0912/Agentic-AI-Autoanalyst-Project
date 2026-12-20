import os                                          # file paths and creating folders
import sys                                         # gives us sys.executable, the path of the Python running this project
import shutil                                      # copying files
import subprocess                                  # starting a second Python process to run the AI's code
import tempfile                                    # making uniquely named throwaway folders
from backend.config import SANDBOX_TIMEOUT_SECONDS  # your 30-second limit from config.py


WORKSPACE_DIR = os.path.join(                      # 4. glue the folder and "workspace" together into one path
    os.path.dirname(                               # 3. go up one more folder: ...\backend\tools -> ...\backend
        os.path.dirname(                           # 2. go up one folder: ...\tools\sandbox.py -> ...\backend\tools
            os.path.abspath(__file__)              # 1. the full address of this file (sandbox.py)
        )
    ),
    "workspace"                                    # the folder name to add at the end
)

def run_code(code, dataset_path):                  # code = the AI's Python as text, dataset_path = where the original CSV is

    os.makedirs(WORKSPACE_DIR, exist_ok=True)      # create backend/workspace if missing; no error if it already exists

    run_dir = tempfile.mkdtemp(dir=WORKSPACE_DIR)  # make a new randomly named folder inside workspace for THIS run only

    shutil.copy(dataset_path, os.path.join(run_dir, "data.csv"))  # copy the CSV in as "data.csv"; the original stays untouched

    script_path = os.path.join(run_dir, "script.py")  # the address where the AI's code will be saved as a file

    with open(script_path, "w", encoding="utf-8") as f:  # open that file for writing; "with" closes it automatically afterwards
        f.write(code)                              # save the AI's code text into script.py

    try:                                           # NEW: attempt the run, and watch for a timeout
        result = subprocess.run(                   # start a second Python process and wait for it to finish
            [sys.executable, "script.py"],         # the command: run script.py using this venv's Python
            cwd=run_dir,                           # start inside the temp folder, where data.csv and script.py live
            capture_output=True,                   # collect what the script prints and its error messages
            text=True,                             # give that output back as normal text, not raw bytes
            timeout=SANDBOX_TIMEOUT_SECONDS,       # kill the script if it runs longer than 30 seconds
        )
    except subprocess.TimeoutExpired:              # NEW: runs ONLY if the script was killed for taking too long
        return {                                   # NEW: report the timeout as a normal failure instead of crashing
            "success": False,                      # NEW: it did not succeed
            "output": "",                          # NEW: a killed script has no trustworthy output
            "error": f"Timed out after {SANDBOX_TIMEOUT_SECONDS} seconds",  # NEW: the message the AI will read
            "run_dir": run_dir,                    # NEW: same folder path as always
        }

    return {                                       # hand back a labelled report of what happened
        "success": result.returncode == 0,         # True if the script finished cleanly (return code 0), False if it crashed
        "output": result.stdout,                   # everything the script printed: the numbers we'll trust
        "error": result.stderr,                    # the error traceback if it crashed (empty if it worked)
        "run_dir": run_dir,                        # the folder path, so charts or files the code saved can be picked up
    }