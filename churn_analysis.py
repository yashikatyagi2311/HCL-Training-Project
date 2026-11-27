"""
Bank Customer Churn Analysis - Python part
Author : Yashika Tyagi (Roll No. 25003201001356)
Steps  : 1) build raw dataset  2) clean  3) EDA / churn rates  4) manual + SQL verification
         5) driver ranking  6) charts  -> results.json
"""
import json
import sqlite3
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "/home/claude/work"
rng = np.random.default_rng(2026)

# ------------------------------------------------------------------ 1. RAW DATA
# Synthetic dataset in the same shape as the public Kaggle "Bank Customer Churn" file.
N = 10000
geo = rng.choice(["France", "Germany", "Spain"], N, p=[0.50, 0.25, 0.25])
gender = rng.choice(["Male", "Female"], N, p=[0.55, 0.45])
age = np.clip(rng.normal(39, 10.5, N).round(), 18, 85).astype(int)
tenure = rng.integers(0, 11, N)
zero_bal = rng.random(N) < 0.36
balance = np.where(zero_bal, 0.0, rng.normal(120000, 30000, N).clip(3000, 250000)).round(2)
# Germany tends to hold larger balances
balance = np.where((geo == "Germany") & ~zero_bal, balance * 1.05, balance).round(2)
products = rng.choice([1, 2, 3, 4], N, p=[0.50, 0.46, 0.03, 0.01])
card = rng.choice([0, 1], N, p=[0.30, 0.70])
active = rng.choice([0, 1], N, p=[0.49, 0.51])
salary = rng.uniform(15000, 200000, N).round(2)
credit = np.clip(rng.normal(650, 96, N).round(), 350, 850).astype(int)

# churn probability built from realistic drivers (logistic)
z = (-3.0
     + 0.065 * (age - 38).clip(min=0)
     + 0.75 * (geo == "Germany")
     - 0.35 * (active == 1) * 1.6
     + 0.30 * (gender == "Female")
     + 2.3 * (products == 3) + 4.0 * (products == 4)
     + 0.45 * (products == 1) - 0.8 * (products == 2)
     + 0.30 * (balance > 0))
p = 1 / (1 + np.exp(-z))
exited = (rng.random(N) < p).astype(int)

surnames = ["Sharma", "Verma", "Singh", "Gupta", "Tyagi", "Khan", "Mehta", "Iyer", "Nair", "Reddy",
            "Das", "Joshi", "Patel", "Kapoor", "Malik", "Bose"]
raw = pd.DataFrame({
    "CustomerID": np.arange(15600001, 15600001 + N),
    "Surname": rng.choice(surnames, N),
    "CreditScore": credit, "Geography": geo, "Gender": gender, "Age": age,
    "Tenure": tenure, "Balance": balance, "NumOfProducts": products,
    "HasCrCard": card, "IsActiveMember": active, "EstimatedSalary": salary, "Exited": exited,
})

# inject realistic data-quality problems (documented in the report)
raw = raw.astype({"Geography": "object", "Age": "float"})
miss_geo = rng.choice(N, 150, replace=False)
raw.loc[miss_geo, "Geography"] = np.nan
bad_age = rng.choice(N, 40, replace=False)
raw.loc[bad_age[:15], "Age"] = rng.choice([5, 7, 12, 150, 199], 15)      # impossible ages
raw.loc[bad_age[15:25], "Age"] = np.nan                                  # missing age
dups = raw.sample(60, random_state=1)
raw = pd.concat([raw, dups], ignore_index=True)                          # duplicate rows
raw.to_csv(f"{OUT}/bank_churn_raw.csv", index=False)

# ------------------------------------------------------------------ 2. CLEANING
dq = {"raw_rows": int(len(raw))}
df = raw.copy()
dq["duplicate_rows_removed"] = int(df.duplicated().sum())
df = df.drop_duplicates().reset_index(drop=True)
dq["missing_geography"] = int(df["Geography"].isna().sum())
df["Geography"] = df["Geography"].fillna("Unknown")
bad = (df["Age"] < 18) | (df["Age"] > 92)
dq["age_outliers_invalid"] = int(bad.sum())
dq["age_missing"] = int(df["Age"].isna().sum())
df = df[~bad & df["Age"].notna()].reset_index(drop=True)
df["Age"] = df["Age"].astype(int)
dq["zero_balance_customers_kept"] = int((df["Balance"] == 0).sum())
df["ZeroBalance"] = (df["Balance"] == 0).astype(int)
df["AgeBand"] = pd.cut(df["Age"], [17, 29, 39, 49, 59, 120],
                       labels=["18-29", "30-39", "40-49", "50-59", "60+"])
df["BalanceBand"] = np.where(df["Balance"] == 0, "Zero balance", "Has balance")
dq["clean_rows"] = int(len(df))
df.to_csv(f"{OUT}/bank_churn_clean.csv", index=False)

