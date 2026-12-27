import pytest

from bench.audit_replay import audit, load, unique


def test_published_replay():
    result = audit(*load())
    assert (result["verified"], result["total"], result["matched_ids"]) == (101, 105, 215)


def test_duplicate_json_key():
    with pytest.raises(ValueError):
        unique([("a", 1), ("a", 2)])


@pytest.mark.parametrize("change", [
    lambda d: d["cases"].pop("scrapy/1"),
    lambda d: d["counts"].update(verified=105),
    lambda d: d["cases"]["scrapy/1"].update(control="fail"),
    lambda d: d["cases"]["scrapy/1"].update(baseline_ids=[]),
    lambda d: d["cases"]["scrapy/1"]["attempts"][-1].update(ids=["other"]),
    lambda d: d["cases"]["scrapy/1"]["attempts"][-1].update(status="fail"),
    lambda d: d["cases"]["scrapy/7"].update(status="verified"),
    lambda d: d["cases"]["youtube-dl/42"].update(status="verified"),
])
def test_inconsistent_evidence(change):
    manifest, data = load()
    change(data)
    with pytest.raises(ValueError):
        audit(manifest, data)
