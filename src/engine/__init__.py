"""FinPilot Deterministic Engine Package.

Exports the core calculation engines and deterministic finance functions.
All numbers come from deterministic Python engine functions.
The LLM never performs arithmetic.
"""

from src.engine.anomalies import detect_anomalies
from src.engine.budgets import check_budget, get_committed_budget
from src.engine.compare import compare_months
from src.engine.goals import goal_progress
from src.engine.recurring import get_upcoming_obligations, list_subscriptions
from src.engine.summary import get_monthly_summary, get_top_categories

__all__ = [
    "get_monthly_summary",
    "get_top_categories",
    "list_subscriptions",
    "get_upcoming_obligations",
    "detect_anomalies",
    "compare_months",
    "check_budget",
    "get_committed_budget",
    "goal_progress",
]
