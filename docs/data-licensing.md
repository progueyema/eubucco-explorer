# Data and licensing

This is practical information, not legal advice.

## What the repository contains
- **Code**: MIT licence.
- **No third-party data**: `data/` is ignored by git (only `.gitkeep` files are tracked). Datasets are
  downloaded by the user and are never redistributed here.
- **Synthetic data**: generated on demand, free of any third-party rights.

## Datasets the project can read
| Dataset | Licence to check | Point of attention |
| --- | --- | --- |
| EUBUCCO | Mostly ODbL according to its publication; some national files may carry other licences | Check the licence of each country file you use |
| OpenStreetMap-derived data (including Overture buildings) | ODbL | Attribution; share-alike for derived databases |
| Microsoft Global ML Building Footprints | CDLA Permissive 2.0 | Read the current terms in the repository |

ODbL in short: reuse requires attribution, and a *derived database* that is publicly shared must be
offered under the same licence; a *produced work* (a map, a chart, a report) has lighter obligations.
Publishing aggregated statistics and figures is not the same as redistributing the data, but check the
terms before publishing derived datasets.

## Good practice for a public repository
- Credit the sources in the README and in published figures.
- Publish code, tests and synthetic data; publish derived data only after checking the licence.
- Keep any employer or client material out of the repository, and check your contract on intellectual
  property before publishing.
