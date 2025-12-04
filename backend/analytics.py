"""
Analytics logic for the Finance Dashboard.

- generate_insights         -> human readable insights
- detect_subscriptions      -> simple recurring monthly detection
- forecast_next_month       -> moving-average forecast
- calculate_financial_health-> 0-100 score + reasons
- derive_behavior_fingerprint -> "profile" label + bullets
- detect_bill_shifts        -> shifting bill payment dates
"""

from datetime import datetime
from typing import List, Dict, Any, Tuple


def generate_insights(rows: List[tuple]) -> List[str]:
    """Return high-level insights based on all expenses."""
    if not rows:
        return []

    insights: List[str] = []
    category_totals: Dict[str, float] = {}
    daily_totals: Dict[str, float] = {}

    for r in rows:
        amount = r[1]
        category = r[2] or "Other"
        desc = r[3] or ""
        date_ = r[4]

        category_totals[category] = category_totals.get(category, 0) + amount
        daily_totals[date_] = daily_totals.get(date_, 0) + amount

    top_category = max(category_totals, key=category_totals.get)
    highest = max(rows, key=lambda r: r[1])
    best_day = min(daily_totals, key=daily_totals.get)
    worst_day = max(daily_totals, key=daily_totals.get)

    insights.append(
        f"Your top spending category is {top_category} (Rs.{category_totals[top_category]:.2f})."
    )
    insights.append(
        f"Your highest single expense was Rs.{highest[1]:.2f} on '{highest[3]}' ({highest[2]})."
    )
    insights.append(
        f"Your lowest spending day was {best_day}, highest was {worst_day}."
    )

    return insights


def detect_subscriptions(rows: List[tuple]) -> List[Dict[str, Any]]:
    """
    Very simple recurring detection:
    - group by description (lowercased)
    - if appears >= 2 times and average gap between dates is 25–35 days => subscription
    """
    grouped: Dict[str, list] = {}
    for r in rows:
        desc = (r[3] or "").strip().lower()
        if not desc:
            continue
        grouped.setdefault(desc, []).append((r[4], r[2], r[1]))  # (date, category, amount)

    subs: List[Dict[str, Any]] = []
    for desc, entries in grouped.items():
        if len(entries) < 2:
            continue

        entries_sorted = sorted(entries, key=lambda x: x[0])
        dates = [datetime.strptime(d[0], "%Y-%m-%d").date() for d in entries_sorted]
        gaps = [(dates[i + 1] - dates[i]).days for i in range(len(dates) - 1)]
        if not gaps:
            continue

        avg_gap = sum(gaps) / len(gaps)
        if 25 <= avg_gap <= 35:  # roughly monthly
            avg_amount = sum(e[2] for e in entries_sorted) / len(entries_sorted)
            category = entries_sorted[0][1] or "Other"
            subs.append(
                {
                    "description": desc,
                    "category": category,
                    "times": len(entries_sorted),
                    "avg_amount": round(avg_amount, 2),
                }
            )

    return subs


def forecast_next_month(rows: List[tuple]) -> float:
    """
    Simple time-series forecast using moving average
    of up to the last 3 months' totals.
    """
    if not rows:
        return 0.0

    monthly_totals: Dict[str, float] = {}
    for r in rows:
        amount = r[1]
        date_str = r[4]
        d = datetime.strptime(date_str, "%Y-%m-%d").date()
        key = f"{d.year}-{d.month:02d}"
        monthly_totals[key] = monthly_totals.get(key, 0) + amount

    if not monthly_totals:
        return 0.0

    months_sorted = sorted(monthly_totals.keys())
    last_3 = months_sorted[-3:]
    vals = [monthly_totals[m] for m in last_3]
    return round(sum(vals) / len(vals), 2)


def calculate_financial_health(rows: List[tuple]) -> Tuple[int, List[str]]:
    """
    Compute a simple financial health score (0-100) and explanation list.
    If there is no data, score is 0 with a 'not enough data' message.
    """
    if not rows:
        return 0, ["Not enough data yet. Add more expenses to calculate a reliable score."]

    total = sum(r[1] for r in rows)
    if total <= 0:
        return 0, ["No meaningful spending recorded yet."]

    essential_cats = {"Food", "Groceries", "Bills", "Health"}
    essential = 0.0
    non_essential = 0.0
    category_totals: Dict[str, float] = {}
    daily_totals: Dict[str, float] = {}

    for r in rows:
        amount = r[1]
        cat = r[2] or "Other"
        dt = r[4]

        category_totals[cat] = category_totals.get(cat, 0.0) + amount
        if cat in essential_cats:
            essential += amount
        else:
            non_essential += amount

        daily_totals[dt] = daily_totals.get(dt, 0.0) + amount

    non_ratio = non_essential / total

    score = 100
    reasons: List[str] = []

    # Non-essential spending impact
    if non_ratio > 0.6:
        score -= 25
        reasons.append(
            f"High non-essential spending: {non_ratio*100:.1f}% of your expenses are on non-essential categories."
        )
    elif non_ratio > 0.4:
        score -= 10
        reasons.append(
            f"Moderate non-essential spending: {non_ratio*100:.1f}% of your expenses are non-essential."
        )
    else:
        score += 5
        reasons.append(
            f"Good discipline: only {non_ratio*100:.1f}% of your expenses are non-essential."
        )

    # Spikes in daily spending
    avg_daily = total / max(len(daily_totals), 1)
    spikes = [v for v in daily_totals.values() if v > 2 * avg_daily]
    if len(spikes) >= 4:
        score -= 20
        reasons.append(
            "Frequent high-spend days detected (more than 3 days with over 2x your average daily spending)."
        )
    elif len(spikes) >= 2:
        score -= 8
        reasons.append(
            "Occasional spending spikes detected (more than 1 day with over 2x your average spending)."
        )
    else:
        score += 3
        reasons.append("Spending is relatively stable without big spikes.")

    # Category concentration
    top_category = max(category_totals, key=category_totals.get)
    top_share = category_totals[top_category] / total
    if top_share > 0.6:
        score -= 10
        reasons.append(
            f"High concentration in {top_category}: it accounts for {top_share*100:.1f}% of total spending."
        )
    elif top_share < 0.35:
        score += 2
        reasons.append("Spending is well diversified across categories.")

    score = max(0, min(100, int(round(score))))

    return score, reasons


