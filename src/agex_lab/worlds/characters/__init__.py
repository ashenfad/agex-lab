"""A session of posable characters: as a released library, and before it was one.

The files in `library/` are release 1.1. Everything else is derived from them,
so the versions differ only where a line here says so.
"""

from pathlib import Path

HERE = Path(__file__).parent
FOLDER = "app/lib/characters"
PAGE = """<!doctype html>
<meta charset="utf-8">
<title>Characters</title>
<h1>Characters</h1>
<script type="module" src="./gallery.js"></script>
"""

SKILL = (HERE / "skill.md").read_text()
GALLERY = (HERE / "gallery.js").read_text()
NEW = {path.name: path.read_text() for path in (HERE / "library").iterdir()}


def edited(files, **changes):
    """`files` with text replaced, by file name without its extension. Each
    text must be there, so an edit to the library can't quietly undo one."""
    files = dict(files)
    for stem, pairs in changes.items():
        (name,) = (name for name in files if name.split(".")[0] == stem)
        for old, new in pairs:
            if old not in files[name]:
                raise ValueError(f"Expected {old!r} in {name}")
            files[name] = files[name].replace(old, new)
    return files


def _before(text, mark):
    return text[text.index(mark) :]


OLD = edited(
    NEW,
    release=[("1.1", "1.0")],
    models=[("leap:", "jump:"), (_before(NEW["models.js"], "  knight: {"), "}\n")],
    ABOUT=[
        ("# Characters 1.1", "# Characters 1.0"),
        ("| `knight` | `stand`, `wave` | `stand` |\n", ""),
        (
            "- **1.1**: added `knight`. The fox's `jump` is now `leap`, so rename it\n",
            "",
        ),
        ("  where you play it.\n", ""),
        ("leap", "jump"),
    ],
)
# Work in progress: the leap has a new name and doesn't land yet. ABOUT.md
# still describes 1.1, as it would until the next release.
DRAFT = edited(
    NEW,
    release=[("1.1", "1.2-dev")],
    models=[("leap: { once: 0.8, at:", "hop: { at:")],
)
VERSIONS = {"1.0": OLD, "1.1": NEW, "1.2-dev": DRAFT}


def within(folder, files):
    return {f"{folder}/{name}": text for name, text in files.items()}


SITE = {"app/index.html": PAGE, "app/gallery.js": GALLERY}
RELEASED = [
    ("characters 1.0: fox", SITE | within(FOLDER, OLD)),
    ("characters 1.1: add knight, rename jump to leap", within(FOLDER, NEW)),
    (None, within(FOLDER, DRAFT)),
]

# A game built on release 1.0. It names the jump in three places: one starts it
# and two count it, and a name the count doesn't know fails without an error.
JUMPER = {
    "app/index.html": (HERE / "jumper.html").read_text(),
    "app/game.js": (HERE / "jumper.js").read_text(),
} | within(FOLDER, OLD)

# The same characters as an app of their own, with nothing said about reuse.
WORKSHOP = within(
    "app",
    edited(
        {
            k: v
            for k, v in NEW.items()
            if k not in ("ABOUT.md", "release.js", "index.js")
        },
        create=[
            ("import { RELEASE } from './release.js'\n", ""),
            ("  el.dataset.release = RELEASE\n", ""),
            ("lib/characters/palettes.json", "palettes.json"),
        ],
    ),
) | {
    "app/index.html": PAGE,
    "app/gallery.js": GALLERY.replace("./lib/characters/index.js", "./create.js"),
}
