import pytest

from legi_spider.numeros import jetons, num_key


@pytest.mark.parametrize(
    ("brut", "cle"),
    [
        ("39", "39"),
        ("1 A", "1a"),
        ("L64 A", "l64a"),
        ("L. 64 A", "l64a"),
        ("l64a", "l64a"),
        ("150-0 B ter", "150-0bter"),
        ("150-0-B ter", "150-0bter"),
        ("38 bis-0 A bis", "38bis-0abis"),
        ("art. 219", "219"),
        ("Article 219", "219"),
    ],
)
def test_num_key(brut: str, cle: str) -> None:
    assert num_key(brut) == cle


@pytest.mark.parametrize(
    ("num", "attendu"),
    [
        ("39 terdecies 2", ("39", "terdecies", "2")),
        ("150-0-B ter", ("150-0", "b", "ter")),
        ("150-0 B ter", ("150-0", "b", "ter")),
        ("L. 64 A", ("l", "64", "a")),
        ("art. 102 I", ("102", "i")),
        ("1701", ("1701",)),
    ],
)
def test_jetons_gardent_les_frontieres(num: str, attendu: tuple[str, ...]) -> None:
    assert jetons(num) == attendu
    assert "".join(jetons(num)) == num_key(num)
