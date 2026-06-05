# 🔺 funnel-cli

**Funnel Plot & Publication Bias CLI** — generate a publication-ready funnel plot and run Egger's test, Begg's test, and Duval-Tweedie trim-and-fill from a CSV in one command. No R. No RevMan. No API key.

---

## What it produces

- **Funnel plot** — effect size vs SE (y-axis inverted), with:
  - Pseudo-confidence interval shading (90%, 95%, 99%)
  - Pooled effect line
  - Egger's regression line overlay
  - Trim-and-fill imputed studies (hollow diamond markers)
  - Optional contour-enhanced mode (significance regions)
- **Egger's test** — weighted linear regression, detects funnel asymmetry
- **Begg's test** — Kendall rank correlation
- **Trim-and-fill** — estimates and imputes missing studies, reports adjusted pooled effect
- **DerSimonian-Laird pooled effect** with I² and τ²
- Terminal, markdown, or JSON output

---

## Installation

```bash
pip install funnel-cli
```

Or from source:

```bash
git clone https://github.com/abusuraih/funnel-cli
cd funnel-cli
pip install -e .
```

**Requires Python 3.10+**

---

## CSV format

Minimum required columns: `effect` and `se`.

```csv
study,effect,se
"Smith 2018",0.45,0.12
"Jones 2019",0.38,0.18
...
```

**Have CI bounds instead of SE?** Use `--lower` and `--upper`:

```csv
study,log_or,ci_lower,ci_upper
"Trial A",0.52,0.28,0.76
...
```

SE will be derived as `(upper − lower) / (2 × 1.96)`.

---

## Usage

### Basic

```bash
funnel examples/meta_analysis.csv
```

### Named columns

```bash
funnel data.csv --effect "log_or" --se "se" --study "author_year"
```

### From CI bounds

```bash
funnel examples/meta_with_ci.csv \
  --effect "log_or" --lower "ci_lower" --upper "ci_upper"
```

### Custom output and label

```bash
funnel data.csv --output figures/funnel.svg --effect-label "log OR"
```

### Contour-enhanced plot

```bash
funnel data.csv --contour --output contour_funnel.png
```

### Stats only (no plot)

```bash
funnel data.csv --stats-only
```

### Markdown output

```bash
funnel data.csv --stats-only --format markdown
```

### JSON output (for pipelines)

```bash
funnel data.csv --format json > results.json
```

---

## Terminal output example

```
══════════════════════════════════════════════════════════════
  Funnel Plot — Publication Bias Analysis
══════════════════════════════════════════════════════════════
  Studies analysed : 15
  Pooled effect    : +0.4612  (RE, DerSimonian-Laird)
  95% CI           : [+0.4075, +0.5149]
  I²               : 0.0%
  τ²               : 0.0000
──────────────────────────────────────────────────────────────
  Egger's Test
  Intercept (bias) : +0.3214  (SE 0.6821)
  t-statistic      : 0.471
  p-value          : 0.645178
  Conclusion       : No significant bias detected
──────────────────────────────────────────────────────────────
  Begg's Test
  Kendall's τ      : +0.0571
  z                : 0.226
  p-value          : 0.821000
  Conclusion       : No significant bias detected
──────────────────────────────────────────────────────────────
  Trim-and-Fill
  Imputed studies  : 0  (on right side)
  Original pooled  : +0.4612  [+0.4075, +0.5149]
  Adjusted pooled  : +0.4612  [+0.4075, +0.5149]
══════════════════════════════════════════════════════════════
```

---

## All options

```
Arguments:
  CSV_FILE              CSV with effect sizes and SEs

Options:
  --effect TEXT         Effect size column     [default: effect]
  --se TEXT             Standard error column  [default: se]
  --lower TEXT          95% CI lower bound column (alternative to SE)
  --upper TEXT          95% CI upper bound column (alternative to SE)
  --study TEXT          Study label column     [default: study]
  -o, --output PATH     Plot output file       [default: funnel_plot.png]
  --effect-label TEXT   X-axis label           [default: Effect size]
  --title TEXT          Custom plot title
  -f, --format TEXT     Stats format: terminal|markdown|json  [default: terminal]
  --contour             Contour-enhanced funnel plot
  --no-fill             Hide trim-and-fill imputed studies
  --no-egger-line       Hide Egger's regression line
  --dpi INT             PNG resolution         [default: 150]
  --stats-only          Print stats only, no plot
  --help                Show this message and exit
```

---

## Running tests

```bash
pip install pytest
pytest
```

All 23 tests run without internet or an API key.

---

## References

Egger M et al. *Bias in meta-analysis detected by a simple, graphical test.* BMJ. 1997;315(7109):629–634.

Begg CB, Mazumdar M. *Operating characteristics of a rank correlation test for publication bias.* Biometrics. 1994;50(4):1088–1101.

Duval S, Tweedie R. *Trim and fill.* Biometrics. 2000;56(2):455–463.

---

## Companion tools

- **forest-plot-cli** — forest plots from the same meta-analysis CSV
- **heterogeneity-cli** — I², τ², Q-statistic
- **meta-reg** — meta-regression with moderators

---

## License

MIT © Abu Suraih


Developed by Dr. Abu Suraih Sakhri
