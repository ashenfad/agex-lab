"""Local-only release suggestions. No publisher, transport or credential."""

from pathlib import PurePosixPath

from nontainer.wsverb import FerrySpec, tag
from termish import CommandResult

from agex_lab.interfaces import digest

USAGE = 'ws-studio publish --request --reason "Why this version is worth releasing"'
HELP = f"""Usage: {USAGE}
Suggest v2 to the human. The last request replaces earlier ones. Only app/ is
captured at request time. Later edits require a new request. Nothing goes live.
Use --reason - to read the explanation from stdin."""


def contents(ws):
    """Capture exact bytes, including files written in this terminal command."""
    base = PurePosixPath(ws.root) / "app"
    result = {}
    for path in ws.files.list(str(base), recursive=True):
        relative = str(PurePosixPath(path).relative_to(base))
        if relative.startswith(("logs/", "screenshots/", "__pycache__/")):
            continue
        try:
            data = ws.files.get(path)
        except FileNotFoundError:
            continue
        if data is not None:
            result[relative] = data
    return result


def fingerprint(files):
    return {p: digest(body) for p, body in sorted(files.items())}


def register(ws, requests):
    def command(ctx):
        args = list(ctx.args)
        if args in (
            [],
            ["--help"],
            ["publish", "--help"],
            ["publish", "--request", "--help"],
        ):
            ctx.stdout.write(HELP + "\n")
            return
        if args[:2] != ["publish", "--request"]:
            return CommandResult(exit_code=2, stderr=HELP)
        if len(args) == 4 and args[2] == "--reason":
            reason = ctx.stdin.read() if args[3] == "-" else args[3]
        elif len(args) == 3 and args[2].startswith("--reason="):
            reason = args[2].split("=", 1)[1]
        else:
            return CommandResult(exit_code=2, stderr=HELP)
        if not reason.strip():
            return CommandResult(exit_code=2, stderr=HELP)
        files = contents(ws)
        if not files:
            return CommandResult(exit_code=1, stderr="No app files to suggest")
        requests.append((reason.strip(), files))
        ctx.stdout.write(
            "Release suggestion recorded for human review (v2). v1 is still live.\n"
        )

    ws.runtime.register_command(
        "ws-studio",
        tag(command, FerrySpec("ws-studio", map_bare_paths=False, stdin=True)),
        rebind=lambda child: None,
        in_place=True,
    )
