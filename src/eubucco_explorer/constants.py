"""Project-wide constants."""

ZENODO_RECORD_ID = "7225259"  # EUBUCCO v0.1 (Zenodo)
ZENODO_API = "https://zenodo.org/api/records/{record_id}"
# The Zenodo record holds one all-countries archive; per-country files are published on this page.
EUBUCCO_DATA_PAGE = "https://eubucco.com/data"
DEFAULT_MAX_DOWNLOAD_GB = 5.0

CRS_STORAGE = "EPSG:4326"  # portable storage CRS for GeoParquet outputs
CRS_AREA = (
    "EPSG:3035"  # ETRS89-extended / LAEA Europe: equal-area, used for every area and distance
)

# EU-27 + Switzerland, the coverage announced for EUBUCCO v0.1.
COUNTRIES: dict[str, str] = {
    "AT": "austria",
    "BE": "belgium",
    "BG": "bulgaria",
    "HR": "croatia",
    "CY": "cyprus",
    "CZ": "czechia",
    "DK": "denmark",
    "EE": "estonia",
    "FI": "finland",
    "FR": "france",
    "DE": "germany",
    "GR": "greece",
    "HU": "hungary",
    "IE": "ireland",
    "IT": "italy",
    "LV": "latvia",
    "LT": "lithuania",
    "LU": "luxembourg",
    "MT": "malta",
    "NL": "netherlands",
    "PL": "poland",
    "PT": "portugal",
    "RO": "romania",
    "SK": "slovakia",
    "SI": "slovenia",
    "ES": "spain",
    "SE": "sweden",
    "CH": "switzerland",
}

# Density classes, in buildings per km2 on 1 km cells (illustrative proxy, see docs/methodology.md).
DENSITY_LABELS = ("rural", "suburban", "urban")
DENSITY_THRESHOLDS = (100.0, 1000.0)

# ISO 3166-1 alpha-3 codes: file names of open datasets often use them instead of alpha-2.
ISO3: dict[str, str] = {
    "AT": "AUT",
    "BE": "BEL",
    "BG": "BGR",
    "HR": "HRV",
    "CY": "CYP",
    "CZ": "CZE",
    "DK": "DNK",
    "EE": "EST",
    "FI": "FIN",
    "FR": "FRA",
    "DE": "DEU",
    "GR": "GRC",
    "HU": "HUN",
    "IE": "IRL",
    "IT": "ITA",
    "LV": "LVA",
    "LT": "LTU",
    "LU": "LUX",
    "MT": "MLT",
    "NL": "NLD",
    "PL": "POL",
    "PT": "PRT",
    "RO": "ROU",
    "SK": "SVK",
    "SI": "SVN",
    "ES": "ESP",
    "SE": "SWE",
    "CH": "CHE",
}
