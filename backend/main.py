"""
FastAPI application for the Finance Dashboard.

Routing + HTTP only.
Business logic lives in: db.py, categorizer.py, analytics.py
"""

from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

import json
from datetime import date
import io
import csv

import db
from categorizer import auto_category
from analytics import (
    generate_insights,
    detect_subscriptions,
    forecast_next_month,
    calculate_financial_health,
    derive_behavior_fingerprint,
    detect_bill_shifts,
)

# Initialise DB
db.init_db()

BASE_DIR = db.BASE_DIR

app = FastAPI(title="Finance Dashboard (Modular)")

app.mount("/static", StaticFiles(directory=f"{BASE_DIR}/static"), name="static")
templates = Jinja2Templates(directory=f"{BASE_DIR}/templates")


# --------------------------------------------------------
# HOME PAGE WITH FILTERS, FORECAST, SUBSCRIPTIONS, HEALTH
# --------------------------------------------------------
@app.get("/", response_class=HTMLResponse)
async def home(
    request: Request,
    from_date: str = "",
    to_date: str = "",
    category_filter: str = "",
):
    conn = db.get_connection()

    base_query = "SELECT id, amount, category, description, date FROM expenses"
    where = []
    params = []

    if from_date:
        where.append("date >= ?")
        params.append(from_date)
    if to_date:
        where.append("date <= ?")
        params.append(to_date)
    if category_filter:
        where.append("category = ?")
        params.append(category_filter)

    if where:
        base_query += " WHERE " + " AND ".join(where)

    base_query += " ORDER BY date"

    rows = conn.execute(base_query, params).fetchall()

    cat_rows = conn.execute(
        "SELECT DISTINCT category FROM expenses WHERE category IS NOT NULL AND category <> ''"
    ).fetchall()
    conn.close()
    category_options = sorted([c[0] for c in cat_rows])

    # Aggregations for charts + summary
    daily_totals = {}
    category_totals = {}
    for r in rows:
        amount = r[1]
        category = r[2] or "Other"
        day = r[4]

        daily_totals[day] = daily_totals.get(day, 0) + amount
        category_totals[category] = category_totals.get(category, 0) + amount

    daily_labels_list = list(daily_totals.keys())
    daily_values_list = list(daily_totals.values())
    category_labels_list = list(category_totals.keys())
    category_values_list = list(category_totals.values())

    total_spent = sum(daily_values_list)
    avg_daily = round(total_spent / (len(daily_values_list) or 1), 2)
    today_str = date.today().isoformat()
    today_spent = daily_totals.get(today_str, 0.0)

    forecast = forecast_next_month(rows)
    subs = detect_subscriptions(rows)
    insights = generate_insights(rows)

    health_score, health_factors = calculate_financial_health(rows)
    behavior_label, behavior_details = derive_behavior_fingerprint(rows)
    bill_shifts = detect_bill_shifts(rows)

    expense_count = len(rows)

    context = {
        "request": request,
        "expenses": rows,
        "daily_labels": json.dumps(daily_labels_list),
        "daily_values": json.dumps(daily_values_list),
        "category_labels": json.dumps(category_labels_list),
        "category_values": json.dumps(category_values_list),
        "total_spent": total_spent,
        "avg_daily": avg_daily,
        "today_spent": today_spent,
        "forecast_next": forecast,
        "insights": insights,
        "subscriptions": subs,
        "health_score": health_score,
        "health_factors": health_factors,
        "behavior_label": behavior_label,
        "behavior_details": behavior_details,
        "bill_shifts": bill_shifts,
        "from_date": from_date,
        "to_date": to_date,
        "category_filter": category_filter,
        "category_options": category_options,
        "expense_count": expense_count,
    }

    return templates.TemplateResponse("index.html", context)


# --------------------------------------------------------
# ADD EXPENSE
# --------------------------------------------------------
@app.post("/add-expense")
async def add_expense(
    amount: float = Form(...),
    description: str = Form(...),
):
    category = auto_category(description)
    today = date.today().isoformat()

    conn = db.get_connection()
    conn.execute(
        "INSERT INTO expenses(amount, category, description, date) VALUES (?, ?, ?, ?)",
        (amount, category, description, today),
    )
    conn.commit()
    conn.close()

    return RedirectResponse("/", status_code=303)


# --------------------------------------------------------
# DELETE EXPENSE
# --------------------------------------------------------
@app.get("/delete-expense/{expense_id}")
async def delete_expense(
    expense_id: int,
    from_date: str = "",
    to_date: str = "",
    category_filter: str = "",
):
    conn = db.get_connection()
    conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
    conn.commit()
    conn.close()

    redirect_url = f"/?from_date={from_date}&to_date={to_date}&category_filter={category_filter}"
    return RedirectResponse(redirect_url, status_code=303)


# --------------------------------------------------------
# CLEAR ALL EXPENSES (for demo reset)
# --------------------------------------------------------
@app.get("/clear-all")
async def clear_all():
    """
    Delete all rows from the expenses table and reset the autoincrement ID.
    Useful for demo: recruiters can start with a clean slate.
    """
    conn = db.get_connection()
    conn.execute("DELETE FROM expenses")
    try:
        conn.execute("DELETE FROM sqlite_sequence WHERE name = 'expenses'")
    except Exception:
        pass
    conn.commit()
    conn.close()

    return RedirectResponse("/", status_code=303)


# --------------------------------------------------------
# EXPORT CSV (RESPECTS FILTERS)
# --------------------------------------------------------
@app.get("/export")
async def export_csv(
    from_date: str = "",
    to_date: str = "",
    category_filter: str = "",
):
    conn = db.get_connection()

    base_query = "SELECT id, amount, category, description, date FROM expenses"
    where = []
    params = []

    if from_date:
        where.append("date >= ?")
        params.append(from_date)
    if to_date:
        where.append("date <= ?")
        params.append(to_date)
    if category_filter:
        where.append("category = ?")
        params.append(category_filter)

    if where:
        base_query += " WHERE " + " AND ".join(where)

    base_query += " ORDER BY date"

    rows = conn.execute(base_query, params).fetchall()
    conn.close()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Amount", "Category", "Description", "Date"])
    for r in rows:
        writer.writerow(r)

    headers = {"Content-Disposition": "attachment; filename=expenses.csv"}
    return Response(content=output.getvalue(), media_type="text/csv", headers=headers)
