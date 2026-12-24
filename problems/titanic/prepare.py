"""Split the public 891-row Titanic file into train/test, hiding the test answers. Usage: prepare.py titanic.csv"""
import csv
import os
import sys

here = os.path.dirname(os.path.abspath(__file__))
rows = list(csv.DictReader(open(sys.argv[1], newline="")))
assert len(rows) == 891 and "Survived" in rows[0], "unexpected file"
cols = list(rows[0])
test = [r for i, r in enumerate(rows) if i % 5 == 4]
train = [r for i, r in enumerate(rows) if i % 5 != 4]


def save(name, fields, data):
    with open(os.path.join(here, name), "w", newline="") as f:
        w = csv.DictWriter(f, fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(data)


save("public/train.csv", cols, train)
save("public/test.csv", [c for c in cols if c != "Survived"], test)
save("hidden/labels.csv", ["PassengerId", "Survived"], test)
acc = lambda f: sum(f(r) == r["Survived"] for r in test) / len(test)
print("train", len(train), "test", len(test))
print("everyone dies: %.3f" % acc(lambda r: "0"))
print("women survive: %.3f" % acc(lambda r: "1" if r["Sex"] == "female" else "0"))
