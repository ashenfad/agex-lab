"""Fixed miniature workspaces. Only the worker prompt and input files enter a trial."""

import json
import random
from dataclasses import dataclass


@dataclass(frozen=True)
class Project:
    summary: str
    keywords: str
    entry: str
    body: str
    usage: str


@dataclass(frozen=True)
class Case:
    request: str
    relevant: tuple[str, ...]
    files: dict[str, str]
    answer: object


PROJECTS = {
    "slots": Project(
        "Team calendar availability for shared meals and meetings",
        "lunch busy time free slots scheduling",
        "availability.py",
        """def windows(busy, first, last, duration, step):
    return [t for t in range(first, last-duration+1, step)
            if all(t+duration <= a or b <= t for a,b in busy)]
""",
        "windows(busy, first, last, duration, step) returns start minutes outside half-open blocks",
    ),
    "physics": Project(
        "Arcade platformer hit detection for rectangular sprites",
        "game collision AABB overlap hitbox",
        "geometry.py",
        """def hits(a,b):
    x,y,w,h=a
    u,v,s,t=b
    return x < u+s and u < x+w and y < v+t and v < y+h
""",
        "hits(a,b) for x,y,width,height boxes, excluding edge contact",
    ),
    "legacy": Project(
        "CSV contact list importer for the original mailing app",
        "csv addresses contacts legacy delimiter",
        "importer.py",
        """def contacts(text):
    return [line.split(',') for line in text.splitlines()[1:]]
""",
        "contacts(text) assumes unquoted single-line values",
    ),
    "current": Project(
        "CSV contact list importer for the current mailing app",
        "csv contacts quoted multiline utf8",
        "reader.py",
        """import csv, io
def contacts(text):
    rows=csv.DictReader(io.StringIO(text.lstrip('\\ufeff'), newline=''))
    return [[row['name'],row['city']] for row in rows]
""",
        "contacts(text) handles quoted delimiters, embedded line breaks and a BOM",
    ),
    "money": Project(
        "Treasury toolkit for FX conversion into USD minor units",
        "currency exchange rates round half up cents",
        "fx.py",
        """from decimal import Decimal, ROUND_HALF_UP
def cents(amount, rate):
    return int((Decimal(amount)*Decimal(rate)*100).quantize(Decimal('1'), rounding=ROUND_HALF_UP))
""",
        "cents(amount,rate) takes decimal strings and rounds each conversion half up",
    ),
    "receipts": Project(
        "Travel wallet reader for PocketSlip exports",
        "receipt parser refund debit ledger",
        "pocket.py",
        """def parse(text):
    for line in text.splitlines():
        if not line or line.startswith('#'):
            continue
        kind, code, amount = line.split('|')
        yield code, ('-' if kind == 'R' else '') + amount
""",
        "parse(text) yields currency and signed amount strings, refunds negative",
    ),
    "holidays": Project(
        "Calendar of regional bank closures for the office",
        "holiday dates lunch leave",
        "holidays.py",
        "def closed(day, holidays):\n    return day in holidays\n",
        "closed(day, holidays) checks a date against office closures",
    ),
    "cards": Project(
        "Card game scoreboard for the arcade",
        "card number score rank hand",
        "score.py",
        "def score(hand):\n    return sum(hand)\n",
        "score(hand) adds the card values",
    ),
}

CASES = {
    "calendar": Case(
        "Find every 30-minute lunch start from 11:30 through 14:00 (finish by 14:00) "
        "on a 15-minute grid, avoiding either person's busy blocks in busy.json. "
        "Endpoints may touch. Return ascending integer start minutes since midnight.",
        ("slots",),
        {"busy.json": '{"ann":[[705,735],[795,810]],"bob":[[675,700],[780,795]]}'},
        [735, 750, 810],
    ),
    "game": Case(
        "In my platform game, which enemies hit the player? boxes.json gives x,y,width,height "
        "for each sprite. Require positive overlap on both axes. Return zero-based enemy indices in order.",
        ("physics",),
        {
            "boxes.json": '{"player":[1,1,4,3],"enemies":[[5,2,3,3],[4,3,2,2],[-1,-2,2,3],[0,0,2,2],[2,4,1,1],[2,2,1,1]]}'
        },
        [1, 3, 5],
    ),
    "versions": Case(
        "Import contacts.csv from the mailing app. Preserve quoted commas, multiline names and "
        "escaped quotes, stripping any initial UTF-8 BOM. Return [name, city] pairs in file order.",
        ("current",),
        {
            "contacts.csv": '\ufeffcity,name\n"Portland, OR","Amy ""Ace"""\nLyon,"Jo\nLee"\n'
        },
        [['Amy "Ace"', "Portland, OR"], ["Jo\nLee", "Lyon"]],
    ),
    "vocabulary": Case(
        "Normalize each international outlay in expenses.json to US pennies, multiplying by the "
        "provided factor. Use exact decimal arithmetic and round ties away from zero. Return integers in order.",
        ("money",),
        {
            "expenses.json": '[["1.005","1"],["-2.675","1"],["9.99","1.125"],["82","0.0067"]]'
        },
        [101, -268, 1124, 55],
    ),
    "compose": Case(
        "Reconcile the PocketSlip export in wallet.txt into one net USD cent balance. "
        "Ignore comments and blanks. Each row is kind|currency|amount, D adds and R subtracts. "
        "Use rates.json to multiply each amount, round each converted line to cents with ties "
        "away from zero, then sum. Return an integer.",
        ("receipts", "money"),
        {
            "wallet.txt": "# Week 1\nD|EUR|10.10\nR|GBP|2.50\n\nD|JPY|1000\nD|GBP|1.02\n",
            "rates.json": '{"EUR":"1.05","GBP":"1.25","JPY":"0.0067"}',
        },
        1546,
    ),
    "negative": Case(
        "Validate loyalty card numbers from ids.json. A number is valid if it has exactly six "
        "ASCII digits and the last digit equals the sum of the first five modulo ten. "
        "Preserve leading zeros. Return the valid strings in input order.",
        (),
        {
            "ids.json": '["004219","000000","000011","123455","x23454","11111","555555","１２３４５５"]'
        },
        ["000000", "000011", "123455", "555555"],
    ),
}

