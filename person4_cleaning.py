# %% [markdown]
# ## STANDALONE SETUP (delete this whole cell when pasting into the shared notebook,
# ## because Person 3's cell already creates df_raw and df_cleaned there)

# %% Rebuild df_raw and df_cleaned exactly like Person 3
import numpy as np
import pandas as pd

df_raw = pd.read_csv("raw_recipes.csv")
df_cleaned = df_raw.copy()
df_cleaned = df_cleaned.drop_duplicates()
df_cleaned = df_cleaned.drop_duplicates(subset=["url"], keep="first")
df_cleaned = df_cleaned.drop_duplicates(subset=["title"], keep="first")

for col in ["prep_time", "cook_time", "kcal", "saturates", "fat", "carbs", "sugars",
            "fibre", "protein", "salt", "num_ingredients", "num_steps"]:
    ex = df_cleaned[col].astype(str).str.replace(",", "", regex=False).str.extract(r"(\d+\.?\d*)")[0]
    df_cleaned[col] = pd.to_numeric(ex, errors="coerce")

df_cleaned["difficulty"] = (df_cleaned["difficulty"].astype(str).str.strip().str.lower()
                            .replace({"nan": np.nan, "none": np.nan, "": np.nan}))

zero_mask = ((df_cleaned["kcal"] == 0) & (df_cleaned["fat"].fillna(0) == 0)
             & (df_cleaned["carbs"].fillna(0) == 0) & (df_cleaned["protein"].fillna(0) == 0))
df_cleaned.loc[zero_mask, ["kcal", "fat", "carbs", "protein"]] = np.nan

for col in ["kcal", "saturates", "fat", "carbs", "sugars", "fibre", "protein", "salt"]:
    df_cleaned[col] = df_cleaned[col].fillna(df_cleaned[col].median())
for col in ["prep_time", "cook_time", "num_ingredients", "num_steps"]:
    df_cleaned[col] = df_cleaned[col].fillna(int(round(df_cleaned[col].dropna().median())))

# %% END OF STANDALONE SETUP

# %% [markdown]
# ## iv. Before & After Cleaning Comparison (Person 4)
# Continues from Person 3's cell. Needs `df_raw` and `df_cleaned` to exist.

# %% Imports
import re
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# %% Step 1: Save the "before" snapshot (Person 3's output, before my fixes)
df_before = df_cleaned.copy()

# %% Step 2: Fix time columns (structural error)
# Bug: Person 3's regex kept only the FIRST number, so "1 hrs 20 mins" became 1.
# Decision: count only the active time before the word "plus".
# "25 mins plus 1 hr chilling" -> 25 (chilling/marinating is waiting, not working time).
def to_minutes(text):
    if pd.isna(text):
        return np.nan
    main = str(text).split("plus")[0]
    hours = re.search(r"(\d+\.?\d*)\s*hr", main)
    mins = re.search(r"(\d+\.?\d*)\s*min", main)
    if hours is None and mins is None:
        return np.nan
    h = float(hours.group(1)) if hours else 0.0
    m = float(mins.group(1)) if mins else 0.0
    return h * 60 + m

df_after = df_cleaned.copy()

# Rebuild from df_raw; the index is shared, so rows line up after Person 3's drops.
df_after["prep_time"] = df_raw.loc[df_after.index, "prep_time"].map(to_minutes)
df_after["cook_time"] = df_raw.loc[df_after.index, "cook_time"].map(to_minutes)

# prep_time: random missingness (8 rows) -> median is fine.
df_after["prep_time"] = df_after["prep_time"].fillna(df_after["prep_time"].median())
# cook_time: structural missingness (no-cook recipes) -> 0, NOT median.
df_after["cook_time"] = df_after["cook_time"].fillna(0)

# %% Step 3: Drop invalid nutrition rows
# (a) 12 recipes with all-zero nutrition: the site had no data, Person 3 filled them with
#     medians, which invents fake nutrition facts. Drop them instead.
raw_kcal = df_raw.loc[df_after.index, "kcal"].str.extract(r"(\d+\.?\d*)")[0].astype(float)
zero_rows = raw_kcal == 0

# (b) Rows where the scraper copied one value into several fields:
#     fat or saturates equal to the kcal figure (impossible: 1g fat = 9 kcal).
raw_fat = df_raw.loc[df_after.index, "fat"].str.extract(r"(\d+\.?\d*)")[0].astype(float)
copied_rows = (raw_fat * 9 > raw_kcal * 1.3) & (raw_kcal > 0)

