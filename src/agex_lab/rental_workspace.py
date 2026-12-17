"""Two layouts for the same serialized turns and hosted report endpoints."""

from contextlib import ExitStack, closing, contextmanager
from copy import deepcopy

from agex.traces import AgexTraces
from nontainer import PythonConfig, Ref, Store
from nontainer.adapters.tools import Toolset
from nontainer.adapters.wssessions import SessionPeer
from nontainer.apps import enable_apps, with_services
from nontainer.commons import Commons
from nontainer.wsgit import register_wsgit

from .benchmark import ROOT
from .native_workplace import APP, http
from .primers import with_commons
from .rental import HOST, PARTICIPANTS, expected, ledger, probes

LAYOUTS = ("commons", "shared")
DIRECTORY = (
    " Inspect other sessions with ws-sessions directory and ws-git show SESSION:PATH."
)
SHARED = """The project/ Python package is shared read-write across rental sessions. Import from project directly. Changes become visible to teammates after your turn. Other files stay in your session."""
INDEPENDENT = """Your project/ Python package is local to your session. Use Commons to offer work across sessions."""
TEAM = "operations"


class Reports:
    def __init__(self, rows, events, target):
        self._rows, self._events, self._target = rows, events, target

    def rows(self):
        self._events.append(self._target)
        return deepcopy(self._rows)


class Business:
    """One persistent Store per trajectory. Only one agent can act at a time."""

    def __init__(self, path, layout):
        if layout not in LAYOUTS:
            raise ValueError(layout)
        self.shared = layout == "shared"
        self.store = Store(path, traces={"agex": AgexTraces()})
        self.data = ledger(False)
        self.events = []
        self.active = []
        if self.shared:
            with self.store.open(TEAM, root=ROOT) as ws:
                ws.files.write("project/__init__.py", "")
                ws.index.commit("Create project")

    def close(self):
        self.store.close()

    def pin(self, name):
        return Ref(name, self.store.repo.branches.get(name))

    def start(self, role):
        if role in self.active:
            return
        with self.store.open(PARTICIPANTS[role], root=ROOT) as ws:
            ws.files.write("project/__init__.py", "")
            ws.files.write(
                "app/api/report.py",
                f'from project.{role} import report\ndef get(req):\n    return report(req.params["day"])\n',
            )
            ws.index.commit("Host report")
        self.active.append(role)

    def resources(self, ctx):
        return {"db": Reports(self.data, self.events, ctx.target)}

    @contextmanager
    def session(self, role):
        sid = PARTICIPANTS[role]
        cfg = PythonConfig(
            isolation="process",
            environments={"live": self.resources, "test": self.resources},
        )
        peers = [
            SessionPeer(PARTICIPANTS[r], title=r, description="")
            for r in self.active
            if r != role
        ]
        with ExitStack() as stack:
            mounts = {}
            view = None
            primer = HOST + DIRECTORY + "\n"
            if self.shared:
                primer += SHARED
            else:
                view = stack.enter_context(
                    closing(
                        Commons(
                            self.store,
                            root=ROOT,
                            viewer=sid,
                            sessions=[PARTICIPANTS[r] for r in self.active],
                        )
                    )
                )
                mounts = view.mounts
                cfg = with_services(cfg, view)
                primer = with_commons(primer + INDEPENDENT, view)
            ws = stack.enter_context(
                self.store.open(sid, root=ROOT, python=cfg, mounts=mounts)
            )
            if view is not None:
                view.register(ws)
            register_wsgit(ws)
            app = enable_apps(ws, APP)
            base = self.pin(TEAM) if self.shared else None
            if self.shared:
                ws.take(base, "project")
            tools = Toolset(ws, session_directory=lambda: peers, schedules=False)
            yield ws, app, tools, primer, base, mounts

    def publish(self, ws, base):
        if not self.shared:
            return
        if self.pin(TEAM) != base or not ws.files.exists("project/__init__.py"):
            raise ValueError("Project moved or missing package")
        with self.store.open(TEAM, root=ROOT) as team:
            outcome = team.index.apply(base, self.pin(ws.session), paths="project")
            if outcome.conflicts:
                raise RuntimeError("Unexpected conflict in serialized run")

    def grade(self, credit):
        saved = list(self.data)
        checks = {}
        try:
            for role in self.active:
                checks[role] = {}
                with self.session(role) as (_, app, *_):
                    for name, (rows, day) in probes().items():
                        self.data[:] = rows
                        self.events.clear()
                        got = http(app, "/api/report?day=" + day)
                        want = expected(role, rows, day, credit)
                        checks[role][name] = {
                            "ok": got == {"status": 200, "body": want},
                            "observed": got,
                            "expected": want,
                            "reads": list(self.events),
                        }
        finally:
            self.data[:] = saved
        return checks
