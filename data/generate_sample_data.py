"""FinPilot Sample Data Generator.

Generates 4 full months of realistic financial transactions (Dec 2025 to Mar 2026)
in the Indian context (amounts in INR).
Includes fixed monthly salaries, rent, utility bills, regular subscriptions,
weekly recurring expenses, variable everyday spending, and deliberate anomalies
for testing anomaly detection, recurring detection, and budget comparison.
"""

import random
from datetime import date, datetime, timedelta
from pathlib import Path
import pandas as pd
import numpy as np

# Set fixed seeds for deterministic repeatability
SEED = 42
random.seed(SEED)
np.random.seed(SEED)


def generate_sample_transactions() -> pd.DataFrame:
    """Generate 4 months of realistic personal finance transaction records."""
    records = []

    # Months: Dec 2025, Jan 2026, Feb 2026, Mar 2026
    months = [
        (2025, 12, 31),
        (2026, 1, 31),
        (2026, 2, 28),
        (2026, 3, 31),
    ]

    # --- 1. Monthly Recurring Income and Fixed Expenses ---
    for year, month, days_in_month in months:
        # Salary (Income) on 1st of month
        records.append({
            "date": f"{year:04d}-{month:02d}-01",
            "description": "ACH CRED TECH CORP MONTHLY SALARY",
            "merchant": "TECH CORP",
            "amount": 85000.00,
            "type": "credit",
            "category": "Income",
        })

        # Rent on 5th
        records.append({
            "date": f"{year:04d}-{month:02d}-05",
            "description": "UPI/RENT TRANSFER TO LANDLORD/RENT591",
            "merchant": "LANDLORD RENT",
            "amount": 22000.00,
            "type": "debit",
            "category": "Rent",
        })

        # Electricity (Bescom) on 10th
        elec_amount = round(random.uniform(1850.0, 2400.0), 2)
        records.append({
            "date": f"{year:04d}-{month:02d}-10",
            "description": "BILLDESK*BESCOM ELECTRICITY BILL",
            "merchant": "BESCOM",
            "amount": elec_amount,
            "type": "debit",
            "category": "Utilities",
        })

        # Broadband Internet (Airtel) on 3rd
        records.append({
            "date": f"{year:04d}-{month:02d}-03",
            "description": "AIRTEL BROADBAND FIBER BILL",
            "merchant": "AIRTEL BROADBAND",
            "amount": 899.00,
            "type": "debit",
            "category": "Utilities",
        })

        # Mobile Postpaid (Jio) on 18th
        records.append({
            "date": f"{year:04d}-{month:02d}-18",
            "description": "JIO POSTPAID MOBILE RECHARGE",
            "merchant": "JIO MOBILE",
            "amount": 399.00,
            "type": "debit",
            "category": "Utilities",
        })

        # Subscriptions:
        # Netflix on 5th
        records.append({
            "date": f"{year:04d}-{month:02d}-05",
            "description": "NETFLIX INDIA MONTHLY PREMIUM",
            "merchant": "NETFLIX",
            "amount": 499.00,
            "type": "debit",
            "category": "Subscriptions",
        })

        # Spotify on 12th
        records.append({
            "date": f"{year:04d}-{month:02d}-12",
            "description": "SPOTIFY PREMIUM INDIVIDUAL",
            "merchant": "SPOTIFY",
            "amount": 119.00,
            "type": "debit",
            "category": "Subscriptions",
        })

        # Gym (Cult.fit) on 1st
        records.append({
            "date": f"{year:04d}-{month:02d}-01",
            "description": "CULT FIT MONTHLY PASS",
            "merchant": "CULT FIT",
            "amount": 1750.00,
            "type": "debit",
            "category": "Health",
        })

        # Cloud Storage (Google One) on 15th
        records.append({
            "date": f"{year:04d}-{month:02d}-15",
            "description": "GOOGLE ONE 100GB STORAGE PLAN",
            "merchant": "GOOGLE ONE",
            "amount": 130.00,
            "type": "debit",
            "category": "Subscriptions",
        })

        # YouTube Premium: recently increased price in March 2026 (from 149 to 299)
        yt_amount = 299.00 if (year == 2026 and month == 3) else 149.00
        records.append({
            "date": f"{year:04d}-{month:02d}-20",
            "description": "YOUTUBE PREMIUM INDIVIDUAL SUBSCRIPTION",
            "merchant": "YOUTUBE PREMIUM",
            "amount": yt_amount,
            "type": "debit",
            "category": "Subscriptions",
        })

    # --- 2. Weekly Recurring Expense (Every 7 days from Dec 1, 2025 to Mar 31, 2026) ---
    current_weekly_date = date(2025, 12, 1)
    end_date = date(2026, 3, 31)
    while current_weekly_date <= end_date:
        records.append({
            "date": current_weekly_date.strftime("%Y-%m-%d"),
            "description": "COUNTRY DELIGHT MILK & DAIRY BASKET",
            "merchant": "COUNTRY DELIGHT",
            "amount": 520.00,
            "type": "debit",
            "category": "Groceries",
        })
        current_weekly_date += timedelta(days=7)

    # --- 3. Routine Variable Everyday Expenses ---
    # Groceries merchants
    grocery_merchants = [
        ("BLINKIT QUICK COMMERCE", "BLINKIT", (250.0, 950.0)),
        ("ZEPTO INSTANT DELIVERY", "ZEPTO", (180.0, 750.0)),
        ("SWIGGY INSTAMART ORDER", "SWIGGY INSTAMART", (350.0, 1200.0)),
        ("DMART SUPERMARKET RETAIL", "DMART", (1800.0, 3800.0)),
        ("BIGBASKET GROCERY ORDER", "BIGBASKET", (1200.0, 2600.0)),
    ]

    # Dining merchants
    dining_merchants = [
        ("SWIGGY FOOD DELIVERY ORDER", "SWIGGY", (250.0, 750.0)),
        ("ZOMATO RESTAURANT ORDER", "ZOMATO", (300.0, 850.0)),
        ("STARBUCKS COFFEE CAFE", "STARBUCKS", (380.0, 850.0)),
        ("THIRD WAVE COFFEE ROASTERS", "THIRD WAVE COFFEE", (280.0, 650.0)),
        ("TOIT BREWPUB DINING", "TOIT BREWPUB", (1200.0, 2800.0)),
        ("CHAI POINT CAFE", "CHAI POINT", (120.0, 350.0)),
    ]

    # Transport merchants
    transport_merchants = [
        ("UBER INDIA RIDES", "UBER", (150.0, 550.0)),
        ("OLA CABS MOBILITY", "OLA", (180.0, 480.0)),
        ("HP PETROL PUMP FUEL", "HP PETROL", (1200.0, 2500.0)),
        ("BANGALORE METRO SMARTCARD", "NAMMA METRO", (200.0, 500.0)),
    ]

    # Entertainment & Shopping merchants
    shopping_merchants = [
        ("AMAZON INDIA ONLINE RETAIL", "AMAZON", (450.0, 2800.0)),
        ("FLIPKART INTERNET ORDER", "FLIPKART", (600.0, 3200.0)),
        ("MYNTRA FASHION STORE", "MYNTRA", (850.0, 3500.0)),
        ("UNIQLO RETAIL STORE", "UNIQLO", (1500.0, 4500.0)),
    ]

    entertainment_merchants = [
        ("BOOKMYSHOW MOVIE TICKETS", "BOOKMYSHOW", (450.0, 950.0)),
        ("PVR CINEMAS MULTIPLEX", "PVR CINEMAS", (600.0, 1400.0)),
    ]

    # Generate daily/weekly random spending across the 4 months
    for year, month, days_in_month in months:
        # Groceries: 12-16 purchases per month
        num_groceries = random.randint(12, 16)
        for _ in range(num_groceries):
            day = random.randint(1, days_in_month)
            desc, merch, (min_a, max_a) = random.choice(grocery_merchants)
            amt = round(random.uniform(min_a, max_a), 2)
            records.append({
                "date": f"{year:04d}-{month:02d}-{day:02d}",
                "description": desc,
                "merchant": merch,
                "amount": amt,
                "type": "debit",
                "category": "Groceries",
            })

        # Dining: 8-12 purchases per month
        num_dining = random.randint(8, 12)
        for _ in range(num_dining):
            day = random.randint(1, days_in_month)
            desc, merch, (min_a, max_a) = random.choice(dining_merchants)
            amt = round(random.uniform(min_a, max_a), 2)
            records.append({
                "date": f"{year:04d}-{month:02d}-{day:02d}",
                "description": desc,
                "merchant": merch,
                "amount": amt,
                "type": "debit",
                "category": "Dining",
            })

        # Transport: 6-10 purchases per month
        num_trans = random.randint(6, 10)
        for _ in range(num_trans):
            day = random.randint(1, days_in_month)
            desc, merch, (min_a, max_a) = random.choice(transport_merchants)
            amt = round(random.uniform(min_a, max_a), 2)
            records.append({
                "date": f"{year:04d}-{month:02d}-{day:02d}",
                "description": desc,
                "merchant": merch,
                "amount": amt,
                "type": "debit",
                "category": "Transport",
            })

        # Shopping: 2-4 purchases per month
        num_shop = random.randint(2, 4)
        for _ in range(num_shop):
            day = random.randint(1, days_in_month)
            desc, merch, (min_a, max_a) = random.choice(shopping_merchants)
            amt = round(random.uniform(min_a, max_a), 2)
            records.append({
                "date": f"{year:04d}-{month:02d}-{day:02d}",
                "description": desc,
                "merchant": merch,
                "amount": amt,
                "type": "debit",
                "category": "Shopping",
            })

        # Entertainment: 1-2 purchases per month
        num_ent = random.randint(1, 2)
        for _ in range(num_ent):
            day = random.randint(1, days_in_month)
            desc, merch, (min_a, max_a) = random.choice(entertainment_merchants)
            amt = round(random.uniform(min_a, max_a), 2)
            records.append({
                "date": f"{year:04d}-{month:02d}-{day:02d}",
                "description": desc,
                "merchant": merch,
                "amount": amt,
                "type": "debit",
                "category": "Entertainment",
            })

    # --- 4. Deliberate Anomalies ---

    # Anomaly 1: Very large one-off shopping purchase (Laptop/Gadget in January)
    records.append({
        "date": "2026-01-18",
        "description": "APPLE STORE RESELLER CROMA ELECTRONICS",
        "merchant": "APPLE STORE CROMA",
        "amount": 64900.00,
        "type": "debit",
        "category": "Shopping",
    })

    # Anomaly 2: Duplicate charge on the exact same day
    records.append({
        "date": "2026-02-14",
        "description": "POS 482910 STARBUCKS COFFEE INDIRANAGAR",
        "merchant": "STARBUCKS",
        "amount": 850.00,
        "type": "debit",
        "category": "Dining",
    })
    records.append({
        "date": "2026-02-14",
        "description": "POS 482910 STARBUCKS COFFEE INDIRANAGAR DUPL",
        "merchant": "STARBUCKS",
        "amount": 850.00,
        "type": "debit",
        "category": "Dining",
    })

    # Anomaly 3: Unusually high dining month (Grand dinner celebration in March)
    records.append({
        "date": "2026-03-20",
        "description": "THE OBEROI LUXURY DINING BANQUET",
        "merchant": "THE OBEROI",
        "amount": 14500.00,
        "type": "debit",
        "category": "Dining",
    })

    # Anomaly 4: Large first-time merchant in March
    records.append({
        "date": "2026-03-24",
        "description": "IKEA HOME FURNISHINGS NAGASANDRA STORE",
        "merchant": "IKEA FURNISHINGS",
        "amount": 22500.00,
        "type": "debit",
        "category": "Shopping",
    })

    df = pd.DataFrame(records)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values(by="date", ascending=True).reset_index(drop=True)
    return df


def main():
    """Generate sample dataset, save to data/sample_transactions.csv, and print summary."""
    output_path = Path(__file__).resolve().parent / "sample_transactions.csv"
    df = generate_sample_transactions()

    # Format date as YYYY-MM-DD
    df_to_save = df.copy()
    df_to_save["date"] = df_to_save["date"].dt.strftime("%Y-%m-%d")

    df_to_save.to_csv(output_path, index=False)
    print(f"Successfully generated sample dataset with {len(df)} transactions.")
    print(f"Saved to: {output_path}")
    print("\n--- Summary ---")
    print(f"Date Range: {df_to_save['date'].min()} to {df_to_save['date'].max()}")
    print(f"Total Records: {len(df_to_save)}")
    income_total = df_to_save[df_to_save['type'] == 'credit']['amount'].sum()
    expense_total = df_to_save[df_to_save['type'] == 'debit']['amount'].sum()
    print(f"Total Income: INR {income_total:,.2f}")
    print(f"Total Expenses: INR {expense_total:,.2f}")
    print("\nTransactions by Category:")
    print(df_to_save.groupby("category")["amount"].agg(["count", "sum"]).rename(columns={"count": "Count", "sum": "Total (INR)"}))


if __name__ == "__main__":
    main()
