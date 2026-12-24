"""Predict Titanic survival with one simple rule."""
import csv


def main():
    """Read the test passengers and predict that women survive."""
    rows = list(csv.DictReader(open("test.csv", newline="")))
    with open("predictions.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["PassengerId", "Survived"])
        for r in rows:
            w.writerow([r["PassengerId"], 1 if r["Sex"] == "female" else 0])


main()
