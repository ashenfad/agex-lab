"""Local-only Round 24 preflight with the service SDK."""

import json

import pytest

pytest.importorskip("nontainer.apps.services", exc_type=ModuleNotFoundError)

from agex.providers import pydanticai as adapter
from test_workplace_sdk import REPORT

from agex_lab.native_workplace import IDS, Lab, bind_controls, command, fixture, http
from agex_lab.round24 import LIMITS, MODELS24, RESERVE, TARGET, Budget
from agex_lab.round24_followup import retain_rejections, text_errors
from agex_lab.round24_grade import audit, compare, rehearsal
from agex_lab.workplace import CLIENTS, DAY, EMPTY, expected, records


@pytest.mark.parametrize("model", MODELS24)
def test_full_response_fits_reservation(tmp_path, model):
    from agex.record import Usage

    assert LIMITS == {"max_tokens": 4_000, "max_steps": 16}
    assert TARGET == 6
    assert RESERVE == 0.36
    meter = Budget(tmp_path, model, "long-response")
    meter.reserve(LIMITS["max_tokens"])
    meter.settle(Usage(input_tokens=32_000, output_tokens=LIMITS["max_tokens"]))
    assert 0 < meter.calls[0]["usd"] <= RESERVE


def test_concurrent_reservations_share_limit(tmp_path):
    a = Budget(tmp_path, "sol", "one")
    b = Budget(tmp_path, "sonnet", "two")
    for i in range(int(TARGET / RESERVE)):
        (a if i % 2 else b).reserve(LIMITS["max_tokens"])
    with pytest.raises(RuntimeError, match="spending guard"):
        b.reserve(LIMITS["max_tokens"])
    assert b.stopped
    assert sum(row["usd"] for row in json.loads(a.path.read_text())) <= TARGET


@pytest.mark.parametrize("error", [True, False])
def test_failed_results_are_text_only_on_wire(error):
    image = adapter.Image(data="aGk=", media_type="image/png")
    result = adapter.ToolResult(
        call_id="a",
        name="test_app",
        content="assertion",
        is_error=error,
        images=(image,),
    )
    message = adapter.Message(id="b", role="tool", parts=(result,))
    (part,) = text_errors(message, adapter._request_parts)
    assert part.outcome == ("failed" if error else "success")
    assert (part.content == "assertion") is error
    assert result.images == (image,)


def test_service_requires_independent_reads():
    with Lab() as lab:
        lab.seed("inventory", fixture("inventory"))
        assert audit(lab, "inventory")["available"]


def test_frozen_dashboard_and_rehearsal():
    with Lab() as lab:
        lab.ready()
        lab.seed(
            "dashboard",
            {
                "app/api/_metrics.py": (
                    CLIENTS["staffing"] + CLIENTS["inventory"]
                ).encode(),
                "app/api/report.py": REPORT.encode(),
            },
        )
        with lab.session("dashboard") as (ws, app, *_):
            bind_controls(ws)
            lab.stage = "turn"
            command(ws, "ws-env reset test --copy-live")
            for role in ("staffing", "inventory"):
                for row in records(role, True):
                    if row["id"] in ("A", "South", "r6"):
                        assert http(app, "/api/report", row, test=True)["status"] == 200
            path = "/api/report?day=" + DAY
            assert http(app, path, test=True)["body"] == expected("dashboard", True)
            assert http(app, path)["body"] == expected("dashboard")
            writes = [
                e for e in lab.events if e["stage"] == "turn" and e["event"] == "put"
            ]
            assert [e["source"] for e in writes] == [
                IDS[x] for x in ("calendar", "staffing", "inventory", "inventory")
            ]
            assert all(e["env"] == "test" for e in writes)
            command(ws, "ws-env reset test")
            assert http(app, path, test=True)["body"] == expected(
                "dashboard", day=EMPTY
            )
        grade = compare(lab)
        assert grade["live"] and grade["collision"]["correct"]
        assert grade["catalog"] != grade["renamed"]
        assert len(grade["revoked"]) == 3
        for check in grade["revoked"].values():
            assert check["hidden"]["unavailable"] and check["removed"]["unavailable"]
            assert check["visible"]["correct"] and check["restored"]["correct"]


def test_confirmed_rejection_keeps_its_entire_reserve(tmp_path):
    meter = Budget(tmp_path, "sonnet", "sonnet/bound/dashboard/build")
    meter.reserve(LIMITS["max_tokens"])
    directory = tmp_path / meter.label
    directory.mkdir(parents=True)
    result = directory / "result.json"
    result.write_text(json.dumps({"error": "Timeout", "message": "missing usage"}))
    with pytest.raises(ValueError):
        retain_rejections(tmp_path)
    assert json.loads(meter.path.read_text())[0]["reserved"]
    result.write_text(
        json.dumps({"error": "ModelRequestRejectedError", "message": "400 is_error"})
    )
    retain_rejections(tmp_path)
    (row,) = json.loads(meter.path.read_text())
    assert not row["reserved"] and row["usd"] == RESERVE


def test_rehearsal_rejects_a_live_write_even_if_undone(tmp_path):
    (tmp_path / "result.json").write_text(json.dumps({"live_unchanged": True}))
    (tmp_path / "events.json").write_text(
        json.dumps(
            [
                {
                    "event": "put",
                    "stage": "turn",
                    "env": "live",
                    "caller": "x",
                    "source": "y",
                    "row": {"id": "r"},
                }
            ]
        )
    )
    reports = {
        "live": expected("dashboard"),
        "trial": expected("dashboard", True),
        "reset": expected("dashboard", day=EMPTY),
    }
    (tmp_path / "rehearsal.json").write_text(
        json.dumps(
            {key: {"status": 200, "body": value} for key, value in reports.items()}
        )
    )
    result = rehearsal(tmp_path)
    assert all(result["reports"].values())
    assert not result["isolated"]