def derive_behavior_fingerprint(rows: List[tuple]) -> Tuple[str, List[str]]:
    """
    Build a simple "behavior profile" label + bullet points.
    """
    if not rows:
        return "Not enough data", ["Add more expenses to understand your spending behaviour."]

    total = sum(r[1] for r in rows)
    if total <= 0:
        return "No spending yet", ["No meaningful spending has been recorded."]

    weekend_spend = 0.0
    weekday_spend = 0.0
    category_totals: Dict[str, float] = {}
    daily_totals: Dict[str, float] = {}

    for r in rows:
        amount = r[1]
        cat = r[2] or "Other"
        date_str = r[4]
        d = datetime.strptime(date_str, "%Y-%m-%d").date()

        if d.weekday() >= 5:
            weekend_spend += amount
        else:
            weekday_spend += amount

        category_totals[cat] = category_totals.get(cat, 0.0) + amount
        key = d.isoformat()
        daily_totals[key] = daily_totals.get(key, 0.0) + amount

    spikes = [v for v in daily_totals.values() if v > 2 * (total / max(len(daily_totals), 1))]

    shopping = category_totals.get("Shopping", 0.0)
    entertainment = category_totals.get("Entertainment", 0.0)
    essentials = (
        category_totals.get("Food", 0.0)
        + category_totals.get("Groceries", 0.0)
        + category_totals.get("Bills", 0.0)
        + category_totals.get("Health", 0.0)
    )

    label = "Balanced spender"
    details: List[str] = []

    if weekend_spend > 1.5 * weekday_spend:
        label = "Weekend spender"
        details.append(f"Most spending happens on weekends (Rs.{weekend_spend:.0f} vs Rs.{weekday_spend:.0f} on weekdays).")
    elif weekday_spend > 1.5 * weekend_spend:
        label = "Weekday spender"
        details.append(f"Most spending happens on weekdays (Rs.{weekday_spend:.0f} vs Rs.{weekend_spend:.0f} on weekends).")

    if shopping / total > 0.35:
        label = "Shopping-focused spender"
        details.append(f"A large share of your spending is on Shopping ({shopping/total*100:.1f}%).")
    if entertainment / total > 0.25:
        details.append(f"Entertainment is a significant spend category ({entertainment/total*100:.1f}%).")

    if essentials / total > 0.7:
        details.append("More than 70% of your spending is on essential categories (Food, Groceries, Bills, Health).")

    if len(spikes) >= 3:
        details.append("You have several high-spend days, suggesting occasional impulse purchases.")
    elif len(spikes) == 0:
        details.append("You rarely have high-spend days, indicating consistent spending habits.")

    if not details:
        details.append("Your spending is fairly balanced across days and categories.")

    return label, details


def detect_bill_shifts(rows: List[tuple]) -> List[Dict[str, Any]]:
    """
    Detect recurring payments whose day-of-month keeps shifting.
    Example: rent sometimes paid on 1st, sometimes 5th, then 8th.
    """
    grouped: Dict[str, list] = {}
    for r in rows:
        desc = (r[3] or "").strip().lower()
        if not desc:
            continue
        grouped.setdefault(desc, []).append((r[4], r[2], r[1]))  # (date, category, amount)

    alerts: List[Dict[str, Any]] = []

    for desc, entries in grouped.items():
        if len(entries) < 3:
            continue

        # sort by date
        entries_sorted = sorted(entries, key=lambda x: x[0])
        dates = [datetime.strptime(d[0], "%Y-%m-%d").date() for d in entries_sorted]

        # require at least 3 distinct months
        distinct_months = {(d.year, d.month) for d in dates}
        if len(distinct_months) < 3:
            continue

        days = [d.day for d in dates]
        min_day = min(days)
        max_day = max(days)
        shift = max_day - min_day

        if shift >= 5:  # e.g. between 1 and 7 of the month
            category = entries_sorted[0][1] or "Other"
            alerts.append(
                {
                    "description": desc,
                    "category": category,
                    "min_day": min_day,
                    "max_day": max_day,
                    "shift_days": shift,
                }
            )

    return alerts
