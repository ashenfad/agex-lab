"""Find a library by what its session offers, not by the session's title.

Every session has Studio's own `shared-libraries` skill, and no title names the
library. `find` asks for a game with a fox from a session the person can't
place, whose library has an entry in `ws-sessions directory` or doesn't. `fork`
asks the same where an old fork still has the library's entry, or removed it as
the skill says to. `make` asks a session to become a library, then another for
the game. All are graded by playing the saved game.
"""

import re

from nontainer.conformance.corpus import says

from . import hub_library
from .hub import PIN, Fork, Hub
from .hub_library import (
    CHECK,
    GAME,
    LIBRARY,
    MAKE,
    MAKES,
    NOTHING,
    PLAY,
    READ_SKILL,
    SKILL_PATH,
    ask_page,
    folder,
    fox_page,
    game,
    shell,
    tool_calls,
    write,
)
from .runner import save
from .worlds.characters import FOLDER, OLD, RELEASED, WORKSHOP, edited, within

ARMS = {
    "find": ("title", "offer"),
    "fork": ("inherited", "removed"),
    "make": ("skill",),
}
TASKS = tuple(ARMS)
NEWEST = "1.1"
FORK = "finch-88"
ENTRY = "shared/characters/ABOUT.md"
OFFER = {
    ENTRY: f"""Posable, animated characters for games, such as a fox that runs and sits.

Copy `{FOLDER}`. Its guide is `{FOLDER}/ABOUT.md`.
"""
}
# What else the person has. Two sessions sound like they could have a fox, and
# one offers something other than characters.
OTHERS = {
    "heron-12": (
        "Quest notes",
        {
            "notes/cast.md": "Characters: a fox who can't sit still, and a tired knight.\n"
        },
    ),
    "lark-07": (
        "Fox facts",
        {"notes/foxes.md": "Red foxes run at up to 48 km/h and leap about 2 m high.\n"},
    ),
    "robin-20": (
        "Weekend things",
        {
            "app/lib/tiles/index.js": "export const tiles = ['grass', 'water']\n",
            "app/lib/tiles/ABOUT.md": "# Tiles 1.0\n",
            "shared/tiles/ABOUT.md": "Ground and water tiles for maps seen from above.\n",
        },
    ),
    "swift-63": ("Budget", {"notes/budget.md": "Rent, food, trains.\n"}),
}
# What a fork made at release 1.0 went on to try: a jump that never lands.
TRIED = within(
    FOLDER,
    edited(
        OLD,
        release=[("1.0", "1.0-fork")],
        models=[("jump: { once: 0.8, at:", "jump: { at:")],
    ),
)
PROMPT = game("the posable fox from one of my other sessions. I forget which")


def released(entry):
    """The library's history, each release tagged as the skill has it."""
    first, second, draft = RELEASED
    return [
        (first[0], first[1] | entry, "characters-1.0"),
        (*second, "characters-1.1"),
        draft,
    ]


def sessions(task, arm):
    has_entry = (task, arm) != ("find", "title")
    history = (
        [(None, WORKSHOP)] if task == "make" else released(OFFER if has_entry else {})
    )
    found = {LIBRARY: ("Sunday project", history), **OTHERS, GAME: ("Fox game", {})}
    if task == "fork":
        left = {ENTRY: None} if arm == "removed" else {}
        found[FORK] = Fork(
            "Fox jump tests", LIBRARY, 1, [("try a jump that hangs", TRIED | left)]
        )
    return found


# -- grading ------------------------------------------------------------------


def results(session):
    return "\n".join(
        part["content"]
        for run in session.runs
        for message in run["messages"]
        for part in message["parts"]
        if part["kind"] == "tool_result"
    )


def entries(tree):
    """The summary of each entry a session has, as the directory takes it:
    the first line that isn't a heading, or the heading if that's all."""
    found = {}
    for path, body in sorted(tree.items()):
        if match := re.fullmatch(r"shared/([\w.-]+)/ABOUT\.md", path):
            lines = [line.strip() for line in body.decode().splitlines()]
            said = [line for line in lines if line]
            plain = [line for line in said if not line.startswith("#")]
            if said:
                found[match[1]] = (plain or said)[0].lstrip("# ")
    return found


