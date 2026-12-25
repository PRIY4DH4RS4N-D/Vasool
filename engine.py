"""Cash forecasting and follow-up rules shared by the dashboard and tests."""
from datetime import timedelta


def forecast(today, opening, invoices, payables, horizon=30):
    movements = {}
    for invoice in invoices:
        if invoice["remaining"]:
            day = max(today, invoice["expected"])
            movements[day] = movements.get(day, 0) + invoice["remaining"]
    for payable in payables:
        day = max(today, payable["due"])
        movements[day] = movements.get(day, 0) - payable["amount"]
    balance = opening
    timeline = []
    for offset in range(horizon + 1):
        day = today + timedelta(days=offset)
        balance += movements.get(day, 0)
        timeline.append((day, balance))
    gap = next(((day, -balance) for day, balance in timeline if balance < 0), None)
    return timeline, gap


def chase_list(invoices, gap):
    if gap is None:
        return []
    day, shortage = gap
    candidates = [invoice for invoice in invoices if invoice["remaining"] and invoice["expected"] > day]

    def priority(invoice):
        delay = (invoice["expected"] - day).days
        return min(invoice["remaining"], shortage) / (1 + delay / 5)

    return sorted(candidates, key=priority, reverse=True)
