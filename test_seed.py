import pytest

from experiment.seed import germination, hundred_seed_g, moisture_wet_percent


def test_seed():
    assert hundred_seed_g(4, 20) == 20
    assert moisture_wet_percent(5, 4) == 20
    g = germination(20, [1, 2, 4], [2, 3, 7], cumulative=True)
    assert g["percent"] == 35 and g["mean_days_among_germinants"] == pytest.approx(
        20 / 7
    )
    assert g == germination(20, [1, 2, 4], [2, 1, 4], cumulative=False)
    assert (
        germination(20, [1], [0], cumulative=False)["mean_days_among_germinants"]
        is None
    )
    with pytest.raises(ValueError):
        germination(20, [1, 2], [2, 1], cumulative=True)
    with pytest.raises(ValueError):
        germination(20, [1], [21], cumulative=False)