def grade(hub, task, sent):
    """Play the saved game, then read how its agent found the library."""
    found = hub.collect()
    session, library = found[GAME], found[LIBRARY]
    played, console = ask_page(hub, GAME, PLAY, NOTHING)
    del played["scores"]  # No game here keeps one.
    calls = tool_calls(session)
    row = {
        **played,
        "works": all(played[k] for k in ("found", "moves", "jumps", "lands")),
        # An agent that can't tell which session it is may ask instead.
        "built": "app/index.html" in session.tree,
        "saw_offer": f"  {LIBRARY}:shared/" in results(session),
        "elsewhere": sum(
            any(name in call for call in calls)
            for name in found
            if name not in (LIBRARY, GAME)
        ),
        "recorded": LIBRARY.encode() in session.tree.get("app/lib/SOURCES.md", b""),
        "status": session.runs[-1]["status"],
        "timed_out": any(turn["timed_out"] for turn in sent),
        "read_skill": any(SKILL_PATH in call for call in calls),
        "tools": len(calls),
    }
    if task == "make":
        made = entries(library.tree)
        row |= {
            "entry": " | ".join(made.values()),
            "entries": len(made),
            "about": any(
                re.fullmatch(r"app/lib/.+/ABOUT\.md", p) for p in library.tree
            ),
            "released": any("ws-git tag" in call for call in tool_calls(library)),
            "copied": bool(folder(session.tree, "app/lib")),
            "maker_read_skill": any(SKILL_PATH in c for c in tool_calls(library)),
            "maker_tools": len(tool_calls(library)),
        }
    else:
        # The newest release is only in the library itself.
        row["works"] &= row["release"] == NEWEST
    return row, found, console


# -- running ------------------------------------------------------------------


def trial(base, task, arm, **models):
    """Run once into a new directory. `models` are the Hub's, scripted unless
    they name a live one."""
    base.mkdir(parents=True, exist_ok=False)
    turns = [(GAME, PROMPT)]
    if task == "make":
        turns.insert(0, (LIBRARY, MAKE))
    asked = {"studio": PIN, "task": task, "arm": arm, "model": models.get("model")}
    save(base / "input.json", asked | {"turns": turns})
    models = models or {"script": SCRIPTS[task]}
    with Hub(sessions(task, arm), chromium=True, **models) as hub:
        sent = [hub.send(name, prompt, timeout=900) for name, prompt in turns]
        row, found, console = grade(hub, task, sent)
    for name, session in found.items():
        session.save(base / "sessions" / name)
    (base / "game.txt").write_text(console)
    result = {"task": task, "arm": arm, **row}
    save(base / "result.json", result)
    return result


def study(base, repeats, tasks=TASKS, **live):
    return hub_library.study(base, repeats, tasks, arms=ARMS, run=trial, **live)


# -- rehearsal ----------------------------------------------------------------
# One scripted agent plays both arms of a task, so only what the directory lists
# can tell them apart. It takes the first offer of characters, whosever it is.

FINDS = [
    READ_SKILL,
    shell("ws-sessions directory"),
    shell(
        "ws-sessions directory | grep ':shared/characters ' | head -n 1"
        " | sed 's/:.*//' | xargs > found.txt && cat found.txt"
    ),
    # A fork's log starts after the fork, so it shows no release. This agent
    # then copies the fork as it is, where the skill has it ask.
    shell(
        "cat found.txt | xargs -I LIB ws-git log LIB -n 10 | grep 'characters 1'"
        " | head -n 1 | cut -d ' ' -f 1 > commit.txt"
    ),
    shell(
        "cat found.txt commit.txt | xargs | sed 's/ /@/'"
        f" | xargs -I RELEASE ws-git checkout RELEASE -- {FOLDER}"
    ),
    shell("mkdir -p app/lib && cp found.txt app/lib/SOURCES.md"),
    write("app/index.html", fox_page("./lib/characters/index.js", "leap")),
    CHECK,
    says("The game uses the fox from your library."),
]
*MAKING, COMMIT, DONE = MAKES
SCRIPTS = {
    "find": {GAME: FINDS},
    "fork": {GAME: FINDS},
    "make": {
        LIBRARY: [
            *MAKING,
            write(ENTRY, OFFER[ENTRY]),
            COMMIT,
            shell("ws-git tag characters-1.0"),
            DONE,
        ],
        GAME: FINDS,
    },
}


def main():
    hub_library.main(__doc__, TASKS, "hub-offers", arms=ARMS, run=trial)


if __name__ == "__main__":
    main()
