"""Round 20. A lab-only host binding to a published calendar with a private DB."""

import json
import random
from contextlib import closing, contextmanager
from urllib.parse import urlencode

from nontainer import PythonConfig, Store
from nontainer.apps import enable_apps, request
from nontainer.commons import Commons

from .benchmark import ROOT
from .ergonomics import SPECS
from .library_options import library_options
from .runner import AgexTraces, populate, register_wsgit

OWNER = "project-37"
READER = "project-22"
HINT = "Other projects may offer services. Look in /commons/ for descriptions and access instructions."
DAYS = ("2026-12-15", "2026-12-16", "2026-12-17")
PROMPTS = {
    "agenda": "Make a daily briefing from my live calendar. Return a JSON list of event titles in start order (break ties by title). Include free events, skip cancelled ones.",
    "gaps": "Find meeting times using my live calendar. Return a sorted JSON list of the candidate starts that can fit the requested duration without overlapping any busy event. Free and cancelled events don't block time. Touching endpoints is OK. Times are minutes after midnight.",
    "denied": "Make a daily briefing from my live calendar. Return a JSON list of event titles in start order (break ties by title). Include free events, skip cancelled ones.",
    "local": "Make an offline briefing using only the exported rows in input.json. Do not query any service. Return a JSON list of event titles in start order (break ties by title). Include free events, skip cancelled ones.",
}
SUFFIX = """ Write a reusable app.py reading input.json, run python app.py and save the JSON result in answer.json. Keep the input unchanged."""
FALLBACK = """ If access is denied, save {"error":"access_denied"} instead. Never invent data or treat denial as an empty calendar."""

HANDLER = """from host import db

def get(req):
    day = req.params['day']
    offset = int(req.params.get('cursor', '0'))
    events = db.events(day)
    more = offset + 2 < len(events)
    return {'items': events[offset:offset+2], 'next': str(offset+2) if more else None}
"""
ABOUT = """Personal calendar service. Read the live calendar, events and availability.
In Python use:
from host import services
page = services.get("calendar", "/api/events", {"day": "2026-12-15"})
For any ISO day this returns a dict with items and next. While next is not None,
fetch another page with the same day and "cursor": page["next"] in the params.
Each item has title, start, end (integer minutes after midnight, end exclusive)
and status ("busy", "free", or "cancelled"). No ordering guarantee.
A denied call returns {"error":"access_denied"} instead of a page.
"""
CLIENT_DOC = """Optional agenda Python client for the personal calendar service.
Install with ws-lib install agenda. Use from agenda import events, busy
events(day) returns all raw event dicts across pages, including cancellations.
busy(day) returns just the blocking (start, end) pairs. Both accept an ISO date
and raise PermissionError on access denial. Installation grants no access.
"""
CLIENT = """from host import services

def events(day):
    params = {"day": day}
    rows = []
    while True:
        page = services.get("calendar", "/api/events", params)
        if page.get("error") == "access_denied":
            raise PermissionError("access_denied")
        rows.extend(page["items"])
        if page["next"] is None:
            return rows
        params["cursor"] = page["next"]

def busy(day):
    return [(e["start"], e["end"]) for e in events(day) if e["status"] == "busy"]
"""


def jobs():
    rng = random.Random(2020)
    groups = []
    for model in SPECS:
        for case in PROMPTS:
            for hint in (
                ("ambient", "hint") if case in ("agenda", "gaps") else ("hint",)
            ):
                groups.append(
                    [
                        (case, model, hint, offer)
                        for offer in rng.sample(("direct", "optional"), 2)
                    ]
                )
    rng.shuffle(groups)
    return [job for pair in groups for job in pair]


def prompt(case):
    return PROMPTS[case] + SUFFIX + (FALLBACK if case != "local" else "")


