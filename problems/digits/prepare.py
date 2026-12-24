"""Make train and test files from the UCI handwritten digits. Usage: prepare.py optdigits.tra optdigits.tes"""
import csv
import os
import sys

here = os.path.dirname(os.path.abspath(__file__))
tra, tes = [[[int(x) for x in r] for r in csv.reader(open(f, newline=""))] for f in sys.argv[1:3]]
assert (len(tra), len(tes)) == (3823, 1797), "unexpected files"
pixels = ["r%dc%d" % (r, c) for r in range(1, 9) for c in range(1, 9)]
# The test digits were written by other people than the training digits.
train = [dict(zip(["Id"] + pixels + ["Digit"], [i] + r)) for i, r in enumerate(tra[:1000], 1)]
test = [dict(zip(["Id"] + pixels + ["Digit"], [i] + r)) for i, r in enumerate(tes[:300], 1001)]


def save(name, fields, data):
    with open(os.path.join(here, name), "w", newline="") as f:
        w = csv.DictWriter(f, fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(data)


save("public/train.csv", ["Id", "Digit"] + pixels, train)
save("public/test.csv", ["Id"] + pixels, test)
save("hidden/labels.csv", ["Id", "Digit"], test)
