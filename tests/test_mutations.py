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
