"""Command line interface: fetch, convert, profile, compare, exposure, sample."""

from __future__ import annotations

import json
from pathlib import Path

import typer

from . import __version__
from .io import zenodo
from .io.readers import read_any, write_geoparquet
from .metrics.compare import compare as compare_datasets
from .metrics.profile import profile as profile_dataset
from .report import write_report
from .schema import normalize

app = typer.Typer(
    help="Profile, benchmark and expose open European building datasets.",
    no_args_is_help=True,
    add_completion=False,
)


def _version(value: bool) -> None:
    if value:
        typer.echo(__version__)
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(False, "--version", callback=_version, is_eager=True),
) -> None:
    """EUBUCCO Explorer."""


@app.command()
def fetch(
    country: str = typer.Argument(None, help="ISO-2 country code, e.g. PT"),
    dest: Path = typer.Option(Path("data/raw"), help="download directory"),
    list_only: bool = typer.Option(False, "--list", help="only list the files of the record"),
) -> None:
    """Download the EUBUCCO file of a country from Zenodo (file names found at run time)."""
    files = zenodo.list_files()
    if list_only or country is None:
        for f in files:
            typer.echo(f"{f.size / 1e6:10.1f} MB  {f.name}")
        return
    for f in zenodo.select_files(files, country):
        typer.echo(f"downloading {f.name} ({f.size / 1e6:.1f} MB)")
        typer.echo(str(zenodo.download(f, dest)))


@app.command()
def convert(
    source_file: Path,
    output: Path,
    source: str = typer.Option("eubucco", help="dataset name stored in the output"),
    country: str = typer.Option("", help="ISO-2 country code stored in the output"),
    assume_crs: str = typer.Option(None, help="CRS to assume when the file has none"),
) -> None:
    """Normalise a raw layer to the canonical schema and write GeoParquet."""
    gdf = normalize(
        read_any(source_file), source=source, country=country or None, assume_crs=assume_crs
    )
    typer.echo(f"column mapping: {gdf.attrs['column_mapping']}")
    typer.echo(str(write_geoparquet(gdf, output)) + f"  ({len(gdf):,} buildings)")


@app.command()
def profile(
    dataset: Path,
    out: Path = typer.Option(None, help="directory for report.md and figures"),
    json_output: bool = typer.Option(False, "--json", help="print the profile as JSON"),
) -> None:
    """Profile a canonical GeoParquet dataset."""
    result = profile_dataset(read_any(dataset))
    if json_output:
        typer.echo(json.dumps(result.to_dict(), indent=2, default=str))
    else:
        typer.echo(result.to_markdown(dataset.name))
    if out:
        typer.echo(f"report written to {write_report(result, out, title=dataset.name)}")


@app.command()
def compare(
    dataset_a: Path, dataset_b: Path, match_threshold: float = typer.Option(0.5, min=0.0, max=1.0)
) -> None:
    """Compare two canonical datasets (counts, areas, geometric intersection)."""
    res = compare_datasets(
        read_any(dataset_a), read_any(dataset_b), match_threshold=match_threshold
    )
    typer.echo(json.dumps(res.to_dict(), indent=2, default=str))


@app.command()
def exposure(
    dataset: Path,
    raster: Path,
    hazard_bins: str = typer.Option("0,0.1,0.15,0.2,1", help="comma-separated class limits"),
    out: Path = typer.Option(None, help="CSV output path"),
) -> None:
    """Tabulate the building stock by hazard class, construction period and height band."""
    from .exposure.hazard import exposure_table, sample_raster

    gdf = read_any(dataset)
    table = exposure_table(
        gdf, sample_raster(gdf, raster), hazard_bins=[float(v) for v in hazard_bins.split(",")]
    )
    if out:
        table.to_csv(out, index=False)
    typer.echo(table.head(20).to_string(index=False))


@app.command()
def sample(
    out_dir: Path = typer.Option(Path("data/sample"), help="output directory"),
    n: int = typer.Option(8000, min=100, help="number of synthetic buildings"),
) -> None:
    """Write a synthetic dataset pair and a hazard raster, to try the pipeline offline."""
    from . import synthetic

    out_dir.mkdir(parents=True, exist_ok=True)
    base = synthetic.make_buildings(n)
    variant = synthetic.make_variant(base)
    paths = [
        write_geoparquet(
            normalize(base, source="eubucco-synthetic", country="XX"),
            out_dir / "eubucco_like.parquet",
        ),
        write_geoparquet(
            normalize(variant, source="variant-synthetic", country="XX"),
            out_dir / "variant_like.parquet",
        ),
        synthetic.make_hazard_raster(out_dir / "pga.tif"),
    ]
    for p in paths:
        typer.echo(str(p))


if __name__ == "__main__":  # pragma: no cover
    app()