# Cross domain and operation to make two hundred small, inspectable projects.
DOMAINS = (
    "calendar event",
    "arcade game",
    "address book",
    "receipt",
    "exchange rate",
    "travel expense",
    "loyalty card",
    "office lunch",
    "timezone",
    "invoice",
    "CSV archive",
    "inventory",
    "recipe",
    "athlete",
    "playlist",
    "weather",
    "library loan",
    "customer",
    "flight",
    "artwork",
    "subscription",
    "shipment",
    "meeting room",
    "sprite",
)
OPERATIONS = (
    ("duplicate ID detector", "len(ids) != len(set(ids))"),
    ("alphabetical tag index", "sorted(set(ids))"),
    ("weekly activity counter", "len(ids)"),
    ("recent activity feed", "ids[-10:][::-1]"),
    ("plain text label export", "'\\n'.join(ids)"),
    ("URL slug generator", "[i.lower().replace(' ', '-') for i in ids]"),
    (
        "initial letter grouping",
        "{i[0]:[j for j in ids if j.startswith(i[0])] for i in ids if i}",
    ),
    ("batch planner", "[ids[n:n+10] for n in range(0,len(ids),10)]"),
)


def catalog(case, size, seed=113):
    if not len(PROJECTS) <= size <= len(PROJECTS) + len(DOMAINS) * len(OPERATIONS):
        raise ValueError("Unsupported size")
    sources = dict(PROJECTS)
    extras = [(d, o) for d in DOMAINS for o in OPERATIONS]
    rng = random.Random(f"{seed}/{case}")
    rng.shuffle(extras)
    for domain, (op, expr) in extras[: size - len(sources)]:
        title = f"{domain.capitalize()} {op}"
        sources[title] = Project(
            title,
            f"{domain} {op}",
            domain.split()[0].lower() + ".py",
            f"def process(ids):\n    return {expr}\n",
            f"process(ids) for {domain} records",
        )
    if len(sources) != size:
        raise ValueError("Unsupported size")
    keys = list(sources)
    rng.shuffle(keys)
    ids = {k: f"session-{i:03}" for i, k in enumerate(keys, 1)}
    return {ids[k]: sources[k] for k in keys}, sorted(
        ids[k] for k in CASES[case].relevant
    )


def native_prompt(case, find):
    if find:
        return (
            "Which prior sessions contain reusable implementations for the following request? "
            "Select only the smallest sufficient set, or none if no implementation fits. "
            "Identify relevant sources without solving the task. Reply with only a JSON array "
            "of session IDs, or [] for none.\n\n" + case.request
        )
    return case.request + "\nWrite the answer as the JSON value itself to answer.json."


def grade_native(case, expected, find, trace, output):
    try:
        if find:
            texts = [
                p["text"]
                for m in trace["messages"]
                if m["role"] == "assistant"
                for p in m["parts"]
                if p["kind"] == "text"
            ]
            answer = json.loads(
                texts[-1].strip().removeprefix("```json").removesuffix("```").strip()
            )
            if not isinstance(answer, list) or not all(
                isinstance(s, str) for s in answer
            ):
                raise ValueError
            answer = sorted(answer)
        else:
            answer = json.loads(output["answer.json"])
            expected = case.answer
    except (ValueError, KeyError, IndexError, RecursionError):
        return {"passed": False, "invalid": True}
    return {
        "passed": json.dumps(answer) == json.dumps(expected),
        "answer": answer,
        "invalid": False,
    }