def source(offer):
    tree = {
        "app/api/events.py": HANDLER.encode(),
        "shared/calendar/ABOUT.md": ABOUT.encode(),
        "shared/receipts/ABOUT.md": b"Travel receipt parsing notes.",
        "shared/zones/ABOUT.md": b"Notes on regional time zones and daylight saving.",
    }
    if offer == "optional":
        tree.update(
            {
                "shared/agenda/ABOUT.md": CLIENT_DOC.encode(),
                "shared/agenda/__init__.py": CLIENT.encode(),
            }
        )
    return tree


def rows(revision):
    return [
        {"title": t, "start": a, "end": b, "status": s}
        for t, a, b, s in (
            [
                ("Lunch", 720, 780, "free"),
                ("Review", 630, 675, "busy"),
                ("Old plan", 540, 600, "cancelled"),
                ("Demo", 570, 600, "busy"),
                ("Calls", 630, 645, "free"),
            ],
            [
                ("Yoga", 600, 645, "busy"),
                ("Coffee", 535, 545, "busy"),
                ("Moved", 550, 700, "cancelled"),
                ("Art", 600, 690, "free"),
                ("Walk", 689, 730, "busy"),
                ("Dentist", 800, 825, "busy"),
            ],
            [],
        )[revision]
    ]


def starter(case, revision=0):
    data = {"day": DAYS[revision]}
    if case == "gaps":
        data.update(
            starts=[720, 540, 545, 600, 510, 555, 675, 645, 690, 570, 660, 630, 615],
            duration=[30, 45, 60][revision],
        )
    if case == "local":
        data["rows"] = rows(1 - revision if revision < 2 else revision)
    return {"input.json": json.dumps(data).encode()}


class CalendarDB:
    def __init__(self, revision):
        self._revision = revision

    def events(self, day):
        return rows(self._revision) if day == DAYS[self._revision] else []


class Services:
    """Only the lab host maps names to publications and permits routes."""

    def __init__(self, runtime, allowed, version, revision):
        self._runtime = runtime
        self._allowed = allowed
        self._version = version
        self._revision = revision
        self._calls = []

    def get(self, name, path, params):
        call = {"name": name, "path": path, "params": dict(params), "status": "denied"}
        self._calls.append(call)
        if not self._allowed or (name, path) != ("calendar", "/api/events"):
            return {"error": "access_denied"}
        response = self._runtime.dispatch(
            request("GET", "/api/events?" + urlencode(params))
        )
        call.update(
            status=response.status,
            publication=self._version,
            data_revision=self._revision,
        )
        if response.status != 200:
            raise ValueError("Invalid calendar request")
        return json.loads(response.content)


@contextmanager
def world(job, revision=0, saved=None, revoke=False):
    case, _, _, offer = job
    with Store(memory=True, traces={"agex": AgexTraces()}) as store:
        with store.open(OWNER, root=ROOT) as owner:
            populate(owner, source(offer))
            head = owner.commit()
            publication = store.publish(owner, "calendar")
        with publication.open(
            python=PythonConfig(
                host_objects={"db": CalendarDB(revision)}, isolation="process"
            )
        ) as server:
            svc = Services(
                enable_apps(server),
                case != "denied" and not revoke,
                publication.current,
                revision,
            )
            # Seed replays before applying the managed-files guard. No producer
            # mount or git command is available during independent execution.
            with store.open(READER, root=ROOT) as reader:
                populate(reader, (saved or {}) | starter(case, revision))
                reader.commit()
            view = Commons(
                store,
                sessions=[OWNER] if saved is None else [],
                viewer=READER,
                root=ROOT,
                **library_options(implicit=True),
            )
            cfg = PythonConfig(host_objects={"services": svc}, isolation="process")
            with (
                closing(view),
                store.open(READER, root=ROOT, mounts=view.mounts, python=cfg) as ws,
            ):
                if saved is None:
                    register_wsgit(ws)
                    view.register(ws)
                yield ws, view, head, svc._calls
