"""Factorial comparison of a shared-watch command and a mounted listing path."""

from contextlib import ExitStack, contextmanager
from dataclasses import replace
from io import StringIO
from types import SimpleNamespace
from unittest.mock import patch

from nontainer import wswatch
from nontainer.commons import Commons

from . import round36, round38

ARMS = ("control", "watch", "listing", "both")
READ = "ws-watch read .memory:shared/memory/MEMORY.md"
HINT = f"Read again with {READ}"
PLAIN = "memory\t.memory\t"
PATH = "/commons/memory/\t.memory\t"


@contextmanager
def presentation(arm):
    """Limit the two render changes to a single disposable reader process."""
    if arm not in ARMS:
        raise ValueError(arm)
    render = wswatch._render
    lookup = Commons._lookup

    def with_command(before, now, mode="diff", *, command=None):
        text = render(before, now, mode, command=command)
        if not command:
            return text
        action = command()
        if not action.startswith("ws-watch read ") or text.endswith(f"run: {action}]"):
            return text
        title, _, body = text.partition("\n")
        result = f"{title}\nRead again with {action}\n{body}"
        if len(result) > wswatch._MAX_CHARS:
            suffix = f"\n[truncated, run: {action}]"
            return text[: wswatch._MAX_CHARS - len(suffix)] + suffix
        return result

    def with_path(view, ctx, caller, allowed):
        if list(ctx.args) != ["ls"]:
            return lookup(view, ctx, caller, allowed)
        output = StringIO()
        status = lookup(
            view, SimpleNamespace(args=ctx.args, stdout=output), caller, allowed
        )
        for line in output.getvalue().splitlines(keepends=True):
            name, rest = line.split("\t", 1)
            # Normalize either SDK generation before replaying the original display.
            alias = name.removeprefix("/commons/").removesuffix("/")
            display = f"/commons/{alias}/" if arm in ("listing", "both") else alias
            ctx.stdout.write(f"{display}\t{rest}")
        return status

    with ExitStack() as stack:
        if arm in ("watch", "both"):
            stack.enter_context(patch.object(wswatch, "_render", with_command))
        stack.enter_context(patch.object(Commons, "_lookup", with_path))
        yield


STUDY = replace(
    round38.STUDY,
    number=39,
    arms=ARMS,
    fixed_reminder="cited",
    presentation=presentation,
    scripted_reads=("ws-commons ls", READ),
)


def design():
    return round36.design(STUDY)


if __name__ == "__main__":
    round36.main(STUDY, copy_sources=round38.copy_sources)
