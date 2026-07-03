from dashboard.charts import _phase, census_chart, expected_esi


def test_expected_esi_covers_full_severity_range():
    assert expected_esi(10) == 1
    assert expected_esi(9) == 1
    assert expected_esi(7) == 2
    assert expected_esi(5) == 3
    assert expected_esi(3) == 4
    assert expected_esi(1) == 5


def test_phase_mapping():
    assert _phase("waiting_room") == "waiting"
    assert _phase("bed B3") == "bed"
    assert _phase("discharged") == "done"
    assert _phase("admitted (boarding in ER)") == "done"
    assert _phase("left without being seen") == "left"


def test_census_chart_renders_two_series():
    history = [
        {"t": 5, "waiting": 1, "occupied": 0, "fatigue": {}, "locations": {}},
        {"t": 10, "waiting": 2, "occupied": 1, "fatigue": {}, "locations": {}},
    ]
    svg = census_chart(history)
    assert "<svg" in svg and svg.count("<polyline") == 2
    assert "Waiting" in svg and "In beds" in svg
