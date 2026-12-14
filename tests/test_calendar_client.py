"""Can an author and a consumer use the same client against a published app?"""

import inspect
import json
from contextlib import closing

import pytest

pytest.importorskip("nontainer.commons")

from nontainer import PythonConfig, Store
from nontainer.apps import enable_apps, request
from nontainer.commons import Commons

from agex_lab.library_options import library_options


class ExampleDB:
    def __init__(self, name):
        self.name = name

    def events(self):
        return [self.name]


class CalendarService:
    """A deliberately narrow handle supplied by this test's embedder."""

    def __init__(self, runtime):
        self._runtime = runtime

    def list_events(self):
        response = self._runtime.dispatch(request("GET", "/api/events"))
        assert response.status == 200, response.content
        return json.loads(response.content)["entries"]


@pytest.mark.skipif(
    not {"managed", "libraries"}.intersection(inspect.signature(Commons).parameters),
    reason="requires Round 19 SDK",
)
def test_author_and_consumer_share_client_but_execute_in_distinct_sessions():
    with Store(memory=True) as store:
        with store.open("maker") as owner:
            owner.files.write(
                "app/api/events.py",
                "from host import db\ndef get(req): return {'entries': db.events()}",
            )
            owner.files.write("shared/agenda/ABOUT.md", "Shared calendar client")
            owner.files.write(
                "shared/agenda/__init__.py",
                "from host import calendar_service\ndef events(): return calendar_service.list_events()",
            )
            owner.commit()
            publication = store.publish(owner, "agenda")
        backend = PythonConfig(
            host_objects={"db": ExampleDB("calendar")}, isolation="process"
        )
        with publication.open(python=backend) as server:
            assert not server.files.exists("shared/agenda/__init__.py")
            service = CalendarService(enable_apps(server))
            for sid in ("maker", "other"):
                cfg = PythonConfig(
                    host_objects={"db": ExampleDB(sid), "calendar_service": service},
                    isolation="process",
                )
                view = Commons(
                    store,
                    sessions=["maker"],
                    viewer=sid,
                    **library_options(implicit=True),
                )
                with (
                    closing(view),
                    store.open(sid, mounts=view.mounts, python=cfg) as ws,
                ):
                    view.register(ws)
                    if sid != "maker":
                        assert ws.terminal("ws-lib install agenda")
                    result = ws.run_python(
                        "from host import db\nfrom agenda import events\nprint(db.events(), events())"
                    )
                    assert result.stdout.strip() == f"['{sid}'] ['calendar']", (
                        result.error
                    )

            # The pin persists if access is withdrawn. It cannot grant itself
            # a connection or fall back to reading the other session's database.
            offline = Commons(
                store, sessions=[], viewer="other", **library_options(implicit=True)
            )
            with (
                closing(offline),
                store.open(
                    "other",
                    mounts=offline.mounts,
                    python=PythonConfig(
                        host_objects={"db": ExampleDB("other")}, isolation="process"
                    ),
                ) as ws,
            ):
                assert ws.files.exists("vendor/agenda/__init__.py")
                denied = ws.run_python("from agenda import events\nprint(events())")
                assert denied.error and "calendar_service" in str(denied.error), denied

            # The owner's separate summary route can use the same client in a
            # frozen publication if the embedder bundles and binds it explicitly.
            with store.open("maker") as owner:
                owner.files.write(
                    "app/api/summary.py",
                    "from agenda import events\ndef get(req): return {'summary': events()}",
                )
                owner.commit()
                summary = store.publish(
                    owner, "summary", paths=("app/api/summary.py", "shared/agenda/")
                )

            empty = Commons(
                store,
                sessions=[],
                viewer="summary",
                **library_options(implicit=True),
            )
            with (
                closing(empty),
                summary.open(
                    python=PythonConfig(
                        host_objects={"calendar_service": service}, isolation="process"
                    ),
                    mounts=empty.mounts,
                ) as published,
            ):
                result = enable_apps(published).dispatch(request("GET", "/api/summary"))
                assert result.status == 200, result.content
                assert json.loads(result.content) == {"summary": ["calendar"]}
