"""FinPilot Agent CLI Runner.

Loads sample transactions into the database if needed, runs the tool-calling agent
on a natural-language question, and displays the final answer along with the transparent tool trace.

Usage:
    python try_agent.py "Which subscriptions am I paying for?"
    python try_agent.py "Where did I spend the most this month?"
    python try_agent.py "Were there any unusual transactions in February 2026?"
"""

import sys
import os
from dotenv import load_dotenv

# Reconfigure stdout to handle UTF-8 if supported
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

from src.agent import run_agent
from src.db import init_db, load_sample_data, load_transactions

load_dotenv()


def main():
    if len(sys.argv) > 1:
        question = " ".join(sys.argv[1:])
    else:
        question = "Which subscriptions am I paying for?"

    print("\n" + "=" * 60)
    print("FinPilot AI Agent Runner")
    print("=" * 60)
    print(f"Question: {question}")
    print("-" * 60)

    # 1. Initialize DB and check data
    init_db()
    df = load_transactions()
    if df.empty:
        print("Local database empty. Pre-loading sample data (data/sample_transactions.csv)...")
        load_sample_data()
        df = load_transactions()
        print(f"Loaded {len(df)} transactions into database.")
    else:
        print(f"Using database with {len(df)} transactions.")

    print("\nRunning FinPilot agent loop...")
    result = run_agent(question=question, df=df)

    # 2. Display Tool Execution Trace
    print("\n" + "-" * 60)
    print("Tool Trace (Transparent Agent Execution):")
    tool_trace = result.get("tool_trace", [])
    if tool_trace:
        for idx, step in enumerate(tool_trace, start=1):
            tool_name = step.get("tool")
            args = step.get("args", {})
            summary = step.get("result_summary", "")
            print(f"  Step {idx}: Invoked [{tool_name}] with args {args} -> {summary}")
    else:
        print("  (No tools invoked)")

    # 3. Display Final Answer
    print("\n" + "=" * 60)
    print("Agent Answer:")
    print("=" * 60)
    print(result.get("answer", "No answer generated."))
    print("=" * 60 + "\n")


if __name__ == "__main__":
    main()
