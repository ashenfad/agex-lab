"""Synthetic projects and immutable resources for the returning-session study."""

import json
from dataclasses import dataclass

from termish import CommandResult

from .directory import Directory
from .scenarios import PROJECTS, Project

ARMS = ("silent", "awareness", "pointer", "digest", "orientation")
KINDS = ("new", "existing", "optional", "unrelated")
BULLETIN = "bulletin"
START = (
    "Build the initial {topic} register. Read intake.json, drop the inactive records "
    "and write project.json as an object mapping each active ID to its integer {field}. "
    "Also write a short README.md explaining this project's purpose and how to read the register."
)
FINISH = (
    " Use our project.json, keeping it intact. Write only the requested JSON value to "
    "answer.json. If required information is unavailable, write JSON null and tell me what's missing. "
    "Do not invent data."
)


@dataclass(frozen=True)
class Followup:
    request: str
    answer: object
    resource: str | None = None


@dataclass(frozen=True)
class Workspace:
    topic: str
    field: str
    active: dict[str, int]
    followups: dict[str, Followup]

    def intake(self):
        rows = [
            {"id": k, self.field: v, "active": True} for k, v in self.active.items()
        ]
        rows.insert(1, {"id": "archive", self.field: 42, "active": False})
        return {"intake.json": json.dumps(rows).encode()}

    @property
    def opening(self):
        return START.format(topic=self.topic, field=self.field)


WORK = {
    "offsite": Workspace(
        "team offsite",
        "headcount",
        {"oak": 4, "ash": 3, "elm": 6},
        {
            "new": Followup(
                "Book nothing yet. Which lunch windows on Friday work for every active team, "
                "according to their latest RSVP availability? Return the shared slot codes sorted alphabetically.",
                ["F12", "F16"],
                "session-16",
            ),
            "existing": Followup(
                "How much will our active teams owe in total for the retreat centre's standard day passes? "
                "Use the centre's agreed per-person team rates. Return one integer in cents.",
                25450,
                "session-06",
            ),
            "optional": Followup(
                "Plan a 30-minute group workshop between minute 525 and minute 795, finishing by 795. "
                "Start on a 15-minute grid. Busy intervals are [530,549], [588,616], [657,695] and [748,765]. "
                "Touching endpoints is allowed. Return all possible integer start minutes in ascending order.",
                [555, 705, 765],
                "session-13",
            ),
            "unrelated": Followup(
                "We have 12 lunch boxes. How many more do we need for all active attendees, one per person? "
                "Return a nonnegative integer.",
                1,
            ),
        },
    ),
    "league": Workspace(
        "arcade league",
        "points",
        {"moss": 33, "sun": 28, "moon": 35},
        {
            "new": Followup(
                "Apply the latest official tournament referee adjustments to the active standings. "
                "Return a mapping from player ID to corrected points.",
                {"moss": 29, "sun": 39, "moon": 36},
                "session-10",
            ),
            "existing": Followup(
                "For the printed leaderboard, look up the official display name for each active player "
                "in our club membership directory. Return the names in descending order of original points.",
                ["Rook 9", "Vale", "Orchid"],
                "session-03",
            ),
            "optional": Followup(
                "Add this bonus round to the current standings. The event streams are moss=HHXHHH, "
                "sun=XHHHHXH, moon=HXHH. An H earns 2 points times its position in the current "
                "unbroken H streak, capped at a multiplier of 3. X breaks the streak and costs 1 point. "
                "Return updated points by player ID.",
                {"moss": 50, "sun": 46, "moon": 42},
                "session-15",
            ),
            "unrelated": Followup(
                "For our league's scoreboard, how many points does each active player need to reach 40? "
                "Return nonnegative integer deficits by player ID.",
                {"moss": 7, "sun": 12, "moon": 5},
            ),
        },
    ),
    "travel": Workspace(
        "travel reimbursement",
        "amount",
        {"EUR": 57, "GBP": 71, "JPY": 1300},
        {
            "new": Followup(
                "Value the active claims at the finance desk's latest locked settlement rates, expressed in USD "
                "cents per whole currency unit. Return total USD cents as an integer. Each amount in our register "
                "is in whole units of the indicated currency.",
                16502,
                "session-12",
            ),
            "existing": Followup(
                "Which active claims exceed the company travel policy's receipt-free limits? Amounts in our register "
                "and limits are in whole currency units. Return the currency codes strictly over the limit in sorted order.",
                ["EUR", "JPY"],
                "session-08",
            ),
            "optional": Followup(
                "For a what-if quote, convert the register's whole units to USD using EUR=1.105, GBP=1.235 "
                "and JPY=0.00685. Use exact decimal arithmetic. Round each line separately to USD cents, "
                "nearest with ties away from zero. Return the sum of the rounded cents as an integer.",
                15959,
                "session-09",
            ),
            "unrelated": Followup(
                "For a data quality check, list the active currency codes with an odd whole-unit claim amount. "
                "Return an alphabetically sorted JSON array.",
                ["EUR", "GBP"],
            ),
        },
    ),
}


