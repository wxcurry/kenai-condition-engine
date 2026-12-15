from datetime import UTC, date, datetime

import httpx
import pytest

from kenai_engine.config import Settings
from kenai_engine.peninsula.__main__ import fixture
from kenai_engine.peninsula.archive import FrozenInput, verify
from kenai_engine.peninsula.history import collect_history, station_series


def captures(monkeypatch, rows):
    def response(request):
        assert request.url.params["year"] == "2022,2023,2024,2025"
        assert request.url.params["speciesID"] == "420"
        if request.url.params["countLocationID"] == "41":
            return httpx.Response(503)
        return httpx.Response(
            200,
            json={
                "COLUMNS": ["YEAR", "COUNTDATE", "FISHCOUNT", "SPECIESID", "COUNTLOCATIONID"],
                "DATA": rows,
            },
        )

    def issue():
        return datetime(2026, 1, 2, 2, tzinfo=UTC)

    monkeypatch.setattr("kenai_engine.peninsula.history.utc_now", issue)
    monkeypatch.setattr("kenai_engine.sources.adfg_fish_counts.utc_now", issue)
    with httpx.Client(transport=httpx.MockTransport(response)) as client:
        return collect_history(Settings.from_env(), client=client)


def test_prior_years_do_not_fill_current_outage(monkeypatch, tmp_path):
    a, b = captures(
        monkeypatch,
        [
            [2023, "07/17/2023", 0, 420, 40],
            [2024, "07/17/2024", "-", 420, 40],
        ],
    )
    assert a.sha256 and a.audit.rows == 2
    assert b.sha256 is b.audit is None
    release = fixture(tmp_path, "outage")
    data = verify(release)
    frozen = FrozenInput.model_validate_json((release / "input.json").read_bytes())
    with pytest.raises(ValueError, match="Mismatched"):
        station_series(data, frozen.receipts, [a, b])
    data = data.model_copy(update={"mode": "local_research"})
    series = station_series(data, frozen.receipts, [a, b])
    assert series["41"] == {}
    assert series["40"][date(2023, 7, 17)] == 0
    assert series["40"][date(2024, 7, 17)] is None
    assert series["40"][date(2026, 7, 17)] == 150
    with pytest.raises(ValueError, match="Duplicate"):
        station_series(data, frozen.receipts, [a, a])
    with pytest.raises(ValueError, match="station or year"):
        station_series(data, frozen.receipts, [a.model_copy(update={"station": "41"})])


@pytest.mark.parametrize(
    "row",
    [
        [2026, "01/01/2026", 1, 420, 40],
        [2023, "07/17/2023", -1, 420, 40],
        [2024, "07/17/2024", 45, 420, 41],
        [2024, "07/17/2024", 10, 421, 40],
    ],
)
def test_history_fails_closed_on_damaged_export(monkeypatch, row):
    a, _ = captures(monkeypatch, [[2023, "07/17/2023", 0, 420, 40], row])
    assert a.audit.state == "malformed" and not a.audit.days
