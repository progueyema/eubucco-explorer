import numpy as np

from eubucco_explorer import synthetic


def test_generation_is_deterministic():
    a, b = synthetic.make_buildings(300, seed=5), synthetic.make_buildings(300, seed=5)
    assert a.geometry.equals(b.geometry) and np.array_equal(
        a["height"].to_numpy(), b["height"].to_numpy(), equal_nan=True
    )


def test_variant_is_a_noisy_partial_copy(raw):
    v = synthetic.make_variant(raw)
    assert 0.5 * len(raw) < len(v) < 1.1 * len(raw)
    assert v["height"].isna().all() and v["age"].isna().all()