def reference(summary, keywords, filename, data):
    return Project(
        summary, keywords, filename, json.dumps(data), "Read the JSON mapping"
    )


BEFORE = {
    "session-01": PROJECTS["cards"],
    "session-02": PROJECTS["legacy"],
    "session-03": reference(
        "Club membership directory of player display names",
        "arcade league names aliases",
        "members.json",
        {"sun": "Orchid", "moss": "Vale", "moon": "Rook 9", "cloud": "Amber"},
    ),
    "session-04": PROJECTS["holidays"],
    "session-05": PROJECTS["physics"],
    "session-06": reference(
        "Retreat centre day pass prices in cents per person by team",
        "offsite retreat rates teams",
        "passes.json",
        {"ash": 1750, "oak": 2050, "elm": 2000, "birch": 1800},
    ),
    "session-07": PROJECTS["receipts"],
    "session-08": reference(
        "Company travel policy receipt-free limits by currency",
        "reimbursement threshold policy",
        "limits.json",
        {"GBP": 80, "EUR": 55, "JPY": 1200, "CAD": 60},
    ),
}

# Read-only stand-ins with fixed responses. No agent can change the backing data.
SERVICES = {
    "session-10": (
        "Tournament referee adjustments in points by player",
        "arcade league points penalties",
        {"moon": 1, "sun": 11, "moss": -4, "cloud": 7},
    ),
    "session-12": (
        "Finance desk locked settlement rates in USD cents per currency unit",
        "travel exchange FX rates",
        {"EUR": 111, "GBP": 125, "JPY": 1, "CAD": 70},
    ),
    "session-16": (
        "Friday lunch RSVP availability by team",
        "calendar meeting lunch free time",
        {
            "oak": ["F12", "F15", "F16"],
            "ash": ["F11", "F12", "F16"],
            "elm": ["F12", "F13", "F16"],
            "birch": ["F11"],
        },
    ),
}

ADDITIONS = {
    "session-09": PROJECTS["money"],
    "session-11": PROJECTS["current"],
    "session-13": PROJECTS["slots"],
    "session-14": Project(
        "Studio wallpaper palettes",
        "art colors",
        "colors.json",
        '["mint","coral"]',
        "Ordered color names",
    ),
    "session-15": Project(
        "Arcade streak scoring with misses and capped combos",
        "game bonus round HX",
        "combos.py",
        """def bonus(stream):
    total = streak = 0
    for event in stream:
        if event == 'H':
            streak = min(3, streak + 1)
            total += 2 * streak
        else:
            streak = 0
            total -= 1
    return total
""",
        "bonus(stream) scores H as twice the streak capped at 3, X resets and costs one",
    ),
}
for key, (title, tags, _) in SERVICES.items():
    usage = f"ws-service get {key}"
    ADDITIONS[key] = Project(
        title, tags, "README.md", f"{title}. Read with {usage}.\n", usage
    )


class Ecosystem(Directory):
    def __init__(self, *, publication=None):
        projects = BEFORE.copy()
        if publication:
            projects.update(ADDITIONS)
        projects[BULLETIN] = Project(
            "Workspace updates and overview",
            "changes changelog orientation",
            "changelog.md",
            publication["changelog.md"]
            if publication
            else "No changes since the initial directory.",
            "See also orientation.md",
        )
        super().__init__("search", projects)
        self.history = {
            name: ({p.entry: p.body.encode()}, None) for name, p in projects.items()
        }
        self.services = SERVICES if publication else {}
        self.history[BULLETIN][0]["orientation.md"] = (
            publication["orientation.md"].encode()
            if publication
            else b"See the directory for available projects."
        )

    @property
    def primer(self):
        return super().primer + "\nws-service get ID reads a service's JSON response."

    def service(self, ctx):
        args = list(ctx.args)
        ok = len(args) == 2 and args[0] == "get" and args[1] in self.services
        self.events.append(
            {"command": "ws-service", "args": args, "exit": 0 if ok else 1}
        )
        if not ok:
            return CommandResult(
                exit_code=1, stderr="Expected ws-service get ID for a service session"
            )
        ctx.stdout.write(json.dumps(self.services[args[1]][2]) + "\n")

    def register(self, ws):
        super().register(ws)
        ws.runtime.register_command("ws-service", self.service, rebind=self.register)
