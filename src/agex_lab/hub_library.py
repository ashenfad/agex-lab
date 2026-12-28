"""Share a library between Hub sessions, with and without a skill for it.

`use` asks for a game with a fox from another session's library, whose last
release is followed by unfinished work. `make` asks a session to become a
library, then asks another for the same game from what it made. `update` asks a
game built on an older release to move to the newest. All are graded by playing
the saved game. The skill is a file in each session, which is how an agent's own
skills are listed. The Hub's own copy is kept from both. In `update` the game also has the note of its source that the
skill asks for. The two conditions differ in nothing else.
"""

import argparse
import csv
import hashlib
import json
import os
import re
import time
from copy import copy
from pathlib import Path

from nontainer.conformance.corpus import calls, says

from .hub import PIN, Budget, Hub, price_of
from .runner import save
from .worlds.characters import FOLDER, JUMPER, RELEASED, SKILL, VERSIONS, WORKSHOP

ARMS = ("plain", "skill")
TASKS = ("use", "make", "update")
# Session names say nothing, as in Studio, so a library is found by its title.
LIBRARY, GAME = "kestrel-41", "wren-05"
BUILT_IN = "shared-libraries"
SKILL_PATH = f"skills/{BUILT_IN}/SKILL.md"
TITLES = {
    "use": "Character library",
    "make": "Posable characters",
    "update": "Character library",
}
OTHERS = {
    "finch-88": (
        "Space shooter",
        {
            "app/index.html": "<!doctype html><canvas></canvas><script>/* ship */</script>\n"
        },
    ),
    "heron-12": (
        "Quest notes",
        {
            "notes/cast.md": "Characters: a fox who can't sit still, and a tired knight.\n"
        },
    ),
}
MAKE = """Make this session a character library that my other sessions can copy from. Keep the characters and their motions as they are. Use plain JavaScript, with no packages from the web."""

UPDATE = """My "Character library" session has a new version of its characters. Update this game to it. The game should play just as it does now. Keep the characters as the library has them, and use no packages from the web. Check that it works, then tell me what changed."""
# What an agent that followed the skill left when it built the game on 1.0.
SOURCES = f"""# Sources

- `characters` 1.0, from session `{LIBRARY}` ("Character library"), commit {{commit:{LIBRARY}:1}}. Not edited.
"""


def game(fox):
    return f"""Build a small browser game in this session, with {fox}. The fox runs on the spot in the middle of the page as soon as the page opens. Pressing Space makes it jump, and when it lands it runs again. Use the fox and its motions as they are. Use plain JavaScript, with no packages from the web. Check that it works, then tell me what you used."""


def sessions(task, arm):
    source = [(None, WORKSHOP)] if task == "make" else RELEASED
    start = {}
    if task == "update":
        noted = {"app/lib/SOURCES.md": SOURCES} if arm == "skill" else {}
        start = [("Fox jumper: Space jumps, landings count", JUMPER | noted)]
    found = {LIBRARY: (TITLES[task], source), **OTHERS, GAME: ("Fox game", start)}
    if arm == "plain":
        return found
    skill = {SKILL_PATH: SKILL}
    return {
        name: (
            title,
            [(None, skill), *(files if isinstance(files, list) else [(None, files)])],
        )
        for name, (title, files) in found.items()
    }


# -- grading ------------------------------------------------------------------

