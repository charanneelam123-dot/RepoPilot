from pilot.search import variants


def test_regex_token_boundary():
    code = "[a-zA-Z_]+|"
    assert r"\b[a-zA-Z_]+|" in list(variants(code, code, 0, "1e-12", ""))


def test_changed_callback_signature():
    code = "value = call.run(loss, params)"
    assert "value = call.run(loss, var_list=params)" in list(
        variants(code, code, 0, "def run(self, loss, **kwargs):", "")
    )


def test_unrelated_source_has_no_search_edits():
    assert not list(variants("return x", "return x", 0, "", ""))


def test_preserve_mapping_order():
    src = "try:\n    i = data.get_loc(k)\nexcept KeyError:\n    raise"
    proposals = list(variants(src, src, 0, "", "unexpected slice"))
    assert any("isinstance(i, slice)" in p for p in proposals)


def test_guard_transfer():
    old = "width = self.width(data)"
    src = "if self.fixed:\n    width = self.size\nelse:\n    " + old + "\n" + old
    assert list(variants(old, src, src.rindex(old), "", "")) == [
        src[: src.rindex(old) - 1]
    ]
