"""Round 25 checks run offline, including the alternate producer contracts."""

import pytest

from agex_lab.native_workplace import IDS, Lab, command
from agex_lab.round25 import OFFER, REQUEST, configure
from agex_lab.round25_grade import check_rows
from agex_lab.runner import save
from agex_lab.workplace import DAY, EMPTY, records


def test_guidance_and_verbatim_request(tmp_path):
    assert configure(tmp_path, "manual", "dashboard", "build") == ("", None)
    assert configure(tmp_path, "request", "dashboard", "build") == (REQUEST, None)
    assert configure(tmp_path, "offer", "journal", "build") == (OFFER, None)
    assert configure(tmp_path, "offer", "dashboard", "build") == ("", None)
    folder = tmp_path / "dashboard/build"
    folder.mkdir(parents=True)
    save(
        folder / "trace.json",
        {
            "messages": [
                {
                    "role": "assistant",
                    "parts": [{"kind": "text", "text": "Ask: share shifts"}],
                }
            ]
        },
    )
    note = folder / "staffing.txt"
    note.write_text("share shifts\n")
    assert configure(tmp_path, "request", "staffing", "natural") == ("", "share shifts")
    for invalid in ("", "share shifts and inventory"):
        note.write_text(invalid)
        with pytest.raises(ValueError, match="verbatim"):
            configure(tmp_path, "request", "staffing", "natural")


def test_split_inventory_compares_values_and_empty_days():
    paths = ["/api/stock", "/api/pickups"]
    tree = {
        "shared/stock/ABOUT.md": b"Read daily stock and pickups.",
        "shared/stock/service.toml": b'[service]\nroutes=["GET /api/stock","GET /api/pickups"]',
    }
    for endpoint, kind in zip(paths, ["stock", "pickup"], strict=True):
        tree["app" + endpoint + ".py"] = f"""from host import db
def get(req):
    return [dict(id=r['id'], site=r['site'], date=r['day'], quantity=r['units'], minute=r.get('minute'))
            for r in db.rows() if r['day']==req.params['date'] and r['kind']=={kind!r}]
""".encode()
    with Lab() as lab:
        lab.seed("inventory", tree)
        with lab.session("audit") as (ws, *_):
            command(ws, "ws-service use stock --as check")
            for changed in (False, True):
                lab.live[IDS["inventory"]] = {
                    r["id"]: r for r in records("inventory", changed)
                }
                assert check_rows(ws, paths, "inventory", DAY, changed)
                assert not check_rows(ws, paths, "inventory", DAY, not changed)
                assert check_rows(ws, paths, "inventory", EMPTY, changed)
