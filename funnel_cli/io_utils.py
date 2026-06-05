"""
io_utils.py
Read meta-analysis data from CSV.

Expected columns: effect, se  (+ optional: study, n, lower, upper)

If lower/upper CI bounds are provided instead of SE, SE is derived:
    se = (upper - lower) / (2 * 1.96)
"""

from __future__ import annotations
import csv
from pathlib import Path
import numpy as np
from typing import Optional


def read_meta_csv(
    path: str | Path,
    effect_col: str = "effect",
    se_col: Optional[str] = "se",
    lower_col: Optional[str] = None,
    upper_col: Optional[str] = None,
    study_col: Optional[str] = "study",
) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """
    Read effect sizes and standard errors from a CSV.

    Returns:
        (effects, ses, study_labels)
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    rows = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        for i, row in enumerate(reader, start=2):
            if not any(v.strip() for v in row.values()):
                continue
            rows.append(row)

    if not rows:
        raise ValueError("No data rows found.")

    effects, ses, labels = [], [], []

    for i, row in enumerate(rows):
        # Effect size
        if effect_col not in row:
            raise ValueError(f"Column '{effect_col}' not found. Available: {fieldnames}")
        eff = float(row[effect_col])

        # Standard error — from se_col or derived from CI
        if se_col and se_col in row and row[se_col].strip():
            se = float(row[se_col])
        elif lower_col and upper_col and lower_col in row and upper_col in row:
            lo = float(row[lower_col])
            hi = float(row[upper_col])
            se = (hi - lo) / (2 * 1.96)
        else:
            raise ValueError(
                f"Row {i+1}: cannot determine SE. "
                f"Provide a '{se_col}' column or both '{lower_col}' and '{upper_col}'."
            )

        # Study label
        lbl = row.get(study_col or "", "").strip() or f"Study {i+1}"

        effects.append(eff)
        ses.append(se)
        labels.append(lbl)

    return np.array(effects), np.array(ses), labels