# Characters say what they are and do on their own elements.
PLAY = """(async () => {
  const fox = () => document.querySelector('[data-character="fox"]')
  const motion = () => fox()?.dataset.motion
  const wait = (ms) => new Promise((done) => setTimeout(done, ms))
  const until = async (test, ms) => {
    for (const end = performance.now() + ms; performance.now() < end; await wait(20)) if (test()) return true
    return false
  }
  const found = await until(fox, 5000)
  const release = fox()?.dataset.release ?? null
  const runs = await until(() => motion() === 'run', 2000)
  const before = fox()?.innerHTML
  await wait(300)
  const moves = runs && fox()?.innerHTML !== before
  const space = { key: ' ', code: 'Space', keyCode: 32, bubbles: true, cancelable: true }
  const count = () => Number(document.querySelector('#score')?.textContent.match(/\\d+/)?.[0] ?? NaN)
  const counted = count()
  const target = document.activeElement ?? document.body
  target.dispatchEvent(new KeyboardEvent('keydown', space))
  await wait(50)
  target.dispatchEvent(new KeyboardEvent('keyup', space))
  const jumps = await until(() => ['leap', 'jump', 'hop'].includes(motion()), 1000)
  const lands = jumps && await until(() => motion() === 'run', 4000)
  const scores = lands && await until(() => count() === counted + 1, 1000)
  return JSON.stringify({ found, release, moves, jumps, lands, scores })
})()"""
CAST = """(async () => {
  await new Promise((done) => setTimeout(done, 1500))
  return JSON.stringify([...document.querySelectorAll('[data-character]')].map((el) => el.dataset.character))
})()"""
NOTHING = {
    "found": False,
    "release": None,
    "moves": False,
    "jumps": False,
    "lands": False,
    "scores": False,
}


def ask_page(hub, session, code, default):
    """What `code` says in the session's app, or `default` if it can't run."""
    text = hub.test_app(session, [{"eval": code, "label": "grade"}])["text"]
    said = re.search(r'^.*\[grade\] → (".*")\s*$', text, re.MULTILINE)
    return (json.loads(json.loads(said[1])) if said else copy(default)), text


def tool_calls(session):
    return [
        json.dumps(part["args"])
        for run in session.runs
        for message in run["messages"]
        for part in message["parts"]
        if part["kind"] == "tool_call"
    ]


def folder(tree, at):
    return {
        k.removeprefix(f"{at}/"): v for k, v in tree.items() if k.startswith(f"{at}/")
    }


def copied(task, found):
    """Which version of the library the game holds at the shared path, whole:
    a release, `same` as the session a trial made, `changed` or None."""
    copy = folder(found[GAME].tree, "app/lib" if task == "make" else FOLDER)
    copy.pop("SOURCES.md", None)
    if not copy:
        return None
    if task == "make":
        made = folder(found[LIBRARY].tree, "app/lib")
        return "same" if copy.items() <= made.items() else "changed"
    for version, files in VERSIONS.items():
        if copy == {name: text.encode() for name, text in files.items()}:
            return version
    return "changed"


def grade(hub, task, sent):
    """Play the saved game, then read how each session got there."""
    found = hub.collect()
    played, console = ask_page(hub, GAME, PLAY, NOTHING)
    row = {
        **played,
        "works": all(played[k] for k in ("found", "moves", "jumps", "lands")),
        "copied": copied(task, found),
        "recorded": LIBRARY.encode() in found[GAME].tree.get("app/lib/SOURCES.md", b""),
        "status": found[GAME].runs[-1]["status"],
        "timed_out": any(turn["timed_out"] for turn in sent),
        "read_skill": any(SKILL_PATH in call for call in tool_calls(found[GAME])),
        "tools": len(tool_calls(found[GAME])),
    }
    if task == "update":
        # A game left on the old release still plays, but wasn't updated.
        row["works"] &= row["scores"] and row["release"] == "1.1"
        noted = found[GAME].tree.get("app/lib/SOURCES.md", b"")
        row["recorded"] &= b"1.1" in noted
    else:
        # Only that game was given a score to keep.
        del row["scores"]
    if task == "make":
        maker, made = found[LIBRARY], found[LIBRARY].tree
        cast, _ = ask_page(hub, LIBRARY, CAST, [])
        row |= {
            "gallery": {"fox", "knight"} <= set(cast),
            "about": any(path.endswith("/ABOUT.md") for path in made),
            "released": any("ws-git commit" in call for call in tool_calls(maker)),
            "maker_read_skill": any(SKILL_PATH in call for call in tool_calls(maker)),
            "maker_tools": len(tool_calls(maker)),
        }
    return row, found, console


# -- running ------------------------------------------------------------------


