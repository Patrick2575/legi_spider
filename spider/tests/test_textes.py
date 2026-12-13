from legi_spider.textes import alias_to_id, id_to_alias, ids


def test_alias_to_id_case_insensitive() -> None:
    assert alias_to_id("cgi") == "LEGITEXT000006069577"
    assert id_to_alias("LEGITEXT000006069583") == "LPF"
    assert ids(["CGI", "LPF"]) == {"LEGITEXT000006069577", "LEGITEXT000006069583"}
    assert len(ids()) == 6


def test_alias_inconnu() -> None:
    import pytest

    with pytest.raises(KeyError):
        alias_to_id("XYZ")
    assert id_to_alias("LEGITEXT000000000000") is None
