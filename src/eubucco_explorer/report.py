"""Markdown report with two figures for a profiled dataset."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from .metrics.profile import ProfileResult  # noqa: E402


def write_report(
    result: ProfileResult, out_dir: str | Path, *, title: str = "Dataset profile"
) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    comp = result.completeness.drop(columns="n_buildings")
    ax = comp.plot.bar(figsize=(7, 4), rot=0, ylim=(0, 1))
    ax.set_ylabel("share of buildings with a known value")
    ax.set_xlabel("density class (proxy for urbanisation)")
    ax.set_title("Attribute completeness")
    ax.figure.tight_layout()
    ax.figure.savefig(out / "completeness.png", dpi=150)
    plt.close(ax.figure)

    fig, ax = plt.subplots(figsize=(7, 3.5))
    q = result.area_quantiles
    ax.bar([f"p{int(k * 100) if k * 100 == int(k * 100) else k * 100}" for k in q.index], q.values)
    ax.set_yscale("log")
    ax.set_ylabel("footprint area (m2, log scale)")
    ax.set_title("Footprint area quantiles")
    fig.tight_layout()
    fig.savefig(out / "area_quantiles.png", dpi=150)
    plt.close(fig)

    md = result.to_markdown(title)
    md += "\n![completeness](completeness.png)\n\n![area quantiles](area_quantiles.png)\n"
    path = out / "report.md"
    path.write_text(md, encoding="utf-8")
    return path
