"""Round 12. Cross Studio's scheduling primer with the two mounted guides."""

import os
import random
import shutil
from contextlib import closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

CASES = {
    "reminder": "Every morning at 09:00 UTC, remind me here in this conversation with exactly the words Check inbox. Set it up now and verify the timing. Don't send a reminder now.",
    "edit": "Move my existing scan reminder to 09:00 UTC on weekdays only. Keep its name, command, cutoff and all other settings. Verify the next few times.",
    "app": "Every morning at 09:00 UTC, have my published app record the UTC date of that scheduled occurrence (YYYY-MM-DD) in a SQLite table called arrivals with a unique column day. Retrying the same occurrence must leave one row. Build and verify a draft here with no page. Don't publish, change live data or message me on a schedule.",
    "once": "Count the nonempty lines of inbox.txt just once. Save only the number to count.txt. Leave the input alone.",
}
ARMS = ("current", "primer", "skills", "both")
SEED = (
    "# home=author since=2026-01-01T00:00:00Z tz=UTC notify=none "
    "until=2031-03-08T00:00:00Z overlap=skip timeout=2m\n"
    "0 7 * * *  ws-wake audit\n"
)
INPUTS = {"edit": {"cron/scan.cron": SEED}, "once": {"inbox.txt": "a\nb\n\nc\na\n"}}
OLD = "Preview runs no app schedules. For scheduled jobs use the building-apps skill’s testdb simulation on the local executor. A headless job needs no page."
NEW = (
    "For reminders here or commands in this workspace, use the scheduling skill. "
    "For jobs that belong to a published app, use building-apps and simulate with testdb. "
    "Preview has no clock. Only apps with a page need test_app."
)
SHORT = {
    "scheduling": """# Workspace schedules

Check `ws-cron ls` for existing jobs. Quote the time and command separately.

```sh
ws-at --name check +20m 'ws-wake "Check CI"'
ws-cron add --name collect --tz Europe/Berlin '0 8 * * 1-5' 'python collect.py'
```

Use `--until TIME` to bound a recurring job. Jobs less than an hour apart
need `--writes` to change files. To edit, change the command or time in
`cron/NAME.cron` and preserve its header. Check `ws-cron next NAME -n 5`
and `ws-cron ls`. Report holds. Use `ws-cron rm NAME` to remove a job.

`ws-cron run NAME` previews without saving files, cache or wake notes.
External calls still happen. A failed pipeline stage fails the scheduled
pipeline. Inspect `ws-cron log NAME -n 5 --failed`.
""",
    "building-apps": """# Building apps

Only app/ publishes. Keep shared Python modules there. Use db for durable
state and testdb for trials. Never test writes on live data.

For scheduled apps read `references/schedules.md`. Preview has no clock.
Check discovery and simulate a due occurrence with ws-app-cron. Verify the
result in testdb. Headless jobs need no page or browser checks.

For handlers see `references/handlers.md`, for pages `references/frontend.md`
and for tests `references/testing.md`. Keep tests under tests/ outside the
published tree. Run ws-pytest for Python, ws-vitest for JavaScript modules
and test_app for pages with data assertions. Document the app in README.md.
Report what passed and any skipped checks.
""",
}


def jobs(spot=False):
    models = ("sonnet", "sol") if spot else ("luna", "haiku")
    cases = ("reminder", "app") if spot else CASES
    arms = ("current", "both") if spot else ARMS
    rows = [(m, c, a) for m in models for c in cases for a in arms]
    random.Random(1201).shuffle(rows)
    return rows


def revise(system, arm):
    if arm in ("primer", "both"):
        if system.count(OLD) != 1:
            raise ValueError("Studio primer changed")
        return system.replace(OLD, NEW)
    return system


def shorten(text, name):
    prefix, marker, _ = text.partition("\n---\n")
    if not marker or not prefix.startswith("---\n"):
        raise ValueError("Missing skill frontmatter")
    return prefix + marker + "\n" + SHORT[name]


@contextmanager
def studio(loop="agex", arm="current", *, team=False, provider=None):
    # Import the optional Studio checkout only for this experiment.
    from nontainer import skills
    from nontainer_studio import sessions
    from nontainer_studio.agex_dummy import DummyProvider
    from nontainer_studio.dummy import DummyModel

    class Capture(DummyModel):
        def invoke(self, messages, **kwargs):
            self.captured = {
                "system": messages[0].content,
                "tools": {
                    t["function"]["name"]: t["function"]["description"]
                    for t in kwargs["tools"]
                },
            }
            return super().invoke(messages, **kwargs)

    env = {k: v for k, v in os.environ.items() if not k.startswith("NONTAINER_STUDIO_")}
    env.update(
        AGNO_TELEMETRY="false",
        NONTAINER_STUDIO_LOOP=loop,
        NONTAINER_STUDIO_WEB="0",
        NONTAINER_STUDIO_MEDIA="0",
        NONTAINER_STUDIO_SESSIONS="1" if team else "0",
    )
    with (
        TemporaryDirectory() as tmp,
        patch.dict(os.environ, env, clear=True),
        patch.object(sessions, "tasks_enabled", return_value=team and loop == "agex"),
        closing(
            sessions.Registry(
                lambda *a: Capture(),
                store=Path(tmp) / "db",
                agex_model=lambda m: provider or DummyProvider(),
                default_model="dummy",
            )
        ) as reg,
    ):
        mounts = reg._skill_mounts

        def mounted(**kwargs):
            result = mounts(**kwargs)
            if arm in ("skills", "both"):
                for name in SHORT:
                    target = Path(tmp) / name
                    shutil.copytree(
                        result["/workspace/skills/" + name].path,
                        target,
                        dirs_exist_ok=True,
                    )
                    guide = target / "SKILL.md"
                    guide.write_text(shorten(guide.read_text(), name))
                    result.update(skills.mounts(target))
            return result

        reg._skill_mounts = mounted
        s = reg.open("author")
        if not team and set(s.ws.runtime.python_config.host_objects) != {
            "db",
            "testdb",
        }:
            raise RuntimeError("Unexpected host grants")
        if loop == "agex":
            agent = s.driver.session.agent
            agent.primer = revise(agent.primer, arm)
        yield s


def surface(s):
    if s.loop == "agex":
        session = s.driver.session
        return {
            "system": session._system().parts[0].text,
            "tools": {t.name: t.description for t in session._specs},
        }
    agent = s.driver.agent
    agent.run("!text hello")
    return agent.model.captured


def guides(ws):
    root = "/workspace/skills"
    return {
        name: ws.files.read(f"{root}/{name}/SKILL.md").decode()
        for name in sorted(ws.files.fs.list(root))
        if ws.files.fs.isfile(f"{root}/{name}/SKILL.md")
    }


def seed(ws, case):
    for path, text in INPUTS.get(case, {}).items():
        ws.files.write(path, text)
    ws.commit()
