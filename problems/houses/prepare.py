"""Make a small, readable house-price table from the 1990 California census file. Usage: prepare.py cal_housing.data"""
import csv
import os
import random
import sys

here = os.path.dirname(os.path.abspath(__file__))
raw = [[float(x) for x in r] for r in csv.reader(open(sys.argv[1], newline=""))]
assert len(raw) == 20640, "unexpected file"
# Prices above 500,000 dollars were cut off in the census, so those areas are left out.
raw = [r for r in raw if r[8] < 500000 and r[6] >= 50]
random.Random(1).shuffle(raw)
cols = ["Id", "Longitude", "Latitude", "HouseAge", "RoomsPerHome", "PeoplePerHome", "Income", "Price"]
rows = []
for i, (lon, lat, age, rooms, _, people, homes, income, price) in enumerate(raw[:1500], 1):
    rows.append(dict(zip(cols, [i, lon, lat, int(age), round(rooms / homes, 1), round(people / homes, 1), int(round(income * 10000)), int(price)])))
train, test = rows[:1200], rows[1200:]


def save(name, fields, data):
    with open(os.path.join(here, name), "w", newline="") as f:
        w = csv.DictWriter(f, fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(data)


save("public/train.csv", cols, train)
save("public/test.csv", cols[:-1], test)
save("hidden/labels.csv", ["Id", "Price"], test)