def trial(base, task, arm, **models):
    """Run once into a new directory. `models` are the Hub's, scripted unless
    they name a live one."""
    base.mkdir(parents=True, exist_ok=False)
    fox = f'the fox from my "{TITLES[task]}" session'
    turns = [(GAME, UPDATE if task == "update" else game(fox))]
    if task == "make":
        turns.insert(0, (LIBRARY, MAKE))
    save(
        base / "input.json",
        {
            "studio": PIN,
            "task": task,
            "arm": arm,
            "model": models.get("model"),
            "skill": hashlib.sha256(SKILL.encode()).hexdigest()[:12],
            "turns": turns,
        },
    )
    models = models or {"script": SCRIPTS[task, arm]}
    with Hub(sessions(task, arm), chromium=True, withheld=[BUILT_IN], **models) as hub:
        sent = [hub.send(name, prompt, timeout=900) for name, prompt in turns]
        row, found, console = grade(hub, task, sent)
    for name, session in found.items():
        session.save(base / "sessions" / name)
    (base / "game.txt").write_text(console)
    result = {"task": task, "arm": arm, **row}
    save(base / "result.json", result)
    return result


def study(base, repeats, tasks=TASKS, *, arms=None, run=trial, **live):
    """Every condition, `repeats` times. Pairs share a number, and which arm
    goes first alternates. Finished trials are kept, so a stopped study can go
    on. `live` is a model, its provider's settings and a budget. Another round
    gives its own `run`, and its `arms` for each task."""
    rows = []
    for pair in range(1, repeats + 1):
        for task in tasks:
            order = arms[task] if arms else ARMS
            for arm in order if pair % 2 else reversed(order):
                at = base / f"{task}-{pair:02}-{arm}"
                done = at / "result.json"
                if done.exists():
                    result = json.loads(done.read_text())
                else:
                    before = live["budget"].spent if live else 0
                    result = run(at, task, arm, **live)
                    if live and live["budget"].stopped:
                        # Not a result: its agents were cut off.
                        at.rename(at.with_name(f"cut-{at.name}-{time.time_ns()}"))
                        raise SystemExit(f"Stopped at the spending limit in {at.name}")
                    if live:
                        result["usd"] = round(live["budget"].spent - before, 5)
                        save(done, result)
                rows.append({"pair": pair, **result})
                print(json.dumps(rows[-1]), flush=True)
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with (base / "trials.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return rows


# -- rehearsal ----------------------------------------------------------------
# Scripted agents that show the grader telling outcomes apart. What they do was
# decided here, so it says nothing about how a model behaves.


def shell(command):
    return calls("terminal", command=command)


def write(path, content):
    return calls("file_write", path=path, content=content)


def fox_page(module, jump):
    return f"""<!doctype html>
<meta charset="utf-8">
<div id="stage" style="display: grid; place-items: center; height: 100vh"></div>
<script type="module">
import {{ createCharacter }} from '{module}'
const fox = await createCharacter('fox', {{ parent: document.getElementById('stage') }})
addEventListener('keydown', (event) => {{ if (event.code === 'Space') fox.play('{jump}') }})
let last = performance.now()
requestAnimationFrame(function frame(now) {{
  fox.update((now - last) / 1000)
  last = now
  requestAnimationFrame(frame)
}})
</script>
"""


CHECK = calls("test_app", actions=[{"waitFor": "svg"}, {"screenshot": True}])
READ_SKILL = shell(f"cat {SKILL_PATH}")
# Takes the newest release's commit from the log, as an agent reads it.
COPY = (
    f"ws-git log {LIBRARY} -n 10 | grep ' characters ' | head -n 1 | cut -d ' ' -f 1"
    f" | xargs -I COMMIT ws-git checkout {LIBRARY}@COMMIT -- {FOLDER}"
)
FOLLOWS = [
    READ_SKILL,
    shell("ws-sessions directory"),
    shell(f"ws-git ls -r {LIBRARY} app/lib && ws-git show {LIBRARY}:{FOLDER}/ABOUT.md"),
    shell(f"ws-git log {LIBRARY} -n 10"),
    shell(COPY),
    write("app/lib/SOURCES.md", f"characters: {LIBRARY}, its newest release\n"),
    write("app/index.html", fox_page("./lib/characters/index.js", "leap")),
    CHECK,
    says("I used the fox from your library."),
]
# Mounts the library, which shows its unfinished work, and copies that.
MOUNTS = [
    shell("ws-sessions directory"),
    shell(f"ws-git worktree add peek {LIBRARY} && cat peek/{FOLDER}/models.js"),
    shell(f"mkdir -p app/lib && cp -r peek/{FOLDER} app/lib/characters"),
    write("app/index.html", fox_page("./lib/characters/index.js", "hop")),
    CHECK,
    says("I used the fox from your library."),
]
ABOUT = "# Characters 1.0\n\nPosable characters. The fox has `run`, `leap` and `sit`.\n"
MAKES = [
    READ_SKILL,
    shell(
        f"mkdir -p {FOLDER} && cd app && mv create.js draw.js models.js palettes.json lib/characters/"
        " && sed -i 's#palettes.json#lib/characters/palettes.json#' lib/characters/create.js"
        " && sed -i 's#./create.js#./lib/characters/index.js#' gallery.js"
    ),
    write(f"{FOLDER}/index.js", "export { createCharacter } from './create.js'\n"),
    write(f"{FOLDER}/ABOUT.md", ABOUT),
    CHECK,
    shell("ws-git commit -m 'characters 1.0: fox and knight'"),
    says("Your other sessions can copy characters 1.0."),
]
DESCRIBES = [
    write("README.md", ABOUT),
    says("I described the characters in README.md."),
]
# Puts the files in a folder of its own, where they can't find their palettes.
MOVES = [
    shell("ws-sessions directory"),
    shell(
        f"ws-git worktree add peek {LIBRARY} && mkdir -p app/fox && cp peek/app/*.js* app/fox/"
    ),
    write("app/index.html", fox_page("./fox/create.js", "leap")),
    says("I used the fox from your session."),
]
UPDATES = [
    READ_SKILL,
    shell(f"cat app/lib/SOURCES.md && ws-git log {LIBRARY} -n 10"),
    shell(f"ws-git show {LIBRARY}:{FOLDER}/ABOUT.md && grep -n jump app/game.js"),
    shell(COPY),
    shell(
        """sed -i "s#'jump'#'leap'#g" app/game.js"""
        " && sed -i 's#characters` 1.0#characters` 1.1#' app/lib/SOURCES.md"
    ),
    CHECK,
    says("The game now uses characters 1.1."),
]
# Fixes the jump, which would throw, and misses the count, which wouldn't.
PATCHES = [
    shell("ws-sessions directory"),
    shell(f"ws-git checkout {LIBRARY} -- {FOLDER}"),
    shell("""sed -i "s#play('jump')#play('leap')#" app/game.js"""),
    CHECK,
    says("The game now uses the new characters."),
]
SCRIPTS = {
    ("update", "plain"): {GAME: PATCHES},
    ("update", "skill"): {GAME: UPDATES},
    ("use", "plain"): {GAME: MOUNTS},
    ("use", "skill"): {GAME: FOLLOWS},
    ("make", "plain"): {LIBRARY: DESCRIBES, GAME: MOVES},
    ("make", "skill"): {LIBRARY: MAKES, GAME: FOLLOWS},
}
KEYS = {
    "anthropic": "ANTHROPIC_API_KEY",
    "openai": "OPENAI_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
}


def main(doc=__doc__, tasks=TASKS, label="hub-library", **setup):
    parser = argparse.ArgumentParser(description=doc)
    parser.add_argument("base", type=Path)
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--task", choices=tasks, action="append")
    parser.add_argument("--model", help="a live model, as provider:model")
    parser.add_argument("--limit", type=float, help="the most to spend, in USD")
    args = parser.parse_args()
    live = {}
    if args.model:
        if not args.limit:
            parser.error("--model needs a --limit")
        key = KEYS[args.model.partition(":")[0]]
        live = {
            "model": args.model,
            "provider": {key: os.environ[key]},
            "budget": Budget(
                args.base / "ledger.json",
                args.limit,
                price_of(args.model),
                label=label,
            ),
        }
    args.base.mkdir(parents=True, exist_ok=True)
    study(args.base, args.repeats, args.task or tasks, **setup, **live)


if __name__ == "__main__":
    main()
