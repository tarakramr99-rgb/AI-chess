"""Recognise handwritten digits by comparing them with an average picture of each digit."""
import csv


def pixels(row):
    """The 64 squares of one picture, as numbers."""
    return [int(v) for k, v in row.items() if k.startswith("r")]


def difference(a, b):
    """How different two pictures are: 0 means the same."""
    return sum((x - y) ** 2 for x, y in zip(a, b))


def main():
    """Make one average picture per digit, then choose the most similar one."""
    known = list(csv.DictReader(open("train.csv", newline="")))
    average = {}
    for d in "0123456789":
        pictures = [pixels(r) for r in known if r["Digit"] == d]
        average[d] = [sum(c) / len(c) for c in zip(*pictures)]
    with open("predictions.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Id", "Digit"])
        for r in csv.DictReader(open("test.csv", newline="")):
            w.writerow([r["Id"], min(average, key=lambda d: difference(average[d], pixels(r)))])


main()
