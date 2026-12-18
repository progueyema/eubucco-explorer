# Getting EUBUCCO data

## What the Zenodo record contains (observed)
The record `10.5281/zenodo.7225259` (EUBUCCO v0.1) holds **two files**:

| File | Size | Content |
| --- | ---: | --- |
| `eubucco-v0_1.zip` | 103.3 GB | the whole database, all countries |
| `link_to_data.txt` | 24 bytes | a pointer to where the data can be downloaded |

There is **no per-country file on Zenodo**. Do not download the 103 GB archive: `eubucco-explorer fetch`
refuses files above 5 GB unless `--max-gb` is raised.

## Per-country files
According to the publication and the Zenodo record, the data is published per country, with or without
footprints, on <https://eubucco.com/data>. The format announced in the changelog is GeoPackage (`.gpkg`), plus
a `.csv` without geometries. Download one country from the website, into `data/raw/`.

```bash
eubucco-explorer fetch --list                      # what the Zenodo record holds
eubucco-explorer fetch --file link_to_data.txt     # 24 bytes, read it
# download a small country from eubucco.com/data in a browser, into data/raw/
eubucco-explorer convert data/raw/<file>.gpkg data/processed/xx.parquet --source eubucco --country XX
eubucco-explorer profile data/processed/xx.parquet --out reports/xx
```

If a GeoPackage has several layers, list them first:

```bash
python -c "import pyogrio; print(pyogrio.list_layers('data/raw/<file>.gpkg'))"
```

## Points to know
- Use v0.1 of October 2022: the first alpha version had an error in the assignment of building identifiers per
  city, repaired in v0.1 (aggregate statistics were valid, individual attributes could be misaligned).
- The database mixes licences: the majority of the data (95+ %) is ODbL, the rest is not. See `data-licensing.md`.
- Source Cooperative lists a mirror under `abry-tudelft`; its format and layout have not been checked.
