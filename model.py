"""Reproducible synthetic training and chronological evaluation."""
from datetime import date, timedelta
from math import ceil, log1p
from random import Random
from statistics import median

from sklearn.ensemble import GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error


def features(amount, terms, issued, history):
    return [log1p(amount), terms, issued.day, history]


class PaymentModel:
    def __init__(self):
        random = Random(42)
        self.profiles = [random.randint(-6, 19) for _ in range(30)]
        self.prior = 28
        history = [[] for _ in self.profiles]
        groups = [[], [], []]
        start = date(2025, 1, 1)
        pending = []
        for index in range(3600):
            issued = start + timedelta(days=index // 5)
            for paid, customer, days in [row for row in pending if row[0] < issued]:
                history[customer].append(days)
            pending = [row for row in pending if row[0] >= issued]
            customer = random.randrange(len(history))
            amount = random.randint(20, 950) * 100
            terms = random.choice([15, 30, 45])
            days = max(1, round(terms + self.profiles[customer] + 7 * (issued.day >= 24)
                                + 6 * (amount > 50000) + random.gauss(0, 3)))
            historical_days = median(history[customer]) if history[customer] else self.prior
            paid = issued + timedelta(days=days)
            # Labels must be observable before the next split starts.
            if issued < start + timedelta(days=480):
                split = 0 if paid < start + timedelta(days=480) else None
            elif issued < start + timedelta(days=600):
                split = 1 if paid < start + timedelta(days=600) else None
            else:
                split = 2
            if split is not None:
                groups[split].append((features(amount, terms, issued, historical_days), days, historical_days))
            pending.append((paid, customer, days))

        train, validation, test = groups
        self.regressor = GradientBoostingRegressor(random_state=42)
        self.regressor.fit([row[0] for row in train], [row[1] for row in train])
        errors = sorted(abs(row[1] - prediction) for row, prediction in
                        zip(validation, self.regressor.predict([row[0] for row in validation])))
        self.radius = ceil(errors[min(len(errors) - 1, ceil(0.9 * (len(errors) + 1)) - 1)])
        predictions = self.regressor.predict([row[0] for row in test])
        self.metrics = {
            "train": len(train), "validation": len(validation), "test": len(test),
            "test_start": start + timedelta(days=600),
            "test_end": start + timedelta(days=719),
            "mae": round(mean_absolute_error([row[1] for row in test], predictions), 2),
            "baseline": round(mean_absolute_error([row[1] for row in test], [row[2] for row in test]), 2),
            "coverage": round(100 * sum(abs(row[1] - prediction) <= self.radius
                                       for row, prediction in zip(test, predictions)) / len(test)),
        }

    def predict(self, amount, issued, due, history, today):
        terms = (due - issued).days
        typical = history if history is not None else self.prior
        row = features(amount, terms, issued, typical)
        days = max(1, round(self.regressor.predict([row])[0]))
        earliest = max(today, issued + timedelta(days=max(1, days - self.radius)))
        expected = max(today, issued + timedelta(days=days))
        latest = max(today, issued + timedelta(days=days + self.radius))
        reason = (f"Customer historically pays in {history:g} days."
                  if history is not None else "Uses the demo-wide payment history for new customers.")
        return expected, earliest, latest, reason