# (c) Physically impossible: saturated fat cannot exceed total fat.
sat_gt_fat = df_after["saturates"] > df_after["fat"]

# (d) Impossible salt: more than 10 g in one serving (27 g salt = copied protein value).
salt_invalid = df_after["salt"] > 10

drop_mask = zero_rows | copied_rows | sat_gt_fat | salt_invalid
print("Dropped zero-nutrition rows:", int(zero_rows.sum()))
print("Dropped copied-value rows:", int(copied_rows.sum()))
print("Dropped saturates > fat rows:", int((sat_gt_fat & ~zero_rows & ~copied_rows).sum()))
print("Dropped impossible salt rows:", int((salt_invalid & ~zero_rows & ~copied_rows).sum()))
print(df_after.loc[drop_mask, ["title", "kcal", "fat", "saturates", "salt"]])
df_after = df_after.loc[~drop_mask].copy()

# %% Step 4: Drop the constant column
# `sugars` is 0 in every row (source bug), so it carries no information.
df_after = df_after.drop(columns=["sugars"])
print("Remaining columns:", df_after.shape[1], "(rule requires at least 10)")

# %% Step 5: Logical consistency checks
checks = {
    "saturates > fat": int((df_after["saturates"] > df_after["fat"]).sum()),
    "negative values": int((df_after.select_dtypes("number") < 0).sum().sum()),
    "zero cook & zero prep": int(((df_after["cook_time"] == 0) & (df_after["prep_time"] == 0)).sum()),
}
print(checks)

# %% Step 6: Statistical outliers (IQR), flagged but kept
# Decision: after removing invalid entries, the rest are genuine (a hotpot really has
# 37 ingredients; a feast dish really has 1,200 kcal). Deleting them would bias the EDA.
# So they are FLAGGED, not removed.
outlier_cols = ["kcal", "fat", "carbs", "protein", "salt", "prep_time", "cook_time",
                "num_ingredients", "num_steps"]
rows = []
for c in outlier_cols:
    q1, q3 = df_after[c].quantile([0.25, 0.75])
    iqr = q3 - q1
    lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    mask = (df_after[c] < lo) | (df_after[c] > hi)
    df_after[f"{c}_outlier"] = mask
    rows.append([c, round(lo, 1), round(hi, 1), int(mask.sum()), df_after[c].max()])
outlier_summary = pd.DataFrame(rows, columns=["column", "lower", "upper", "n_outliers", "max"])
outlier_summary

# %% Step 7: Before / After summary table
def summary(d, name):
    return pd.Series({
        "Rows": len(d),
        "Columns": len([c for c in d.columns if not c.endswith("_outlier")]),
        "Missing cells": int(d.isna().sum().sum()),
        "Max cook_time (min)": d["cook_time"].max(),
        "Mean cook_time (min)": round(d["cook_time"].mean(), 1),
        "Max fat (g)": d["fat"].max(),
        "Max salt (g)": d["salt"].max(),
        "Rows with kcal = 0": int((d["kcal"] == 0).sum()),
    }, name=name)

comparison = pd.concat([summary(df_before, "Before (Person 3)"),
                        summary(df_after, "After (Person 4)")], axis=1)
comparison

# %% Step 8: Concrete examples
examples = pd.DataFrame({
    "title": df_raw.loc[[4, 5, 15], "title"],
    "cook_time raw": df_raw.loc[[4, 5, 15], "cook_time"],
    "Before": df_before.loc[[4, 5, 15], "cook_time"],
    "After": df_after.loc[[4, 5, 15], "cook_time"],
})
examples

# %% Step 9: One chart that answers a question
# Question: how much did the time-parsing bug distort cook_time?
fig, ax = plt.subplots(1, 2, figsize=(10, 4), sharey=True)
df_before["cook_time"].plot(kind="hist", bins=30, ax=ax[0], color="indianred")
ax[0].set_title("Before: hours counted as minutes")
df_after["cook_time"].plot(kind="hist", bins=30, ax=ax[1], color="steelblue")
ax[1].set_title("After: correct minutes")
for a in ax:
    a.set_xlabel("cook_time (min)")
plt.tight_layout()
plt.show()

# %% Step 10: Save the final data for Person 5
df_final = df_after.copy()
df_final.to_csv("cleaned_final.csv", index=False, encoding="utf-8-sig")
print(df_final.shape)