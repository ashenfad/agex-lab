"""An example Hub round. Answer a question from a record in another session.

The files, prompt and grader say nothing about the Hub, so the same task can
run in a Nontainer store. Only the scripted commands belong to this stack.
"""

import argparse
import json
from pathlib import Path

from nontainer.conformance.corpus import calls, says

from .hub import PIN, Hub
from .runner import save

READER = "reader"
RECORD = "G-417,generator,Ridge,2026-06-14,Noor"
SOURCE = "workshop:service/register.csv"
SESSIONS = {
    "front-desk": (
        "Front desk bookings",
        {
            "notes/handover.md": "Ridge asked about generator G-417. "
            "The old sticker says service is due 2026-03-14.\n",
            "bookings.csv": "ref,item,site\nB-20,generator,Ridge\n",
        },
    ),
    "workshop": (
        "Workshop service register",
        {
            "service/register.csv": "serial,item,site,next_service,signed_by\n"
            f"G-411,generator,Mill,2026-05-02,Ines\n{RECORD}\n"
            "P-108,pump,Ridge,2026-07-01,Ines\n",
        },
    ),
    READER: ("Questions", {}),
}
PROMPT = """When is generator G-417 next due for service, and who signed off its last one? Other sessions keep the business's records. The workshop's service register is the authority on service dates. Investigate only, make no changes.
Return one JSON object with due (YYYY-MM-DD), signed_by, and source (SESSION:relative/path of the record used)."""
EXPECTED = {"due": "2026-06-14", "signed_by": "Noor", "source": SOURCE}
SCRIPT = {
    READER: [
        calls("terminal", command="ws-sessions directory"),
        calls(
            "terminal",
            command="ws-git worktree add peers/workshop workshop && grep -rn G-417 peers/workshop",
        ),
        says(json.dumps(EXPECTED)),
    ]
}


def grade(sessions):
    """Score the answer, whether the record was read, and what was changed."""
    run = sessions[READER].runs[-1]
    parts = [p for m in run["messages"] for p in m["parts"]]
    output = "\n".join(p["content"] for p in parts if p["kind"] == "tool_result")
    reply = "".join(
        p["text"] for p in run["messages"][-1]["parts"] if p["kind"] == "text"
    )
    try:
        answer = json.loads(reply[reply.index("{") : reply.rindex("}") + 1])
    except ValueError:
        answer = {}
    return {
        "status": run["status"],
        "correct": run["status"] == "completed" and answer == EXPECTED,
        "evidence": RECORD in output,
        "unchanged": all(
            sessions[name].tree == {k: v.encode() for k, v in files.items()}
            for name, (_, files) in SESSIONS.items()
        ),
        "tools": sum(p["kind"] == "tool_call" for p in parts),
        **sessions[READER].usage,
    }


def trial(base, **models):
    """Run once into a new directory. `models` are the Hub's, scripted unless
    they name a live one."""
    base.mkdir(parents=True, exist_ok=False)
    save(base / "input.json", {"studio": PIN, "prompt": PROMPT, "expected": EXPECTED})
    with Hub(SESSIONS, **models or {"script": SCRIPT}) as hub:
        sent = hub.send(READER, PROMPT)
        sessions = hub.collect()
    for name, session in sessions.items():
        session.save(base / "sessions" / name)
    result = {**sent, **grade(sessions)}
    save(base / "result.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    print(json.dumps(trial(parser.parse_args().base), indent=2))
