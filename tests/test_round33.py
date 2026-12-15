"""Rehearse the matched watch comparison and tool-free debrief offline."""

import pytest

wswatch = pytest.importorskip("nontainer.wswatch")
if not hasattr(wswatch, "_MODES"):
    pytest.skip("Needs editable watch modes", allow_module_level=True)

from agex_lab import round31, round32, round33, round33_audit
from agex_lab.round32_audit import anonymous, compare


def test_paired_delivery(tmp_path, monkeypatch):
    for key in ("NONTAINER_KV", "OPENAI_API_KEY", "OPENROUTER_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    source, base = tmp_path / "source", tmp_path / "trial"
    round31.run(source, stage="curate", workers=2, blocks=1)
    round33.run(base, source, blocks=1, workers=2)
    rows = round33_audit.report(base)
    assert len(rows) == 20
    for mode in ("initial", "fresh", *round33.MODES):
        assert sum(r["kind"] == mode for r in rows) == 4
    plans = list(round32.histories(base))
    assert len(plans) == 16
    assert sum(waves == [1, 2] for _, _, waves in plans) == 12
    assert all("initial" not in name for name, _, _ in plans)
    assert len(round32.run(base, workers=2)) == 16
    compared = compare(base, {key: "000" for key in anonymous(base)})
    assert len(compared) == 16
    assert sum(row["waves"] == 2 for row in compared) == 12
    calls = {row["label"]: row["calls"] for row in rows}
    for row in compared:
        name = row["name"]
        expected = calls[name + "/2"]
        if name.endswith("/returning"):
            expected += calls[name.rsplit("-", 1)[0] + "-initial/returning/1"]
        assert row["calls"] == expected
    with pytest.raises(ValueError, match="fresh trial"):
        round33.run(base, source, blocks=1, workers=2)
