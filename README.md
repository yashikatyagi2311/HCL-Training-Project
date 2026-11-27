
# Bank Customer Churn Analysis
Author: Yashika Tyagi | Roll No. 25003201001356

Python (pandas) + Oracle SQL + Power BI project (II Year Data Analyst, Project 8).

## Files
- churn_analysis.py   - builds the dataset, cleans it, computes churn rates, verifies totals, draws charts
- churn_oracle.sql    - Oracle DDL, load notes, views, analysis queries, checks
- bank_churn_raw.csv  - raw data with deliberate quality problems
- bank_churn_clean.csv- cleaned data (load this into Oracle / Power BI)

## How to run
1. `pip install pandas numpy matplotlib scikit-learn`
2. `python churn_analysis.py`  (creates the clean CSV, charts and results.json)
3. In Oracle SQL Developer run `churn_oracle.sql`, load `bank_churn_clean.csv` (SQL*Loader or Import wizard).
4. In Power BI Desktop import the CSV / Oracle tables and create the DAX measures from the report (Section 9).

## Using the real Kaggle file
Replace the "RAW DATA" block in churn_analysis.py with `raw = pd.read_csv("Churn_Modelling.csv")`
(drop RowNumber) - the cleaning, SQL and verification steps stay the same.
# HCL-Training-Project
data analysis project second year 

