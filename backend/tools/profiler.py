import os
import pandas as pd 
from backend.config import MAX_CSV_SIZE_MB

# The planner agent should never see the full data, it would be slow and blow past tier limits

def load_csv(file_path):
    size_mb = os.path.getsize(file_path) / (1024 * 1024)          # file size in bytes converted into megabytes 
    if size_mb > MAX_CSV_SIZE_MB:                                 # is the file bigger than the limit?
        raise ValueError(f"File is {size_mb:.1f} MB, limit is {MAX_CSV_SIZE_MB} MB")  # stop with an error message

    df = pd.read_csv(file_path)
    return df

def profile_dataframe(df): 
    profile = {                   
        "num_rows": df.shape[0],            # how many rows the table has (first number of shape)
        "num_columns": df.shape[1],         # how many columns it has (second number of shape)
        "duplicate_rows": int(df.duplicated().sum()),   # how many rows are exact copies of an earlier row
        "columns": [],                      # to be filled with one entry per column
    }

    for col in df.columns:                                   # repeat for every column name in the table
        col_info = {                                      
            "name": col,                                     # the column's name
            "dtype": str(df[col].dtype),                     # its data type, as plain text
            "missing": int(df[col].isna().sum()),            # how many empty cells
            "unique": int(df[col].nunique()),                # how many different values
            "samples": df[col].dropna().head(3).tolist(),    # first 3 non-empty values
        }

        if col_info["unique"] <= 10:                         # a column with few different values (like yes/no)
            shares = df[col].value_counts(normalize=True).head(5)
            col_info["value_shares"] = {str(k): round(float(v), 3) for k, v in shares.items()}   # share of rows per value

        if pd.api.types.is_numeric_dtype(df[col]):           #only continue if this column is made of numbers
            col_info["min"] = float(df[col].min())           # NEW: add a "min" key = smallest value
            col_info["max"] = float(df[col].max())           # NEW: add a "max" key = largest value
            col_info["mean"] = round(float(df[col].mean()), 2)  # NEW: add a "mean" key = average, rounded to 2 decimals

        profile["columns"].append(col_info)                  # runs for EVERY column: add this column's info to the list
    return profile 