# ------------------------------------------------------------------ 3. KPIs / CHURN RATES
overall = df["Exited"].mean() * 100
kpi = {
    "total_customers": int(len(df)),
    "churned": int(df["Exited"].sum()),
    "churn_rate": round(overall, 2),
    "avg_age_churned": round(df.loc[df.Exited == 1, "Age"].mean(), 1),
    "avg_age_retained": round(df.loc[df.Exited == 0, "Age"].mean(), 1),
    "avg_balance": round(df["Balance"].mean(), 0),
    "active_share": round(df["IsActiveMember"].mean() * 100, 1),
}

def rate_table(col):
    g = df.groupby(col, observed=True)["Exited"].agg(["count", "sum", "mean"])
    g["mean"] = (g["mean"] * 100).round(2)
    g.columns = ["customers", "churned", "churn_rate"]
    return g

tabs = {c: rate_table(c) for c in
        ["AgeBand", "Geography", "NumOfProducts", "IsActiveMember", "Gender", "BalanceBand"]}

# ------------------------------------------------------------------ 4. VERIFICATION
# (a) manual loop recount for 3 segments  (b) SQL recount (SQLite stand-in for Oracle)
con = sqlite3.connect(":memory:")
df.drop(columns=["AgeBand"]).to_sql("customers", con, index=False)

def manual(pred):
    tot = ch = 0
    for r in df.itertuples():
        if pred(r):
            tot += 1
            ch += r.Exited
    return tot, ch, round(ch / tot * 100, 2)

checks = [
    ("Geography = Germany", lambda r: r.Geography == "Germany",
     "SELECT COUNT(*), SUM(Exited) FROM customers WHERE Geography='Germany'"),
    ("Age band 50-59", lambda r: 50 <= r.Age <= 59,
     "SELECT COUNT(*), SUM(Exited) FROM customers WHERE Age BETWEEN 50 AND 59"),
    ("NumOfProducts = 3 or 4", lambda r: r.NumOfProducts >= 3,
     "SELECT COUNT(*), SUM(Exited) FROM customers WHERE NumOfProducts>=3"),
]
verify = []
for name, pred, sql in checks:
    t, c, r = manual(pred)
    st, sc = con.execute(sql).fetchone()
    # pandas
    if name.startswith("Geo"):
        pm = df[df.Geography == "Germany"]
    elif name.startswith("Age"):
        pm = df[df.Age.between(50, 59)]
    else:
        pm = df[df.NumOfProducts >= 3]
    verify.append({
        "segment": name, "manual_customers": t, "manual_churned": c, "manual_rate": r,
        "sql_customers": int(st), "sql_churned": int(sc), "sql_rate": round(sc / st * 100, 2),
        "pandas_customers": int(len(pm)), "pandas_churned": int(pm.Exited.sum()),
        "pandas_rate": round(pm.Exited.mean() * 100, 2),
        "match": bool(t == st == len(pm) and c == sc == pm.Exited.sum()),
    })
# overall reconciliation CSV vs SQL
sql_total, sql_ch = con.execute("SELECT COUNT(*), SUM(Exited) FROM customers").fetchone()
recon = {"csv_rows": int(len(df)), "sql_rows": int(sql_total),
         "csv_churned": int(df.Exited.sum()), "sql_churned": int(sql_ch)}

# ------------------------------------------------------------------ 5. DRIVERS
# (i) churn-rate spread across levels; (ii) logistic-regression standardised coefficients
spread = {}
for label, col in [("Number of products", "NumOfProducts"), ("Age band", "AgeBand"),
                   ("Geography", "Geography"), ("Active membership", "IsActiveMember"),
                   ("Gender", "Gender"), ("Zero balance", "ZeroBalance"),
                   ("Has credit card", "HasCrCard")]:
    t = df.groupby(col, observed=True)["Exited"].mean() * 100
    t = t[df.groupby(col, observed=True).size() >= 100]   # ignore tiny groups
    spread[label] = round(float(t.max() - t.min()), 1)
spread = dict(sorted(spread.items(), key=lambda kv: -kv[1]))

from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
X = pd.get_dummies(df[["Age", "NumOfProducts", "IsActiveMember", "Balance", "CreditScore",
                       "Tenure", "Geography", "Gender"]], drop_first=True).astype(float)
Xs = StandardScaler().fit_transform(X)
lr = LogisticRegression(max_iter=1000).fit(Xs, df.Exited)
coef = pd.Series(lr.coef_[0], index=X.columns).sort_values(key=abs, ascending=False)
coef = coef.round(3).to_dict()
acc = round(lr.score(Xs, df.Exited) * 100, 1)

# ------------------------------------------------------------------ 6. CHARTS
NAVY, TEAL, ORANGE, GREY = "#1F3A5F", "#2A9D8F", "#E76F51", "#8D99AE"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})

