
import pandas as pd

from eda_engine import (
    profile_advanced,
    clean_advanced,
    eda_chart
)

# Sample dataset
df = pd.DataFrame({
    "Region": [
        "North", "South", "East",
        "North", "South", "East"
    ],
    "Sales": [
        100, 200, None,
        300, 400, 10000
    ],
    "Profit": [
        10, 20, 30,
        None, 40, 1000
    ]
})

print("ORIGINAL DATA")
print(df)

# Advanced profiling
print("\nDATA PROFILE")
print(profile_advanced(df))

# Automatic cleaning
cleaned_df, log = clean_advanced(
    df,
    numeric_strategy="median",
    categorical_strategy="mode",
    remove_duplicates=True,
    outlier_strategy="cap_iqr"
)

print("\nCLEANED DATA")
print(cleaned_df)

print("\nCLEANING LOG")
for item in log:
    print(item)

# EDA
print("\nFREQUENCY CHART")
print(
    eda_chart(
        cleaned_df,
        "Region",
        "frequency"
    )
)

print("\nHISTOGRAM")
print(
    eda_chart(
        cleaned_df,
        "Sales",
        "histogram"
    )
)
