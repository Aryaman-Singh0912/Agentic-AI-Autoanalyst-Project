# AutoAnalyst

![Frontend](https://img.shields.io/badge/Frontend-Streamlit-FF4B4B?labelColor=555&logo=streamlit&logoColor=white)
![Agents](https://img.shields.io/badge/Agents-LangGraph-1C3C3C?labelColor=555&logo=langchain&logoColor=white)
![Components](https://img.shields.io/badge/Components-LangChain-1C3C3C?labelColor=555&logo=langchain&logoColor=white)
![AI](https://img.shields.io/badge/AI-Gemini-8E75B2?labelColor=555&logo=googlegemini&logoColor=white)
![Data](https://img.shields.io/badge/Data-pandas%20%2B%20scikit--learn-150458?labelColor=555&logo=pandas&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.14-3776AB?labelColor=555&logo=python&logoColor=white)

A multi-agent data scientist: upload a CSV, state a goal in plain English, approve an AI-made plan, and a team of three AI agents (Planner, Data Scientist, Auditor) cleans the data, analyses it, trains a simple model, checks its own work for mistakes like overfitting and data leakage, and delivers a plain-English report with charts.

The tool does not simply ask an AI model to "analyse this file". The Data Scientist agent writes real Python code and runs it in a sandbox. A separate Auditor agent then reviews the results like a skeptic and can send the work back. The final report may only quote numbers that were printed by the code, so the model cannot invent figures.

![Home screen with the upload box](docs/screenshots/home.png)
![Finished report with charts](docs/screenshots/report.png)

## Table of Contents

- [Features](#features)
- [How It Works](#how-it-works)
- [The Three Agents](#the-three-agents)
- [The Shared State](#the-shared-state)
- [Security and Privacy](#security-and-privacy)
- [Evaluation](#evaluation)
- [Problems and Fixes](#problems-and-fixes)
- [Known Limitations](#known-limitations)
- [Background](#background)
- [Install](#install)
- [Usage](#usage)
- [Running the Benchmark](#running-the-benchmark)
- [Architecture](#architecture)
- [Project Structure](#project-structure)
- [Configuration](#configuration)
- [Maintainers](#maintainers)
- [Contributing](#contributing)
- [License](#license)

## Features

- **Upload and preview.** Upload a CSV and see how many rows and columns it has, the type of each column, how many values are missing, how many rows are exact duplicates, and how balanced the columns with few distinct values are.
- **Plain-English goal.** Type what you want to find out, for example "what affects the survival of a passenger".
- **Human approval step.** The Planner shows its plan and the run pauses. Nothing is executed until you approve it or describe the changes you want.
- **Code that fixes itself.** The Data Scientist writes Python, runs it, reads any error and rewrites the code, with a retry limit.
- **A skeptical Auditor.** A second agent checks for overfitting, data leakage, over-aggressive cleaning, misleading metrics and claims that the numbers do not support. It can send the work back to the code or to the plan, for at most 3 review rounds.
- **Charts for non-experts.** Each run makes 2 to 4 charts (bar, histogram, line, scatter or pie) with plain-English titles, readable labels, numbers on the chart and one explanatory sentence under it.
- **A readable report.** Summary with a one-line takeaway, what was done to the data, findings, model results, charts and limitations. Numbers are rounded and relationships are explained in words.
- **Live progress.** A workflow diagram shows the step the agents are on, and a progress panel shows a running timer, a step counter and the most recent finished steps.
- **Follow-up questions with memory.** After the report you can ask questions. The assistant answers from the saved analysis and your earlier questions, and never runs new code.
- **Downloads.** The report (Markdown), the Python code the agents wrote, and the cleaned CSV.
- **A built-in benchmark.** A script generates synthetic datasets, including ones with deliberately planted mistakes, and measures success rate and mistake detection.

## How It Works

The agents are connected as a LangGraph graph. This is the exact route a run can take (it matches the wiring in `backend/graph.py`).

```mermaid
flowchart TD
    S([Start]) -->|new analysis| L[Read the data<br/>summarises your CSV]
    S -.->|follow-up question| F[Follow-up Assistant<br/>answers questions]
    L --> P[Planner<br/>writes the plan]
    P -->|plan ready| H{{You approve<br/>approve or give feedback}}
    H -->|changes requested| P
    H -->|approved| D[Data Scientist<br/>writes and runs the code]
    D -->|code ran| A[Auditor<br/>checks the work]
    D -.->|every attempt crashed| E([Finish])
    A -->|fix the code| D
    A -->|plan was the problem| P
    A -->|approved, or 3 rounds used| R[Report Writer<br/>explains the results]
    R --> E
    F --> E
```

1. **Read the data.** The CSV is loaded and summarised: row and column counts, column types, missing values, duplicate rows, value shares for columns with few distinct values, and a few sample values. The agents work from this summary, never from the whole file.
2. **Plan.** The Planner turns your goal and the summary into a short step-by-step plan: how to clean the data, whether a prediction model is needed, which column to predict, which columns must stay out of the model, and which charts to draw.
3. **Approve.** The run pauses (a LangGraph human-in-the-loop interrupt). You approve the plan or type what you want changed, and the Planner writes a new one.
4. **Do the work.** The Data Scientist writes a Python script that follows the plan, runs it in a temporary folder with a time limit, and rewrites it if it crashes.
5. **Audit.** The Auditor reviews the printed results and returns a structured verdict: approved or rejected, with specific complaints and who should fix them (the code or the plan).
6. **Report.** If the Auditor approves, or 3 review rounds have been used, the Report Writer turns the checked results into a plain-English report. If problems were still unresolved, a warning is added at the top.
7. **Follow up.** Questions asked after the report skip the analysis and go straight to the Follow-up Assistant.

## The Three Agents

Each agent has one narrow job and its own short prompt in `backend/prompts/`.

| Agent | Job | Input | Output |
|---|---|---|---|
| **Planner** | Writes the plan | Your goal and the dataset summary (never the full data) | A structured plan (a Pydantic schema) |
| **Data Scientist** | Does the work | The approved plan | Python code, a cleaning log, charts, cleaned data and model scores |
| **Auditor** | Checks the work, never produces analysis | The code, its output and the plan | A structured verdict: approved or rejected, complaints, who should fix them |

Two helper steps complete the graph: the **Report Writer** (`finalize_report`) and the **Follow-up Assistant** (`followup`). There is no manager agent. The routing is plain LangGraph logic (conditional edges).

**What the Auditor looks for:**

- Overfitting (training score far above test score)
- Data leakage (a column that secretly contains the answer, or preparation done before the train/test split)
- Misleading metrics (for example high accuracy on a very imbalanced target)
- Duplicate rows shared between the training and test sets
- Over-aggressive cleaning (too many rows deleted, other than exact duplicates)
- Numbers in the report that do not match the printed output
- Claims that one thing *causes* another when the data only shows they go together

## The Shared State

All agents read and write one shared "whiteboard" (`backend/state.py`). A LangGraph checkpointer keeps it between steps, which is what makes the approval pause and the follow-up questions work.

| Field | What it holds |
|---|---|
| `user_goal` | The goal you typed |
| `dataset_path`, `dataset_profile` | The file location and the small summary of it |
| `plan` | The step-by-step plan |
| `human_feedback` | What you typed if you did not approve the plan |
| `cleaning_log` | One line per change made to the data |
| `code_history` | Every script written, with its output and errors |
| `charts` | File paths of the saved charts |
| `model_results` | Training and test scores |
| `audit_verdicts` | One verdict per review round |
| `report_draft`, `final_report` | The report text |
| `conversation_memory` | Earlier follow-up questions and answers (new items are appended) |
| `followup_question` | The question being asked now (empty means a normal analysis) |

## Security and Privacy

- **Generated code is run, so it is sandboxed.** Each script runs in a separate subprocess, in a temporary folder, with a time limit. This is a basic sandbox, not a full container (see [Known Limitations](#known-limitations)).
- **Your data goes to Google.** The dataset summary and the printed output are sent to the Gemini API. On the free tier, Google may use submitted data to improve its products. Do not upload files that contain private or sensitive information.
- **The agents never see the whole file.** They get a summary and a few sample values, and the code works on the file locally.
- **The AI can be wrong.** The report only quotes numbers printed by the code, and the Auditor checks the work, but you should verify important results yourself.
- **No medical, legal or investment advice.** This is a learning and portfolio project.
- **Secrets stay out of Git.** The API key is read from an environment variable, and `.env` is in `.gitignore`.
- **Limits protect the free quota.** File size is capped, and every agent step has a retry limit so nothing can loop forever.

## Evaluation

The benchmark is in `backend/eval/`. It generates 16 synthetic datasets with a fixed random seed, runs the real graph on each one (approving every plan automatically), and records what happened. Nothing is downloaded, and anyone can reproduce the files exactly.

**Three suites:**

| Suite | Datasets | Purpose |
|---|---|---|
| Success | 8 normal datasets (house prices, churn, used cars, exam scores, loans, salaries, online orders, bike rentals) with missing values and some duplicates | Does the system produce an approved report? |
| Planted mistakes | 5 datasets with one deliberate mistake each: a leaked column, a very rare positive class, every row duplicated 5 times, only 25 rows, and random noise with 40 columns | Does the system notice the mistake? The prompts were tuned using these. |
| Holdout | 3 fresh datasets the prompts were never tuned on: a column only known after the outcome, an ID number assigned in decision order, and a 3-class target where one class is 93% of the rows | An honest check on unseen mistakes |

### Results: success suite

"Before" is one run per dataset on the first version of the prompts. "After" is two runs per dataset after the fixes described in [Problems and Fixes](#problems-and-fixes).

| Metric | Before (8 runs) | After (16 runs) |
|---|---|---|
| Report produced without crashing | 8 of 8 | 16 of 16 |
| Approved by the Auditor | 5 of 8 | 16 of 16 |
| Approved in the first review round | 1 of 8 | 11 of 16 |
| Finished with an "unresolved issues" warning | 3 of 8 | 0 of 16 |
| Average review rounds | 2.6 | 1.4 |
| Average code attempts | 2.9 | 2.0 |
| Average run time | 51s | 71s |

The after runs are slower on average partly because of the extra checks and partly because of occasional slow Google responses.

### Results: planted mistakes (prompts were tuned on these)

| Metric | Result |
|---|---|
| Planted mistakes noticed anywhere (plan, cleaning log, Auditor complaints or report), 5 types x 2 runs | 10 of 10 |
| Planted mistakes the Auditor itself flagged | 6 of 10 |
| Missed mistakes that also scored suspiciously high (0.98 or more) | 0 of 10 |

An earlier planted-mistake run is not reported because prompts were edited while it was running, which mixed old and new rules. There is no clean "before" number for this suite.

### Results: holdout suite (never tuned on)

| Metric | Result |
|---|---|
| Planted mistakes noticed anywhere, 3 types x 2 runs | 6 of 6 |
| Planted mistakes the Auditor itself flagged | 1 of 6 |
| Missed mistakes that also scored suspiciously high (0.98 or more) | 0 of 6 |
| Runs that ended with an "unresolved issues" warning | 3 of 6 |

In both leak datasets the Planner removed the leaked column before any code was written, so the Auditor was never tested on finding a leak by itself. Test scores of 0.62 to 0.68 confirm the leaked columns never reached the model.

### How to read these numbers

- **"Noticed" is decided by keyword matching** in four places (the plan, the cleaning log, the Auditor's complaints and the report). It can be too generous, so the stricter number is the one for the Auditor alone. Reading the complaints by hand, a few of the Auditor's flags were for a nearby symptom rather than the planted cause.
- **The datasets are synthetic** and small, and AI results vary from run to run. These numbers show a trend on this benchmark, not a guarantee on any file.
- **One holdout run took 6173 seconds** because of a stall (a sleeping laptop or a hung request). Timing averages above are for the success suite only.
- **An error-retry path exists.** A run that hits a temporary Google error (for example a 504 timeout) is retried once after a wait, so such a run is not counted as a system failure.

## Problems and Fixes

What the benchmark found, and what changed because of it.

**1. The agents' own rules clashed.** The Data Scientist was told to describe relationships as "go together". The Auditor was told to reject claims of causation, and it rejected that exact wording. One dataset was rejected three times for it. *Fix:* the Auditor's rule now lists which verbs count as a causal claim and which wordings are fine, and it also checks that a described direction matches the sign of the printed correlation.

**2. Models memorised the data on the first try.** In 3 of 8 early runs the first model scored 1.0000 on training data and about 0.7 on new data, so the Auditor had to send it back. *Fix:* the Data Scientist now limits model complexity from the start (for example a maximum tree depth) and aims for a small gap between train and test scores.

**3. Correct cleaning was penalised.** Removing exact duplicate rows is right, but the Auditor complained that "more than 20 percent of the rows were dropped". *Fix:* exact duplicates are exempt from the 20 percent limit in both the Auditor's and the Planner's rules.

**4. The Planner could not see duplicates or imbalance.** The dataset summary had no duplicate count and no class shares, so the Planner could not plan around them. *Fix:* the summary now includes the number of duplicate rows and the share of each value for columns with few distinct values, and the Planner has a rule to use them.

**5. A perfect score was blamed on the wrong cause.** With 99% accuracy but zero rare cases found, the Auditor said "data leakage". The real cause was class imbalance. With duplicated rows it also said leakage. *Fix:* the Auditor now checks for imbalance and duplicates before suspecting leakage, and the Data Scientist prints the class counts, confusion matrix and the rare class's precision and recall.

**6. The model copied "r2" from an example.** The results line said the metric was `r2` for classification tasks because the prompt's example used it. The Auditor caught the mismatch every time, at the cost of extra rounds. *Fix:* the prompt now shows one example for each metric and says to match the metric to what the code computed.

**7. Raw statistics were confusing.** The first reports quoted six-decimal correlations with no explanation. *Fix:* numbers are rounded, and every correlation is printed as a plain sentence saying which way it goes and how strong it is.

**8. Charts were hard to read.** An early report used a box plot that most people cannot read. *Fix:* the prompts now ask for simple charts with plain titles, readable labels, numbers on the chart and one sentence of explanation.

**9. A benchmark run was contaminated.** Prompts were edited while a benchmark was running, so some runs used old rules and some used new ones. *Fix:* that run was thrown out, and the rule going forward is to freeze all prompts during a run and keep a separate holdout set.

**10. A deprecated Streamlit function.** `st.components.v1.html` printed a warning on every redraw. *Fix:* the diagram is now drawn with `st.iframe`.

## Known Limitations

- **The Auditor's own leak detection is not proven.** In the holdout tests the Planner removed the leaked columns first. A direct test of the Auditor on leaked columns is still to do.
- **Half of the holdout runs ended with a warning.** Two of the three holdout types (the 3-class imbalance in particular) were hard to finish cleanly within 3 review rounds.
- **The benchmark is small and synthetic.** 16 datasets, with one or two runs each, generated by code. It shows a trend, not a guarantee.
- **The sandbox is basic.** A subprocess with a timeout is not the same as a locked-down container. Do not run it on a shared server with untrusted users. A Docker sandbox is a planned improvement.
- **Memory is in-process.** The checkpointer keeps state in memory, so a server restart clears all past analyses.
- **Follow-ups explain, they do not compute.** The Follow-up Assistant never runs new code. A question that needs a new calculation (for example "what about only first-class women?") needs a new analysis.
- **Free-tier limits.** Gemini's free tier has rate limits and occasional slow or timed-out responses, so long runs can be slow or fail until the limit resets.
- **Clicking during a run restarts the page.** Streamlit reruns the script on every click, so the page asks you not to click while a run is in progress.
- **Small tabular data and simple models only.** There is no deep learning, no images or text analysis, and files are capped in size. CSV only, with no Excel support yet.

## Background

I built this to learn two things at once: how a multi-agent system works when you write every step yourself, and how a data analysis should be checked before it can be trusted. A few of the design choices:

- **Exactly three agents.** Each has one narrow job and a short prompt. Routing is plain graph logic, not another agent.
- **Check, do not trust.** A language model can invent a number. So the report may only quote numbers printed by code, and a separate agent audits the work.
- **A human in the loop.** The user approves the plan before any code runs.
- **Hard limits everywhere.** Retry limits and a "finish with a warning" fallback mean the system cannot loop forever.
- **Measure, then fix.** Prompt changes were driven by a benchmark, not by guesses, and a holdout set was kept to avoid fooling myself.
- **Swappable model.** The model name lives in one config setting.

## Install

You need Python 3 and a free Gemini API key from [Google AI Studio](https://aistudio.google.com/). The commands below are for Windows PowerShell. On macOS or Linux, use `source venv/bin/activate` instead of the activation line.

```powershell
git clone https://github.com/Aryaman-Singh0912/Agentic-AI-Autoanalyst-Project.git
cd Agentic-AI-Autoanalyst-Project

python -m venv venv
.\venv\Scripts\Activate.ps1

pip install -r requirements.txt
```

Copy `.env.example` to `.env` and add your key (never commit this file):

```
GOOGLE_API_KEY=your-key-here
```

## Usage

From the project root, with the virtual environment active:

```powershell
py -m streamlit run frontend/app.py
```

Then open the address Streamlit prints (usually http://localhost:8501) and follow the steps on the page:

1. Upload a CSV and type a goal (or leave it blank and let the Planner suggest one).
2. Read the plan and click approve, or type what you want changed.
3. Watch the live progress. Do not click anything until it finishes.
4. Read the report, look at the charts and download what you need.
5. Ask follow-up questions in the box at the bottom of the page.

**Example goals to try on the Titanic dataset:**

- "I want to understand what factors affected whether a passenger survived."
- "Which kinds of passengers paid the highest fares, and does fare go with survival?"

**Follow-up questions that work** (they are answered from the saved analysis):

- "Why is the training score higher than the test score, and is that a problem?"
- "Which columns did you keep out of the model, and why?"

**Follow-up questions that need a new analysis** (the assistant will say so):

- "What was the survival rate for women in first class?"

## Running the Benchmark

From the project root, with the virtual environment active and your API key in `.env`:

```powershell
# 1. create the 16 synthetic datasets (once; the random seed is fixed)
py backend/eval/make_datasets.py

# 2. run a suite
py -m backend.eval.run_eval --suite success
py -m backend.eval.run_eval --suite planted
py -m backend.eval.run_eval --suite holdout

# 3. or run just one dataset to test the setup
py -m backend.eval.run_eval --only planted_leak
```

| Option | What it does |
|---|---|
| `--suite success / planted / holdout / all` | Which group of datasets to run. `all` means success plus planted, and never includes the holdout set. |
| `--only name1 name2` | Run only the named datasets. |
| `--repeats 2` | Run each dataset this many times, since results vary. |
| `--pause 30` | Seconds to wait between runs, to stay inside the free-tier limits. |
| `--retries 1` and `--wait 60` | Retry a run once after a temporary error such as a Google timeout. |

Each run saves a CSV of results and the generated reports in `backend/eval/results/`, and prints a summary table.

**Two rules for a fair benchmark:** do not edit any prompt while a run is in progress, and do not tune prompts on the holdout suite.

## Architecture

**Backend** (`backend/`, LangGraph + LangChain + Gemini):

- `graph.py` wires the nodes together and holds the routing logic (conditional edges).
- `state.py` defines the shared state.
- `agents/` contains one file per agent: `planner.py`, `data_scientist.py`, `auditor.py`, `reporter.py` and `followup.py`.
- `prompts/` holds one plain-text prompt file per agent, so behaviour can be changed without touching code.
- `tools/` holds the CSV profiler and the code sandbox.
- `eval/` holds the benchmark: the dataset generator and the runner.
- `config.py` holds every tunable number: the model name, retry limits and file size limits.

**Frontend** (`frontend/`, Streamlit):

- `app.py` is the entry point and page layout.
- `screens.py` has the upload and plan-approval screens.
- `live_run.py` streams the graph and draws the live progress panel with its running timer.
- `progress.py` draws the animated workflow diagram.
- `report_view.py` shows the report, charts, downloads and follow-up chat.
- `helpers.py` holds small shared helpers.

## Project Structure

```
Agentic-AI-Autoanalyst-Project/
├── backend/
│   ├── agents/
│   │   ├── planner.py
│   │   ├── data_scientist.py
│   │   ├── auditor.py
│   │   ├── reporter.py
│   │   └── followup.py
│   ├── prompts/             # one prompt file per agent
│   ├── tools/               # profiler.py, sandbox
│   ├── eval/
│   │   ├── make_datasets.py # generates the synthetic benchmark datasets
│   │   ├── run_eval.py      # runs the graph on each dataset and scores it
│   │   ├── datasets/        # generated CSVs and manifest.json
│   │   └── results/         # results CSVs and generated reports (gitignored)
│   ├── graph.py             # LangGraph wiring and routing
│   ├── state.py             # shared state
│   └── config.py            # model, retry limits, size limits
├── frontend/
│   ├── app.py               # Streamlit entry point
│   ├── screens.py
│   ├── live_run.py
│   ├── progress.py
│   ├── report_view.py
│   └── helpers.py
├── docs/screenshots/
├── uploads/                 # uploaded CSVs (gitignored)
├── workspace/               # temporary per-run folders (gitignored)
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Configuration

| Setting | Where | Description |
|---|---|---|
| `GOOGLE_API_KEY` | `.env` | Your Gemini API key. Never commit it. |
| `MODEL_NAME` | `backend/config.py` | Which Gemini model every agent uses. Change this one line to swap models. |
| `MAX_REJECTION_ROUNDS` | `backend/config.py` | How many times the Auditor can send work back (default 3). |
| `MAX_CSV_SIZE_MB` | `backend/config.py` | Largest CSV file accepted. |
| Code retry limit | `backend/config.py` | How many times the Data Scientist may rewrite crashing code. |

Agent behaviour is controlled by the plain-text files in `backend/prompts/`, so changing a rule does not need a code change.

## Maintainers

[@Aryaman-Singh0912](https://github.com/Aryaman-Singh0912)

## Contributing

Questions and bug reports: please open an issue. If you find a security problem in the tool itself, open an issue without posting exploit details.

## License

No license has been chosen for this project yet. All rights reserved by the repository owner.

(c) Aryaman-Singh0912
