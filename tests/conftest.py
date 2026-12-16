import pytest

from eubucco_explorer import synthetic
from eubucco_explorer.schema import normalize


@pytest.fixture(scope="session")
def raw():
    return synthetic.make_buildings(6000, seed=0)


@pytest.fixture(scope="session")
def canon(raw):
    return normalize(raw, source="eubucco-synthetic", country="XX")


@pytest.fixture(scope="session")
def variant(raw):
    return normalize(synthetic.make_variant(raw), source="variant-synthetic", country="XX")
