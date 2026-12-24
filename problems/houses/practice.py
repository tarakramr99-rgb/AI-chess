"""Predict house prices: an area costs about as much as the areas near it."""
import csv


def distance(a, b):
    """How far apart two areas are on the map (squared, which keeps the same order)."""
    return (float(a["Latitude"]) - float(b["Latitude"])) ** 2 + (float(a["Longitude"]) - float(b["Longitude"])) ** 2


def main():
    """For each test area, average the prices of the five nearest known areas."""
    known = list(csv.DictReader(open("train.csv", newline="")))
    with open("predictions.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Id", "Price"])
        for r in csv.DictReader(open("test.csv", newline="")):
            near = sorted(known, key=lambda k: distance(k, r))[:5]
            w.writerow([r["Id"], round(sum(float(k["Price"]) for k in near) / len(near))])


main()
