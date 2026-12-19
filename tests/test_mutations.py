from pilot.mutations import propose


def test_argument_forwarding():
    old = "predicate = lambda x, y: not op"
    assert list(propose(old, 0, old, "", "")) == [old + "(x, y)"]


def test_precedence():
    old = 'setting = cfg.get("normal", cfg.get("legacy"))'
    assert list(propose(old, 0, old, "", "AssertionError")) == [
        'setting = cfg.get("legacy", cfg.get("normal"))'
    ]


def test_none_guard():
    old = "if i < limit:"
    result = list(propose(old + "\n    pass", 0, old, "", "NoneType", limit=1))
    assert result == ["if limit is None or i < limit:"]


def test_no_invalid_mutation():
    assert list(propose("a=1", 0, "a=1", "", "IndexError")) == []


def test_cache_reentry():
    line = "cache.pop(k).callback(None)"
    edit = next(propose(line, 0, line, "", "KeyError"))
    assert edit.index("cache[k] = None") < edit.index("pending.callback")


def test_sort_preserves_pairs():
    line = "out = np.interp(a, x[valid], y[valid])"
    edit = next(propose(line, 0, line, "unsorted", "AssertionError"))
    assert edit.count("[order]") == 2
    assert "np.argsort(x[valid])" in edit
