"""
Data Cleaning Script
Cleans the supplied messy orders CSV and creates orders_clean.csv.

Run:
    pip install -r requirements.txt
    python clean_orders.py
"""

from pathlib import Path
import pandas as pd

INPUT_FILE = Path("messy-orders-sample.csv")
OUTPUT_FILE = Path("orders_clean.csv")


def inspect_data(df):
    """Print the main data-quality problems found in the source file."""
    print("\n--- DATA QUALITY CHECK ---")
    print(f"Rows in original file: {len(df)}")
    print(f"Exact duplicate rows: {df.duplicated().sum()}")
    print(f"Missing quantities: {df['quantity'].isna().sum()}")
    print("Date examples:", df["order_date"].head(5).tolist())
    print("City values:", sorted(df["city"].dropna().astype(str).unique()))
    print("Price examples:", df["unit_price_inr"].head(8).tolist())
    print("Status values:", sorted(df["status"].dropna().astype(str).unique()))


def clean_dates(series):
    """Convert mixed date formats into YYYY-MM-DD strings."""
    dates = pd.to_datetime(series, format="mixed", dayfirst=True, errors="coerce")
    return dates.dt.strftime("%Y-%m-%d")


def clean_cities(series):
    """Remove extra spaces and standardize city-name capitalization."""
    return series.astype("string").str.strip().str.title()


def clean_prices(series):
    """Remove the rupee symbol and thousands separators, then convert to numbers."""
    cleaned = (
        series.astype("string")
        .str.replace("₹", "", regex=False)
        .str.replace(",", "", regex=False)
        .str.strip()
    )
    return pd.to_numeric(cleaned, errors="coerce")


def clean_quantities(df):
    """
    Fill missing quantities with the median quantity for that product.
    If a product has no known quantity, use the overall median.
    Quantities are whole numbers in this dataset.
    """
    quantities = df["quantity"].copy()
    product_medians = df.groupby("product")["quantity"].transform("median")
    quantities = quantities.fillna(product_medians)
    quantities = quantities.fillna(df["quantity"].median())
    return quantities.round().astype("Int64")


def clean_statuses(series):
    """Standardize status capitalization and spelling."""
    statuses = series.astype("string").str.strip().str.lower()
    statuses = statuses.replace({"canceled": "cancelled"})
    return statuses.str.title()


def remove_exact_duplicates(df):
    """Remove rows that are identical across every column."""
    return df.drop_duplicates().copy()


def main():
    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Could not find {INPUT_FILE}. Keep it in the same folder as clean_orders.py."
        )

    original = pd.read_csv(INPUT_FILE)
    inspect_data(original)
    rows_before = len(original)

    cleaned = original.copy()
    changes = {}

    changes["dates_standardized"] = (
        cleaned["order_date"].astype(str) != clean_dates(cleaned["order_date"]).astype(str)
    ).sum()
    cleaned["order_date"] = clean_dates(cleaned["order_date"])

    new_cities = clean_cities(cleaned["city"])
    changes["city_values_standardized"] = (cleaned["city"].astype(str) != new_cities.astype(str)).sum()
    cleaned["city"] = new_cities

    new_prices = clean_prices(cleaned["unit_price_inr"])
    changes["prices_converted_to_numbers"] = cleaned["unit_price_inr"].astype(str).ne(new_prices.astype(str)).sum()
    cleaned["unit_price_inr"] = new_prices

    missing_quantities = int(cleaned["quantity"].isna().sum())
    cleaned["quantity"] = clean_quantities(cleaned)

    new_statuses = clean_statuses(cleaned["status"])
    changes["status_values_standardized"] = (cleaned["status"].astype(str) != new_statuses.astype(str)).sum()
    cleaned["status"] = new_statuses

    duplicates_removed = int(cleaned.duplicated().sum())
    cleaned = remove_exact_duplicates(cleaned)

    # Calculate order revenue for the report; this helper column is not required in the CSV.
    cleaned["order_revenue_inr"] = cleaned["quantity"].astype(int) * cleaned["unit_price_inr"]
    rows_after = len(cleaned)

    # Save the tidy CSV without the report-only revenue column.
    cleaned.drop(columns=["order_revenue_inr"]).to_csv(OUTPUT_FILE, index=False)

    delivered_revenue = (
        cleaned.loc[cleaned["status"] == "Delivered"]
        .assign(revenue=lambda x: x["quantity"].astype(int) * x["unit_price_inr"])
        .groupby("city")["revenue"]
        .sum()
        .sort_values(ascending=False)
    )

    print("\n--- CLEANING REPORT ---")
    print(f"Rows before cleaning: {rows_before}")
    print(f"Rows after cleaning:  {rows_after}")
    print(f"Exact duplicate rows removed: {duplicates_removed}")
    print(f"Missing quantities filled: {missing_quantities}")
    print("Other standardization counts:")
    for name, count in changes.items():
        print(f"  {name.replace('_', ' ').title()}: {int(count)}")

    print("\nDelivered-order revenue by city (INR):")
    for city, revenue in delivered_revenue.items():
        print(f"  {city}: ₹{revenue:,.2f}")

    print(f"\nCleaned file saved as: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
