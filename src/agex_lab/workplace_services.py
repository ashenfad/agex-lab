"""Lab-only service bindings. Names and package provenance select, grants authorize."""

import json
import tomllib
from contextlib import ExitStack, closing, contextmanager
from urllib.parse import urlencode

from nontainer import HostObject, PythonConfig, Store
from nontainer.apps import AppsConfig, enable_apps, request, skill_mounts
from nontainer.commons import Commons

from .benchmark import ROOT
from .library_options import seed_files
from .runner import AgexTraces
from .workplace import DAY, OWNERS, ROLES, Reader, Writer, records

ROUTE = "/api/records"
APP = AppsConfig(request_timeout=5, max_response_bytes=65536)
PRIMER = """Work in /root/task. No external network. Use terminal and run_python. The app guide is skills/building-apps/SKILL.md. Test with ws-curl "$APP_ORIGIN/api/..." (no test_app here). from host import db gives your own disposable database with db.rows() and db.put(row) by string id.
For live data see Commons descriptions. In Python including handlers:
from host import services
rows = services.get("NAME", "/api/records", {"day":"2026-12-15"})
A granted read returns JSON. A dict with an error key means failure. To offer a read, put [service] and routes = ["GET /api/records"] on separate lines of shared/NAME/service.toml beside ABOUT.md. Optional client packages may use services.for_package(__name__).get(path, params). This lab bundles installed packages with your published app.
Test your work. Give a concise report."""


class ServiceStub:
    """Runs in the sandbox. Only data crosses the process boundary."""

    def __init__(self, remote):
        self._remote = remote

    def get(self, name, path, params=None):
        return self._remote.read(name, False, path, params or {})

    def for_package(self, name):
        return PackageStub(self._remote, name)


class PackageStub:
    def __init__(self, remote, name):
        self._remote = remote
        self._name = name

    def get(self, path, params=None):
        return self._remote.read(self._name, True, path, params or {})


class Gateway:
    def __init__(self, lab, ws, caller):
        self._lab = lab
        self._ws = ws
        self._caller = caller

    def _source(self, name, package):
        if not package:
            return self._lab.names.get(name)
        root = name.split(".")[0]
        if not root.isidentifier():
            return None
        if self._ws.files.exists(f"shared/{root}/__init__.py"):
            return f"{self._caller}:shared/{root}"
        if self._ws.files.exists("ws-libs.toml") and self._ws.files.exists(
            f"vendor/{root}/__init__.py"
        ):
            pins = tomllib.loads(self._ws.files.get("ws-libs.toml").decode())[
                "libraries"
            ]
            return pins.get(root, {}).get("source")
        return None

    def read(self, name: str, package: bool, path: str, params: dict):
        source = self._source(name, package)
        lab = self._lab
        event = {
            "name": name,
            "package": package,
            "source": source,
            "path": path,
            "params": params,
            "caller": self._caller,
        }
        lab.calls.append(event)
        if source not in lab.grants:
            event["status"] = "access_denied"
        elif path != ROUTE:
            event["status"] = "unknown_route"
        elif len(urlencode(params)) > 2048:
            event["status"] = "invalid_query"
        else:
            # Only pre-opened provider runtimes, no outbound gateway or writer.
            response = lab.targets[source].dispatch(
                request("GET", ROUTE + "?" + urlencode(params))
            )
            event["status"] = response.status
            if response.status == 200:
                try:
                    return json.loads(response.content)
                except ValueError:
                    pass
            event["status"] = "provider_error"
        return {"error": event["status"]}


def offered(tree):
    for path, body in tree.items():
        bits = path.split("/")
        if len(bits) != 3 or bits[0] != "shared" or bits[2] != "service.toml":
            continue
        if not tree.get(f"shared/{bits[1]}/ABOUT.md", b"").strip():
            continue
        try:
            routes = tomllib.loads(body.decode())["service"]["routes"]
        except (KeyError, TypeError, ValueError):
            continue
        if isinstance(routes, list) and "GET " + ROUTE in routes:
            yield bits[1]


def config(**objects):
    return PythonConfig(host_objects=objects, isolation="process", timeout=10)


class Lab(ExitStack):
    """One isolated ecosystem. Only the fixture loader ever holds producer writes."""

    def __init__(self):
        super().__init__()
        self.store = self.enter_context(
            Store(memory=True, traces={"agex": AgexTraces()})
        )
        self.calls = []
        self.names = {}
        self.targets = {}
        self.grants = set()
        self.sessions = []
        self.writers = {}
        self.tables = {}

    def seed(self, role, tree):
        sid = ROLES[role]
        with self.store.open(sid, root=ROOT) as ws:
            seed_files(ws, tree)
            ws.commit()
        self.sessions.append(sid)

    def add(self, role, tree):
        self.seed(role, tree)
        if role not in OWNERS:
            return
        sid = ROLES[role]
        table = self.tables[role] = {}
        # Fresh store per arm. Pin the same committed code for both runtimes.
        with self.store.open(sid, root=ROOT) as ws:
            publication = self.store.publish(
                ws, role, paths=("app/", "shared/", "vendor/", "ws-libs.toml")
            )

        def runtime(db):
            view = self.enter_context(
                closing(Commons(self.store, sessions=[], viewer=sid, root=ROOT))
            )
            ws = self.enter_context(
                publication.open(python=config(db=db), mounts=view.mounts)
            )
            return enable_apps(ws, APP)

        self.writers[role] = runtime(Writer(table))
        server = runtime(Reader(table))
        for name in offered(tree):
            source = f"{sid}:shared/{name}"
            if name in self.names:
                raise ValueError("Ambiguous service name")
            self.names[name] = source
            self.targets[source] = server
            self.grants.add(source)
        self.populate(role)

    def populate(self, role, changed=False):
        rows = records(role, changed)
        runtime = self.writers[role]
        for row in rows:
            response = runtime.dispatch(
                request(
                    "POST",
                    ROUTE,
                    body=json.dumps(row).encode(),
                    headers={"content-type": "application/json"},
                )
            )
            if not response.ok:
                raise ValueError(
                    f"{role} POST {response.status}: {response.text[:150]}"
                )
        if self.tables[role] != {row["id"]: row for row in rows}:
            raise ValueError(f"{role} did not persist exact rows")
        result = runtime.dispatch(request("GET", ROUTE + "?day=" + DAY))
        if not result.ok or sorted(
            json.loads(result.content), key=lambda r: r["id"]
        ) != sorted([r for r in rows if r["day"] == DAY], key=lambda r: r["id"]):
            raise ValueError(f"{role} incorrect day read")

    @contextmanager
    def session(self, role, publication=None):
        sid = ROLES[role]
        sessions = [] if publication else self.sessions
        with closing(
            Commons(self.store, sessions=sessions, viewer=sid, root=ROOT)
        ) as view:
            mounts = view.mounts
            if not publication:
                mounts = mounts | skill_mounts(root=ROOT)
            gateway = HostObject(
                factory=lambda ws: Gateway(self, ws, sid), stub=ServiceStub
            )
            cfg = config(db=Writer({}), services=gateway)
            opened = (
                publication.open(python=cfg, mounts=mounts)
                if publication
                else self.store.open(sid, root=ROOT, python=cfg, mounts=mounts)
            )
            with opened as ws:
                if not publication:
                    view.register(ws)
                runtime = enable_apps(ws, APP)
                yield ws, runtime, mounts, view.primer

    def publish(self, role):
        with self.store.open(ROLES[role], root=ROOT) as ws:
            return self.store.publish(
                ws, role, paths=("app/", "vendor/", "ws-libs.toml")
            )