def bar(ax, tbl, title, colour=TEAL, xlabel=""):
    x = [str(i) for i in tbl.index]
    b = ax.bar(x, tbl["churn_rate"], color=colour)
    ax.axhline(overall, color=ORANGE, ls="--", lw=1)
    ax.set_title(title, fontweight="bold", loc="left")
    ax.set_ylabel("Churn rate (%)")
    ax.set_xlabel(xlabel)
    for r in b:
        ax.text(r.get_x() + r.get_width() / 2, r.get_height() + 0.4, f"{r.get_height():.1f}%",
                ha="center", fontsize=8)

def single(fname, tbl, title, xlabel):
    fig, ax = plt.subplots(figsize=(5.2, 3.0))
    bar(ax, tbl, title, TEAL, xlabel)
    fig.tight_layout()
    fig.savefig(f"{OUT}/{fname}", dpi=200)
    plt.close(fig)

single("c_age.png", tabs["AgeBand"], "Churn rate by age band", "Age band")
single("c_geo.png", tabs["Geography"].drop(index="Unknown", errors="ignore"), "Churn rate by geography", "Country")
single("c_prod.png", tabs["NumOfProducts"], "Churn rate by number of products", "Products held")
act = tabs["IsActiveMember"].copy()
act.index = ["Inactive", "Active"]
single("c_active.png", act, "Churn rate by membership activity", "")

fig, ax = plt.subplots(figsize=(5.2, 3.0))
ks = list(spread.keys())[::-1]
ax.barh(ks, [spread[k] for k in ks], color=[ORANGE if k in list(spread)[:3] else GREY for k in ks])
ax.set_title("Driver strength (churn-rate spread, pts)", fontweight="bold", loc="left")
for i, k in enumerate(ks):
    ax.text(spread[k] + 0.5, i, f"{spread[k]}", va="center", fontsize=8)
fig.tight_layout(); fig.savefig(f"{OUT}/c_drivers.png", dpi=200); plt.close(fig)

# dashboard preview (one page)
fig = plt.figure(figsize=(11, 6.6))
fig.patch.set_facecolor("#F4F6F8")
fig.text(0.02, 0.955, "Bank Customer Churn Dashboard", fontsize=16, fontweight="bold", color=NAVY)
fig.text(0.02, 0.918, "Prepared by Yashika Tyagi | Roll No. 25003201001356", fontsize=9, color="#555")
cards = [("Customers", f"{kpi['total_customers']:,}"), ("Churned", f"{kpi['churned']:,}"),
         ("Churn rate", f"{kpi['churn_rate']}%"), ("Avg age (churned)", f"{kpi['avg_age_churned']}"),
         ("Avg balance", f"{int(kpi['avg_balance']):,}"), ("Active members", f"{kpi['active_share']}%")]
for i, (t, v) in enumerate(cards):
    x = 0.02 + i * 0.163
    fig.patches.append(plt.Rectangle((x, 0.78), 0.15, 0.10, transform=fig.transFigure,
                                     fc="white", ec="#D0D5DB"))
    fig.text(x + 0.075, 0.855, t, ha="center", fontsize=8, color="#555")
    fig.text(x + 0.075, 0.803, v, ha="center", fontsize=15, fontweight="bold", color=NAVY)
gs = fig.add_gridspec(2, 3, left=0.05, right=0.98, bottom=0.08, top=0.72, wspace=0.3, hspace=0.55)
bar(fig.add_subplot(gs[0, 0]), tabs["AgeBand"], "By age band")
bar(fig.add_subplot(gs[0, 1]), tabs["Geography"].drop(index="Unknown", errors="ignore"), "By country")
bar(fig.add_subplot(gs[0, 2]), tabs["NumOfProducts"], "By products held")
bar(fig.add_subplot(gs[1, 0]), act, "By activity")
bar(fig.add_subplot(gs[1, 1]), tabs["Gender"], "By gender")
ax = fig.add_subplot(gs[1, 2])
ax.pie([kpi["total_customers"] - kpi["churned"], kpi["churned"]], labels=["Retained", "Churned"],
       colors=[TEAL, ORANGE], autopct="%1.1f%%", startangle=90, textprops={"fontsize": 8})
ax.set_title("Overall split", fontweight="bold", loc="left")
fig.savefig(f"{OUT}/c_dashboard.png", dpi=200); plt.close(fig)

# ------------------------------------------------------------------ SAVE
res = {"dq": dq, "kpi": kpi, "verify": verify, "recon": recon, "spread": spread,
       "coef": coef, "lr_acc": acc,
       "tables": {k: v.reset_index().astype(str).to_dict("records") for k, v in tabs.items()}}
json.dump(res, open(f"{OUT}/results.json", "w"), indent=2, default=str)
print(json.dumps({"dq": dq, "kpi": kpi, "verify": verify, "recon": recon, "spread": spread, "acc": acc}, indent=1))
for k, v in tabs.items():
    print(k); print(v)
print(list(coef.items())[:5])
