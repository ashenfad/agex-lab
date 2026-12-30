"""Made-up data files to analyse, and the answers worked out from the rows
before they were made messy. The same files come out every time."""

import csv
import io
import random
import zipfile
from collections import Counter
from datetime import datetime, timedelta
from statistics import median
from xml.sax.saxutils import escape

import numpy as np


def _csv(header, rows):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return out.getvalue()


def workbook(sheets):
    """An Excel file of text and numbers. None leaves a cell out."""

    def cell(value):
        if value is None:
            return "<c/>"
        if isinstance(value, str):
            return f'<c t="inlineStr"><is><t>{escape(value)}</t></is></c>'
        return f"<c><v>{value}</v></c>"

    main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    office = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    package = "http://schemas.openxmlformats.org/package/2006"
    kind = "application/vnd.openxmlformats-officedocument.spreadsheetml"
    ids = range(1, len(sheets) + 1)
    parts = {
        "[Content_Types].xml": f'<Types xmlns="{package}/content-types">'
        '<Default Extension="rels" ContentType='
        '"application/vnd.openxmlformats-package.relationships+xml"/>'
        f'<Override PartName="/xl/workbook.xml" ContentType="{kind}.sheet.main+xml"/>'
        + "".join(
            f'<Override PartName="/xl/worksheets/sheet{i}.xml"'
            f' ContentType="{kind}.worksheet+xml"/>'
            for i in ids
        )
        + "</Types>",
        "_rels/.rels": f'<Relationships xmlns="{package}/relationships">'
        f'<Relationship Id="rId1" Type="{office}/officeDocument"'
        ' Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": f'<workbook xmlns="{main}" xmlns:r="{office}"><sheets>'
        + "".join(
            f'<sheet name="{escape(name)}" sheetId="{i}" r:id="rId{i}"/>'
            for i, name in zip(ids, sheets, strict=True)
        )
        + "</sheets></workbook>",
        "xl/_rels/workbook.xml.rels": f'<Relationships xmlns="{package}/relationships">'
        + "".join(
            f'<Relationship Id="rId{i}" Type="{office}/worksheet"'
            f' Target="worksheets/sheet{i}.xml"/>'
            for i in ids
        )
        + "</Relationships>",
    }
    for i, rows in zip(ids, sheets.values(), strict=True):
        body = "".join(f"<row>{''.join(map(cell, row))}</row>" for row in rows)
        parts[f"xl/worksheets/sheet{i}.xml"] = (
            f'<worksheet xmlns="{main}"><sheetData>{body}</sheetData></worksheet>'
        )
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, text in parts.items():
            # A fixed time, so the file is the same each time.
            info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            archive.writestr(info, '<?xml version="1.0" encoding="UTF-8"?>' + text)
    return out.getvalue()


# -- orders: a raw export to clean and join -------------------------------------

REGIONS = {
    "North": ("Harbour", "Mill Lane", "Castle Street"),
    "South": ("Old Town", "Riverside", "St. Mary's"),
    "West": ("Station Road", "Market Square"),
}
MONTHS = ("2026-01", "2026-02", "2026-03")
SHORT = ("South", "2026-02")  # the region and month furthest from its target


def _orders():
    rng = random.Random(7)
    shops = {shop: region for region, names in REGIONS.items() for shop in names}
    prices = (4.5, 12.25, 38.0, 1250.0)
    revenue = Counter()
    rows = []
    for number in range(1, 1201):
        shop = rng.choice(list(shops))
        # Some fall before and after the quarter.
        day = datetime(2025, 12, 20) + timedelta(days=rng.randrange(115))
        price = rng.choices(prices, (50, 30, 18, 2))[0]
        quantity = rng.randint(1, 9)
        status = rng.choices(("paid", "refunded", "cancelled"), (90, 6, 4))[0]
        month = f"{day:%Y-%m}"
        if status == "paid" and month in MONTHS:
            revenue[shops[shop], month] += price * quantity

        # One in twenty is exported again, and often written another way.
        for _ in range(2 if rng.random() < 0.05 else 1):
            written = f"{day.day} {day:%b %Y}" if rng.random() < 0.3 else f"{day:%F}"
            name = rng.choices((shop, shop.upper(), f" {shop} "), (80, 12, 8))[0]
            money = f"£{price:,.2f}" if rng.random() < 0.4 else f"{price:.2f}"
            said = status.title() if rng.random() < 0.3 else status
            rows.append([f"A{number:05}", written, name, quantity, money, said])
    rng.shuffle(rows)
    targets, table = {}, []
    for (region, month), total in sorted(revenue.items()):
        gap = -1900 if (region, month) == SHORT else rng.choice((-900, -400, 300, 800))
        targets[region, month] = round((total - gap) / 50) * 50
        met = total >= targets[region, month]
        table.append((region, month, total, targets[region, month], met))
    book = workbook(
        {
            "Shops": [
                ["Our shops"],
                [],
                ["Shop", "Region", "Opened"],
                *(
                    [shop, region, 2010 + i]
                    for i, (shop, region) in enumerate(shops.items())
                ),
            ],
            "Targets": [
                ["Region", "Jan 2026", "Feb 2026", "Mar 2026"],
                *([r, *(targets[r, m] for m in MONTHS)] for r in REGIONS),
            ],
        }
    )
    header = ["order", "date", "shop", "quantity", "unit_price", "status"]
    return {"uploads/orders.csv": _csv(header, rows), "uploads/shops.xlsx": book}, table


