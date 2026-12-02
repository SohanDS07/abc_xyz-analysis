"""Core retail ABC-XYZ analysis engine.

ABC classifies SKUs by financial value (Pareto cumulative share):
    - A: Top value contributors (default < 80% prior cumulative share)
    - B: Moderate value contributors (default < 95% prior cumulative share)
    - C: Remaining tail items and zero-value items

XYZ classifies SKUs by demand variability (Coefficient of Variation = std / mean):
    - X: Stable, predictable demand (default CV <= 0.5)
    - Y: Moderate/seasonal fluctuations (default CV <= 1.0)
    - Z: Erratic/sporadic demand (default CV > 1.0, or zero mean demand)
"""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence


def _validate_finite_non_negative(value: float, name: str) -> float:
    num = float(value)
    if not math.isfinite(num) or num < 0.0:
        raise ValueError(f"{name} must be a finite non-negative number, got {value!r}")
    return num


@dataclass(frozen=True)
class AbcXyzConfig:
    """Thresholds for ABC and XYZ classification."""

    abc_a_limit: float = 0.80
    abc_b_limit: float = 0.95
    xyz_x_limit: float = 0.50
    xyz_y_limit: float = 1.00
    use_sample_std: bool = True

    def __post_init__(self) -> None:
        if not (
            math.isfinite(self.abc_a_limit)
            and math.isfinite(self.abc_b_limit)
            and 0.0 < self.abc_a_limit < self.abc_b_limit <= 1.0
        ):
            raise ValueError("Require 0 < abc_a_limit < abc_b_limit <= 1.0")
        if not (
            math.isfinite(self.xyz_x_limit)
            and math.isfinite(self.xyz_y_limit)
            and 0.0 <= self.xyz_x_limit < self.xyz_y_limit
        ):
            raise ValueError("Require finite 0 <= xyz_x_limit < xyz_y_limit")


@dataclass(frozen=True)
class SkuInput:
    """Input record for a single retail SKU."""

    sku: str
    unit_cost: float
    demand_history: Sequence[float]
    annual_qty: float | None = None

    def __post_init__(self) -> None:
        cleaned_sku = self.sku.strip()
        if not cleaned_sku:
            raise ValueError("sku must be a non-empty string")
        object.__setattr__(self, "sku", cleaned_sku)

        cost = _validate_finite_non_negative(self.unit_cost, "unit_cost")
        object.__setattr__(self, "unit_cost", cost)

        cleaned_history = tuple(
            _validate_finite_non_negative(v, "demand_history entry")
            for v in self.demand_history
        )
        object.__setattr__(self, "demand_history", cleaned_history)

        if self.annual_qty is not None:
            qty = _validate_finite_non_negative(self.annual_qty, "annual_qty")
            object.__setattr__(self, "annual_qty", qty)

    @property
    def resolved_annual_qty(self) -> float:
        """Use explicit annual_qty if provided, otherwise sum demand_history."""
        if self.annual_qty is not None:
            return float(self.annual_qty)
        return float(sum(self.demand_history))

    @property
    def annual_value(self) -> float:
        """Annual usage value = quantity * unit_cost."""
        return self.resolved_annual_qty * float(self.unit_cost)


@dataclass(frozen=True)
class SkuResult:
    """Classified output for a single retail SKU."""

    sku: str
    annual_qty: float
    unit_cost: float
    annual_value: float
    cumulative_value_pct: float
    mean_demand: float
    std_demand: float
    cv: float
    abc_class: str
    xyz_class: str
    segment: str


def _mean_and_std(values: Sequence[float], sample: bool) -> tuple[float, float]:
    n = len(values)
    if n == 0:
        return 0.0, 0.0
    mean = sum(values) / n
    if n == 1:
        return mean, 0.0
    denom = (n - 1) if sample else n
    variance = sum((x - mean) ** 2 for x in values) / denom
    return mean, math.sqrt(max(0.0, variance))


def _classify_abc(
    prev_cum_pct: float,
    value: float,
    total_value: float,
    config: AbcXyzConfig,
) -> str:
    if value <= 0.0 or total_value <= 0.0:
        return "C"
    if prev_cum_pct < config.abc_a_limit:
        return "A"
    if prev_cum_pct < config.abc_b_limit:
        return "B"
    return "C"


def _classify_xyz(mean: float, cv: float, config: AbcXyzConfig) -> str:
    if mean <= 0.0:
        return "Z"
    if cv <= config.xyz_x_limit:
        return "X"
    if cv <= config.xyz_y_limit:
        return "Y"
    return "Z"


