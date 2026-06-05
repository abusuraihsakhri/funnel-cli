"""
cli.py
Typer CLI for funnel-cli.

Usage examples:
  funnel data.csv
  funnel data.csv --effect "log_or" --se "se" --study "author"
  funnel data.csv --output forest.svg --effect-label "log OR"
  funnel data.csv --contour --output contour_funnel.png
  funnel data.csv --no-fill --no-egger-line
  funnel data.csv --stats-only
  funnel data.csv --json
"""

from __future__ import annotations
from pathlib import Path
from typing import Optional
import json

import typer
from typing_extensions import Annotated

from funnel_cli.stats import analyse_funnel
from funnel_cli.io_utils import read_meta_csv
from funnel_cli.formatter import format_terminal, format_markdown

app = typer.Typer(
    name="funnel",
    help="Funnel plot and publication bias tests: Egger's, Begg's, trim-and-fill.",
    add_completion=False,
)


@app.command()
def run(
    csv_file: Annotated[Path, typer.Argument(help="CSV with effect sizes and SEs.")],

    # Column names
    effect_col:  Annotated[str, typer.Option("--effect",  "-e", help="Effect size column.")] = "effect",
    se_col:      Annotated[Optional[str], typer.Option("--se",     help="Standard error column.")] = "se",
    lower_col:   Annotated[Optional[str], typer.Option("--lower",  help="95% CI lower bound column (alternative to SE).")] = None,
    upper_col:   Annotated[Optional[str], typer.Option("--upper",  help="95% CI upper bound column (alternative to SE).")] = None,
    study_col:   Annotated[Optional[str], typer.Option("--study",  help="Study label column.")] = "study",

    # Output
    output:       Annotated[Path,         typer.Option("--output", "-o", help="Plot output file (.png/.svg/.pdf).")] = Path("funnel_plot.png"),
    effect_label: Annotated[str,          typer.Option("--effect-label", help="X-axis label.")] = "Effect size",
    title:        Annotated[Optional[str],typer.Option("--title",        help="Custom plot title.")] = None,
    fmt:          Annotated[str,          typer.Option("--format", "-f", help="Stats output format: terminal | markdown | json.")] = "terminal",

    # Plot options
    contour:        Annotated[bool, typer.Option("--contour",        help="Contour-enhanced funnel plot.")] = False,
    no_fill:        Annotated[bool, typer.Option("--no-fill",        help="Hide trim-and-fill imputed studies.")] = False,
    no_egger_line:  Annotated[bool, typer.Option("--no-egger-line",  help="Hide Egger's regression line.")] = False,
    dpi:            Annotated[int,  typer.Option("--dpi",            help="PNG resolution.")] = 150,

    # Modes
    stats_only: Annotated[bool, typer.Option("--stats-only", help="Print stats only, no plot.")] = False,
) -> None:
    """
    Generate a funnel plot and run publication bias tests (Egger's, Begg's, trim-and-fill).
    """

    # ── Load data ──────────────────────────────────────────────────────────────
    try:
        effects, ses, labels = read_meta_csv(
            csv_file,
            effect_col=effect_col,
            se_col=se_col,
            lower_col=lower_col,
            upper_col=upper_col,
            study_col=study_col,
        )
    except (FileNotFoundError, ValueError) as err:
        typer.echo(f"Error reading CSV: {err}", err=True)
        raise typer.Exit(code=1)

    # ── Analyse ────────────────────────────────────────────────────────────────
    try:
        result = analyse_funnel(effects, ses, study_labels=labels)
    except ValueError as err:
        typer.echo(f"Analysis error: {err}", err=True)
        raise typer.Exit(code=1)

    # ── Print stats ────────────────────────────────────────────────────────────
    output_fmt = fmt.lower()
    if output_fmt == "json":
        typer.echo(_to_json(result))
        return
    elif output_fmt == "markdown":
        typer.echo(format_markdown(result))
    else:
        typer.echo(format_terminal(result))

    if stats_only:
        return

    # ── Generate plot ──────────────────────────────────────────────────────────
    try:
        from funnel_cli.plotter import plot_funnel
        saved = plot_funnel(
            result,
            output=output,
            title=title,
            effect_label=effect_label,
            show_egger_line=not no_egger_line,
            show_fill=not no_fill,
            contour_enhanced=contour,
            dpi=dpi,
        )
        typer.echo(f"✓ Plot saved → {saved}")
    except ImportError:
        typer.echo("matplotlib not installed. Run: pip install matplotlib", err=True)
        raise typer.Exit(code=1)
    except Exception as err:
        typer.echo(f"Plot error: {err}", err=True)
        raise typer.Exit(code=1)


def _to_json(result) -> str:
    out = {
        "n_studies": len(result.effects),
        "pooled_effect": result.pooled_effect,
        "pooled_ci": list(result.pooled_ci),
        "i_squared": result.i_squared,
        "tau_squared": result.tau_squared,
        "egger": {
            "intercept": result.egger.intercept,
            "intercept_se": result.egger.intercept_se,
            "t_statistic": result.egger.t_statistic,
            "p_value": result.egger.p_value,
            "significant": result.egger.significant,
        },
        "begg": {
            "tau": result.begg.tau,
            "z": result.begg.z,
            "p_value": result.begg.p_value,
            "significant": result.begg.significant,
        },
        "trim_fill": {
            "n_imputed": result.trim_fill.n_trimmed,
            "side": result.trim_fill.side,
            "original_pooled": result.trim_fill.original_pooled,
            "original_ci": list(result.trim_fill.original_pooled_ci),
            "adjusted_pooled": result.trim_fill.adjusted_pooled,
            "adjusted_ci": list(result.trim_fill.adjusted_pooled_ci),
        },
    }
    return json.dumps(out, indent=2)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
