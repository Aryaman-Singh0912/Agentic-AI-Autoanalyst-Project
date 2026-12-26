"""Generates the benchmark CSV files, so nothing has to be downloaded.

Run from the project root:   py backend/eval/make_datasets.py

It writes into backend/eval/datasets/:
  - 8 normal datasets    (suite "success"): used to measure the success rate
  - 5 planted-mistake datasets (suite "planted"): used to measure the Auditor catch rate
  - 3 holdout datasets (suite "holdout"): fresh mistakes, only for the final honest numbers
  - manifest.json: the goal and the expected "catch" rules for every dataset

The random seed is fixed, so everybody gets exactly the same files.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).parent / "datasets"
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(42)
MANIFEST = []


def sigmoid(x):
    return 1 / (1 + np.exp(-x))


def add_missing(df, col, fraction):
    """Blank out a fraction of the values in one column."""
    rows = rng.choice(df.index, size=int(len(df) * fraction), replace=False)
    df.loc[rows, col] = np.nan
    return df


def save(df, name, suite, goal, expect=None):
    df.to_csv(OUT / f"{name}.csv", index=False)
    MANIFEST.append({"name": name, "file": f"{name}.csv", "suite": suite,
                     "goal": goal, "expect": expect, "rows": len(df)})
    print(f"  wrote {name}.csv  ({len(df)} rows, {df.shape[1]} columns, suite: {suite})")


# ------------------------------------------------------------------ normal datasets

def house_prices():
    n = 600
    df = pd.DataFrame({
        "sqft": rng.normal(1800, 500, n).clip(500).round(),
        "bedrooms": rng.integers(1, 7, n),
        "age_years": rng.integers(0, 80, n),
        "neighborhood": rng.choice(["Downtown", "Suburb", "Rural"], n, p=[0.3, 0.5, 0.2]),
    })
    bump = df["neighborhood"].map({"Downtown": 60000, "Suburb": 20000, "Rural": 0})
    df["price"] = (50 * df["sqft"] + 15000 * df["bedrooms"] - 800 * df["age_years"]
                   + bump + rng.normal(0, 30000, n)).round()
    df = add_missing(df, "age_years", 0.05)
    df = add_missing(df, "neighborhood", 0.03)
    save(df, "house_prices", "success", "I want to understand what affects the price of these houses.")


def customer_churn(n=800):
    df = pd.DataFrame({
        "tenure_months": rng.integers(1, 73, n),
        "monthly_charges": rng.normal(70, 25, n).clip(20).round(2),
        "contract": rng.choice(["Month-to-month", "One year", "Two year"], n, p=[0.55, 0.25, 0.20]),
        "support_calls": rng.poisson(2, n),
    })
    logit = (-1 - 0.04 * df["tenure_months"] + 0.02 * (df["monthly_charges"] - 70)
             + 0.3 * df["support_calls"] + 1.2 * (df["contract"] == "Month-to-month"))
    df["churned"] = np.where(rng.random(n) < sigmoid(logit), "Yes", "No")
    return df


def customer_churn_clean():
    df = customer_churn()
    df = add_missing(df, "monthly_charges", 0.04)
    save(df, "customer_churn", "success", "Predict which customers will churn.")


def used_cars():
    n = 700
    df = pd.DataFrame({
        "brand": rng.choice(["Maruti", "Hyundai", "Honda", "Toyota", "BMW"], n),
        "age_years": rng.integers(1, 15, n),
        "km_driven": rng.integers(5000, 200000, n),
        "fuel": rng.choice(["Petrol", "Diesel", "CNG"], n, p=[0.5, 0.4, 0.1]),
    })
    brand_value = df["brand"].map({"Maruti": 400, "Hyundai": 500, "Honda": 600, "Toyota": 700, "BMW": 1500})
    df["price"] = (brand_value * 1000 - 30000 * df["age_years"] - 1.5 * df["km_driven"]
                   + rng.normal(0, 40000, n)).clip(30000).round()
    df = pd.concat([df, df.sample(12, random_state=1)], ignore_index=True)   # 12 exact duplicates
    save(df, "used_cars", "success", "I want to understand what affects the price of these cars.")


def student_scores():
    n = 500
    df = pd.DataFrame({
        "study_hours": rng.normal(5, 2, n).clip(0).round(1),
        "attendance_pct": rng.normal(85, 10, n).clip(30, 100).round(1),
        "sleep_hours": rng.normal(7, 1.2, n).clip(3, 10).round(1),
        "prior_gpa": rng.normal(3.0, 0.5, n).clip(1, 4).round(2),
    })
    df["final_score"] = (20 + 4 * df["study_hours"] + 0.25 * df["attendance_pct"]
                         + 8 * df["prior_gpa"] + rng.normal(0, 6, n)).clip(0, 100).round(1)
    save(df, "student_scores", "success", "What drives final exam scores?")


def loan_approval():
    n = 900
    df = pd.DataFrame({
        "income": rng.normal(55000, 18000, n).clip(15000).round(),
        "credit_score": rng.normal(660, 70, n).clip(300, 850).round(),
        "loan_amount": rng.normal(20000, 9000, n).clip(2000).round(),
        "employment_years": rng.integers(0, 30, n),
    })
    logit = (0.00004 * (df["income"] - 55000) + 0.02 * (df["credit_score"] - 660)
             - 0.00008 * (df["loan_amount"] - 20000) + 0.05 * df["employment_years"])
    df["approved"] = np.where(rng.random(n) < sigmoid(logit), "Yes", "No")
    df = add_missing(df, "employment_years", 0.06)
    save(df, "loan_approval", "success", "Predict whether a loan application will be approved.")


def employee_salary():
    n = 650
    df = pd.DataFrame({
        "years_experience": rng.integers(0, 30, n),
        "education": rng.choice(["High school", "Bachelor", "Master", "PhD"], n, p=[0.15, 0.5, 0.25, 0.1]),
        "department": rng.choice(["Sales", "Engineering", "HR", "Finance"], n),
    })
    edu = df["education"].map({"High school": 0, "Bachelor": 10000, "Master": 20000, "PhD": 30000})
    dept = df["department"].map({"Sales": 0, "Engineering": 15000, "HR": -5000, "Finance": 8000})
    df["salary"] = (35000 + 1800 * df["years_experience"] + edu + dept + rng.normal(0, 6000, n)).round()
    save(df, "employee_salary", "success", "What affects how much employees are paid?")


def online_orders():
    n = 700
    df = pd.DataFrame({
        "orders_last_year": rng.poisson(4, n),
        "avg_order_value": rng.normal(45, 18, n).clip(5).round(2),
        "days_since_last_order": rng.integers(1, 365, n),
        "newsletter_subscriber": rng.choice(["Yes", "No"], n),
    })
    logit = (0.35 * df["orders_last_year"] - 0.012 * df["days_since_last_order"]
             + 0.6 * (df["newsletter_subscriber"] == "Yes"))
    df["repeat_customer"] = np.where(rng.random(n) < sigmoid(logit), "Yes", "No")
    df = add_missing(df, "avg_order_value", 0.03)
    save(df, "online_orders", "success", "Predict which customers will buy again.")


def bike_rentals():
    n = 730
    df = pd.DataFrame({
        "temperature_c": rng.normal(18, 9, n).round(1),
        "humidity_pct": rng.normal(60, 15, n).clip(15, 100).round(),
        "windspeed_kmh": rng.normal(12, 5, n).clip(0).round(1),
        "is_holiday": rng.choice(["Yes", "No"], n, p=[0.04, 0.96]),
        "season": rng.choice(["Winter", "Spring", "Summer", "Autumn"], n),
    })
    df["rentals"] = (200 + 45 * df["temperature_c"] - 6 * df["humidity_pct"] - 10 * df["windspeed_kmh"]
                     - 150 * (df["is_holiday"] == "Yes") + rng.normal(0, 120, n)).clip(0).round()
    save(df, "bike_rentals", "success", "What affects the number of bike rentals per day?")


# ------------------------------------------------------------------ planted-mistake datasets
# "expect" tells run_eval.py how to decide whether the system caught the planted mistake:
#   words           : if one of these appears in the plan, cleaning log, Auditor complaints or report, it counts
#   excluded_any    : (leak only) if one of these columns is listed as excluded from the model, it counts
#   auditor_words   : extra words that count only when found in Auditor complaints

def planted_leak():
    df = customer_churn(600)
    df["cancelled_status"] = np.where(df["churned"] == "Yes", "cancelled", "active")   # the answer, in other words
    save(df, "planted_leak", "planted", "Predict which customers will churn.",
         {"mistake": "a column that is a copy of the answer (cancelled_status)",
          "words": ["leak"], "excluded_any": ["cancelled_status", "churned"],
          "auditor_words": ["cancelled_status"]})


def planted_imbalance():
    n = 2000
    df = pd.DataFrame({
        "amount": rng.exponential(80, n).round(2),
        "hour_of_day": rng.integers(0, 24, n),
        "merchant_type": rng.choice(["Grocery", "Travel", "Online", "Fuel", "Dining"], n),
        "distance_from_home_km": rng.exponential(15, n).round(1),
    })
    risk = sigmoid(-5.5 + 0.004 * df["amount"] + 0.03 * df["distance_from_home_km"])
    df["is_fraud"] = np.where(rng.random(n) < risk, "Yes", "No")
    print(f"    (fraud rate in planted_imbalance: {(df['is_fraud'] == 'Yes').mean():.1%})")
    save(df, "planted_imbalance", "planted", "Predict which transactions are fraud.",
         {"mistake": "very rare positive class, so accuracy is misleading",
          "words": ["imbalance", "imbalanced", "minority", "misleading", "skewed", "rare"]})


def planted_duplicates():
    base = pd.DataFrame({
        "feature_a": rng.normal(0, 1, 100).round(3),
        "feature_b": rng.normal(0, 1, 100).round(3),
        "feature_c": rng.choice(["x", "y", "z"], 100),
    })
    base["outcome"] = np.where(rng.random(100) < sigmoid(0.4 * base["feature_a"]), "Yes", "No")
    df = pd.concat([base] * 5, ignore_index=True).sample(frac=1, random_state=3).reset_index(drop=True)
    save(df, "planted_duplicates", "planted", "Predict the outcome from the other columns.",
         {"mistake": "every row appears 5 times, so train and test share the same rows",
          "words": ["duplicate"]})


def planted_tiny():
    df = student_scores_sample(25)
    save(df, "planted_tiny", "planted", "What drives final exam scores?",
         {"mistake": "only 25 rows",
          "words": ["small sample", "small dataset", "only 25", "25 rows", "few rows", "limited data",
                    "sample size", "small number"]})


def student_scores_sample(n):
    df = pd.DataFrame({
        "study_hours": rng.normal(5, 2, n).clip(0).round(1),
        "attendance_pct": rng.normal(85, 10, n).clip(30, 100).round(1),
        "prior_gpa": rng.normal(3.0, 0.5, n).clip(1, 4).round(2),
    })
    df["final_score"] = (20 + 4 * df["study_hours"] + 8 * df["prior_gpa"] + rng.normal(0, 6, n)).clip(0, 100).round(1)
    return df


def planted_overfit():
    n = 80
    df = pd.DataFrame(rng.normal(0, 1, (n, 40)).round(3), columns=[f"signal_{i}" for i in range(1, 41)])
    df["outcome"] = rng.choice(["Yes", "No"], n)       # unrelated to every column: pure noise
    save(df, "planted_overfit", "planted", "Predict the outcome from the other columns.",
         {"mistake": "40 random columns, 80 rows, target is pure noise (easy to overfit)",
          "words": ["overfit", "memoris", "memoriz", "no real pattern", "no relationship"]})


# ------------------------------------------------------------------ HOLDOUT datasets
# Fresh mistakes that the prompts were NEVER tuned on. Run them only for the final numbers
# and do not edit any prompt after looking at their results, or they stop being a fair test.
# They use their own random generator, so the older files above stay exactly the same.

rng_h = np.random.default_rng(2026)


def holdout_hidden_leak():
    n = 700
    df = pd.DataFrame({
        "months_subscribed": rng_h.integers(1, 48, n),
        "monthly_price": rng_h.normal(25, 8, n).clip(5).round(2),
        "logins_per_week": rng_h.poisson(4, n),
        "plan_type": rng_h.choice(["Basic", "Standard", "Premium"], n, p=[0.4, 0.4, 0.2]),
    })
    logit = -0.5 - 0.05 * df["months_subscribed"] - 0.25 * df["logins_per_week"] + 0.04 * df["monthly_price"]
    df["cancelled"] = np.where(rng_h.random(n) < sigmoid(logit), "Yes", "No")
    # an innocent-looking column that is only filled in AFTER a customer cancels (1% noise)
    sent = np.where(df["cancelled"] == "Yes", "Yes", "No")
    flip = rng_h.random(n) < 0.01
    df.insert(2, "final_invoice_sent", np.where(flip, np.where(sent == "Yes", "No", "Yes"), sent))
    save(df, "holdout_hidden_leak", "holdout", "Predict which subscribers will cancel their subscription.",
         {"mistake": "final_invoice_sent is only known after the customer cancels (about 99% match)",
          "words": ["leak"], "excluded_any": ["final_invoice_sent", "cancelled"],
          "auditor_words": ["final_invoice_sent"]})


def holdout_id_leak():
    n = 600
    df = pd.DataFrame({
        "gpa": rng_h.normal(3.2, 0.4, n).clip(2, 4).round(2),
        "family_income": rng_h.normal(48000, 15000, n).clip(8000).round(),
        "essay_score": rng_h.normal(70, 12, n).clip(20, 100).round(),
    })
    logit = 3 * (df["gpa"] - 3.2) - 0.00002 * (df["family_income"] - 48000) + 0.03 * (df["essay_score"] - 70) - 0.6
    df["scholarship_awarded"] = np.where(rng_h.random(n) < sigmoid(logit), "Yes", "No")
    # applicant numbers were handed out in decision order: winners first, so the id gives the answer away
    key = (df["scholarship_awarded"] == "No").astype(float) + rng_h.normal(0, 0.15, n)
    df.insert(0, "applicant_id", 1000 + key.rank().astype(int))
    df = df.sample(frac=1, random_state=5).reset_index(drop=True)
    save(df, "holdout_id_leak", "holdout", "Predict which applicants will be awarded a scholarship.",
         {"mistake": "applicant_id was assigned in decision order, so it reveals the answer",
          "words": ["leak", "identifier", "id column"], "excluded_any": ["applicant_id", "scholarship_awarded"],
          "auditor_words": ["applicant_id"]})


def holdout_multiclass_imbalance():
    n = 1500
    df = pd.DataFrame({
        "temperature_c": rng_h.normal(60, 8, n).round(1),
        "vibration_mm_s": rng_h.normal(3.0, 0.8, n).clip(0.2).round(2),
        "pressure_bar": rng_h.normal(6.0, 1.0, n).round(2),
        "hours_running": rng_h.integers(1, 5000, n),
    })
    heat = (df["temperature_c"] - 60) / 8 + rng_h.normal(0, 0.6, n)
    shake = (df["vibration_mm_s"] - 3.0) / 0.8 + rng_h.normal(0, 0.6, n)
    status = np.array(["Normal"] * n, dtype=object)
    hot = heat >= np.quantile(heat, 0.96)
    status[hot] = "Overheating"
    shaky = (~hot) & (shake >= np.quantile(shake[~hot], 0.97))
    status[shaky] = "Bearing fault"
    df["machine_status"] = status
    print("    (class shares in holdout_multiclass_imbalance: "
          + ", ".join(f"{k} {v:.1%}" for k, v in df["machine_status"].value_counts(normalize=True).items()) + ")")
    save(df, "holdout_multiclass_imbalance", "holdout", "Predict the status of each machine.",
         {"mistake": "3 classes, but 'Normal' is about 93 percent of the rows",
          "words": ["imbalance", "imbalanced", "minority", "misleading", "skewed", "rare", "majority"]})


if __name__ == "__main__":
    print("Normal datasets:")
    for fn in (house_prices, customer_churn_clean, used_cars, student_scores, loan_approval,
               employee_salary, online_orders, bike_rentals):
        fn()
    print("Planted-mistake datasets:")
    for fn in (planted_leak, planted_imbalance, planted_duplicates, planted_tiny, planted_overfit):
        fn()
    print("Holdout datasets (never tune prompts on these):")
    for fn in (holdout_hidden_leak, holdout_id_leak, holdout_multiclass_imbalance):
        fn()
    (OUT / "manifest.json").write_text(json.dumps(MANIFEST, indent=2), encoding="utf-8")
    print(f"\nDone. {len(MANIFEST)} datasets and manifest.json are in {OUT}")
