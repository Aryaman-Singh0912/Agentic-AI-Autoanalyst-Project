import os                                                        # file paths and folders
import uuid                                                      # unique ids for threads and file names

from langgraph.types import Command                              # the resume wrapper

UPLOAD_DIR = "backend/uploads"                                   # where uploaded CSVs are saved (gitignored)


def save_upload(uploaded_file):                                  # Streamlit's uploaded file -> a path on disk
    os.makedirs(UPLOAD_DIR, exist_ok=True)                       # create the folder if it is missing
    safe_name = os.path.basename(uploaded_file.name)             # drop any folder parts from the name
    path = os.path.join(UPLOAD_DIR, f"{uuid.uuid4().hex[:8]}_{safe_name}")   # unique file name
    with open(path, "wb") as f:                                  # write the raw bytes
        f.write(uploaded_file.getbuffer())
    return path


def new_thread_id():                                             # one fresh id per analysis
    return uuid.uuid4().hex


def make_config(thread_id):                                      # the config dictionary the graph needs
    return {"configurable": {"thread_id": thread_id}}


def start_analysis(graph, thread_id, dataset_path, goal):        # runs until the plan-approval pause
    return graph.invoke({"dataset_path": dataset_path, "user_goal": goal}, make_config(thread_id))


def resume_analysis(graph, thread_id, answer):                   # "approve" or feedback text
    return graph.invoke(Command(resume=answer), make_config(thread_id))


def ask_followup(graph, thread_id, question):                    # same thread, only the question box is named
    return graph.invoke({"followup_question": question}, make_config(thread_id))


def get_pause_plan(result):                                      # the plan the graph paused on, or None
    if "__interrupt__" in result:
        return result["__interrupt__"][0].value["plan"]
    return None