def analyze_skus(
    items: Iterable[SkuInput | dict],
    config: AbcXyzConfig | None = None,
) -> list[SkuResult]:
    """Run retail ABC-XYZ classification on a collection of SKUs.

    Each item may be a ``SkuInput`` or a dict with keys:
    ``sku``, ``unit_cost``, ``demand_history`` (list of numbers), and optional ``annual_qty``.
    """
    cfg = config or AbcXyzConfig()
    normalized: list[SkuInput] = []
    seen_skus: set[str] = set()

    for item in items:
        if isinstance(item, SkuInput):
            sku_input = item
        elif isinstance(item, dict):
            for required_key in ("sku", "unit_cost", "demand_history"):
                if required_key not in item:
                    raise ValueError(f"Missing required key: {required_key!r}")
            sku_input = SkuInput(
                sku=str(item["sku"]),
                unit_cost=float(item["unit_cost"]),
                demand_history=item["demand_history"],
                annual_qty=(
                    float(item["annual_qty"])
                    if item.get("annual_qty") is not None
                    else None
                ),
            )
        else:
            raise TypeError(f"Expected SkuInput or dict, got {type(item).__name__}")

        if sku_input.sku in seen_skus:
            raise ValueError(f"Duplicate SKU found: {sku_input.sku!r}")
        seen_skus.add(sku_input.sku)
        normalized.append(sku_input)

    if not normalized:
        return []

    sorted_items = sorted(
        normalized,
        key=lambda x: (-x.annual_value, x.sku),
    )
    total_value = sum(item.annual_value for item in sorted_items)

    results: list[SkuResult] = []
    running_value = 0.0

    for item in sorted_items:
        value = item.annual_value
        prev_cum_pct = (running_value / total_value) if total_value > 0.0 else 1.0
        running_value += value
        cum_pct = min(1.0, running_value / total_value) if total_value > 0.0 else 1.0

        mean, std = _mean_and_std(item.demand_history, sample=cfg.use_sample_std)
        cv = (std / mean) if mean > 0.0 else float("inf")

        abc = _classify_abc(prev_cum_pct, value, total_value, cfg)
        xyz = _classify_xyz(mean, cv, cfg)

        results.append(
            SkuResult(
                sku=item.sku,
                annual_qty=item.resolved_annual_qty,
                unit_cost=float(item.unit_cost),
                annual_value=value,
                cumulative_value_pct=cum_pct,
                mean_demand=mean,
                std_demand=std,
                cv=cv,
                abc_class=abc,
                xyz_class=xyz,
                segment=f"{abc}{xyz}",
            )
        )

    return results


def summarize_matrix(results: Iterable[SkuResult]) -> dict[str, dict[str, float | int]]:
    """Aggregate SKU counts and total value per 9-box segment (AX..CZ)."""
    segments = [f"{a}{x}" for a in ("A", "B", "C") for x in ("X", "Y", "Z")]
    summary: dict[str, dict[str, float | int]] = {
        seg: {"count": 0, "total_value": 0.0} for seg in segments
    }
    for r in results:
        if r.segment not in summary:
            raise ValueError(f"Unknown segment {r.segment!r} for SKU {r.sku!r}")
        bucket = summary[r.segment]
        bucket["count"] = int(bucket["count"]) + 1
        bucket["total_value"] = float(bucket["total_value"]) + r.annual_value
    return summary


def analyze_csv(
    csv_path: str | Path,
    demand_prefix: str = "m_",
    sku_col: str = "sku",
    unit_cost_col: str = "unit_cost",
    annual_qty_col: str | None = "annual_qty",
    config: AbcXyzConfig | None = None,
) -> list[SkuResult]:
    """Load SKU records from a CSV file and run ABC-XYZ analysis."""
    path = Path(csv_path)
    items: list[SkuInput] = []

    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None:
            return []

        field_set = set(reader.fieldnames)
        if sku_col not in field_set:
            raise ValueError(f"Missing required SKU column: {sku_col!r}")
        if unit_cost_col not in field_set:
            raise ValueError(f"Missing required unit cost column: {unit_cost_col!r}")

        demand_cols = [c for c in reader.fieldnames if c.startswith(demand_prefix)]

        for row in reader:
            demand = [
                float(row[c].strip())
                for c in demand_cols
                if row.get(c) is not None and row[c].strip() != ""
            ]
            raw_qty = row.get(annual_qty_col) if annual_qty_col else None
            annual_qty = (
                float(raw_qty.strip())
                if raw_qty is not None and raw_qty.strip() != ""
                else None
            )
            items.append(
                SkuInput(
                    sku=row[sku_col],
                    unit_cost=float(row[unit_cost_col].strip()),
                    demand_history=demand,
                    annual_qty=annual_qty,
                )
            )

    return analyze_skus(items, config=config)