ORDERS, QUARTER = _orders()
SHORTFALL = next(t - r for a, b, r, t, _ in QUARTER if (a, b) == SHORT)

# -- rides: a large table to ask about more than once -----------------------------

# The nights American and European clocks change. Code that takes these times for
# its computer's own would measure a ride then an hour out, or not, by where it runs.
CLOCKS = tuple(datetime(2025, *day) for day in ((3, 9), (3, 30), (10, 26), (11, 2)))
STATIONS = ("Pier", "Museum", "University", "Central", "Park Gate", "Stadium", "Docks")


def _rides():
    rng = random.Random(11)
    rows, kept = [], []
    for number in range(1, 60_001):
        start = datetime(2025, 1, 1) + timedelta(seconds=rng.randrange(365 * 86_400))
        member = rng.random() < 0.62 - 0.02 * (start.month in (6, 7, 8))
        weekend = start.weekday() > 4
        weights = (9, 5, 4, 5, 8, 3, 3) if not member else (4, 5, 9, 8, 6, 3, 4)
        if member and weekend:
            weights = (6, 6, 3, 5, 9, 4, 3)
        seconds = round(rng.lognormvariate(6.6, 0.55))
        seconds = min(max(seconds, 75), 10_000)
        mistake = rng.random()
        # A bike that didn't unlock, mostly at Pier, or one that never locked.
        if mistake < 0.03:
            seconds, weights = rng.randrange(3, 50), (40, 1, 1, 1, 1, 1, 1)
        elif mistake < 0.045:
            seconds = rng.randrange(11_500, 90_000)
        origin = rng.choices(STATIONS, weights)[0]
        end = start + timedelta(seconds=seconds)
        if any(start < night + timedelta(hours=4) and end > night for night in CLOCKS):
            start, end = start - timedelta(days=14), end - timedelta(days=14)
        rider = "member" if member else "casual"
        rows.append([number, start, end, origin, rng.choice(STATIONS), rider])
        if 60 <= seconds <= 3 * 3600:
            kept.append((start, seconds / 60, origin, rider))
    header = ["ride", "started", "ended", "from", "to", "rider"]
    return {"uploads/rides.csv": _csv(header, rows)}, rows, kept


RIDES, RAW_RIDES, KEPT_RIDES = _rides()
RIDES_LEFT = len(KEPT_RIDES)
RIDE_MEDIAN = median(length for _, length, _, _ in KEPT_RIDES)
(WEEKEND, WEEKEND_RIDES), *_ = Counter(
    origin
    for start, _, origin, rider in KEPT_RIDES
    if rider == "member" and start.weekday() > 4
).most_common()
MONTHLY = Counter((rider, start.month) for start, _, _, rider in KEPT_RIDES)

# -- homes: a model to fit, and use again -----------------------------------------

LEVELS = {"poor": 2600, "fair": 2100, "good": 0}


def _homes():
    rng = random.Random(5)

    def home(name, *year):
        area, people = rng.randint(45, 210), rng.randint(1, 6)
        level, cold = rng.choice(list(LEVELS)), rng.randint(1500, 3300)
        return [name, *year, area, people, level, cold]

    def used(row):
        area, people, level, cold = row[-4:]
        noise = rng.gauss(0, 420)
        return round(
            900 + 31 * area + 640 * people + LEVELS[level] + 1.9 * cold + noise
        )

    def inputs(rows):
        return np.array(
            [
                [1, area, people, level == "fair", level == "good", cold]
                for area, people, level, cold in (row[-4:] for row in rows)
            ],
            float,
        )

    rows = [home(f"H{i:03}", year) for year in (2024, 2025) for i in range(1, 281)]
    known = [used(row) for row in rows]
    planned = [home(f"P{i:02}") for i in range(1, 26)]
    first = [i for i, row in enumerate(rows) if row[1] == 2024]
    later = [i for i, row in enumerate(rows) if row[1] == 2025]
    y = np.array(known, float)
    x = inputs(rows)
    fit = np.linalg.lstsq(x[first], y[first], rcond=None)[0]
    error = float(np.abs(x[later] @ fit - y[later]).mean())
    guesses = {
        row[0]: float(v) for row, v in zip(planned, inputs(planned) @ fit, strict=True)
    }
    columns = ["area", "people", "insulation", "degree_days"]
    both = [[*row, kwh] for row, kwh in zip(rows, known, strict=True)]
    files = {
        "uploads/homes.csv": _csv(["home", "year", *columns, "kwh"], both),
        "uploads/planned.csv": _csv(["home", *columns], planned),
    }
    return files, error, guesses


HOMES, FIT_ERROR, PLANNED = _homes()
