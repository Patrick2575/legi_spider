import pytest

from legi_spider.numeros import num_key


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
