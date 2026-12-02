<div align="center">

<img src="assets/icon.svg" width="96" height="96" alt="abc_xyz logo" />

# abc_xyz

**Simple, zero-dependency retail ABC-XYZ inventory segmentation for Python.**

[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Rust](https://img.shields.io/badge/Rust-Core_(Planned)-DEA584?logo=rust&logoColor=white)](#roadmap)
[![Hybrid PyO3 + Maturin](https://img.shields.io/badge/Hybrid-PyO3%20%2B%20Maturin-F59E0B?logo=rust&logoColor=white)](#roadmap)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-zero-10B981)](#installation)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

</div>

---

## Why `abc_xyz`?

In retail and supply chain management, running **ABC-XYZ analysis** usually means rewriting the same spreadsheet formulas or `pandas` scripts over and over.

`abc_xyz` turns that workflow into a clean, reusable Python library with **zero external dependencies** — so you can classify thousands of SKUs in a few lines of code.

---

## What is ABC-XYZ Analysis?

It segments your inventory along two dimensions into a **9-box matrix (`AX` to `CZ`)**:

1. **ABC (Financial Value — Pareto):**
   - **A:** Top ~80% of total annual value
   - **B:** Next ~15% of total annual value
   - **C:** Remaining ~5% of total annual value

2. **XYZ (Demand Predictability — Coefficient of Variation $\text{CV} = \sigma / \mu$):**
   - **X:** Stable demand ($\text{CV} \le 0.5$)
   - **Y:** Variable / seasonal demand ($0.5 < \text{CV} \le 1.0$)
   - **Z:** Erratic / sporadic demand ($\text{CV} > 1.0$)

| | **X (Stable)** | **Y (Variable)** | **Z (Erratic)** |
| :--- | :--- | :--- | :--- |
| **A (High Value)** | **AX** — Automate replenishment, tight stock | **AY** — Monitor forecasts & seasonality | **AZ** — High-value buffer or made-to-order |
| **B (Medium Value)** | **BX** — Standard reorder rules | **BY** — Periodic review | **BZ** — Safety stock review |
| **C (Low Value)** | **CX** — Bulk / low-touch reorder | **CY** — Review occasionally | **CZ** — Consider drop-ship or delist |

---

## Installation

Install directly from GitHub in one command:

```bash
pip install git+https://github.com/SohanDS07/abc_xyz-analysis.git
```

Or clone and install locally for development:

```bash
git clone https://github.com/SohanDS07/abc_xyz-analysis.git
cd abc_xyz-analysis
pip install -e .
```

---

## Quickstart

### 1. Analyze SKUs from Python

```python
from abc_xyz import analyze_skus, summarize_matrix

items = [
    {"sku": "SKU-001", "unit_cost": 120.0, "demand_history": [100, 105, 98, 102]},
    {"sku": "SKU-002", "unit_cost": 45.0,  "demand_history": [40, 80, 35, 90]},
    {"sku": "SKU-003", "unit_cost": 15.0,  "demand_history": [5, 0, 25, 0]},
]

results = analyze_skus(items)

for r in results:
    print(f"{r.sku}: segment={r.segment} | value=${r.annual_value:,.2f} | cv={r.cv:.2f}")

print("\nMatrix Summary:")
for seg, stats in summarize_matrix(results).items():
    if stats["count"] > 0:
        print(f"  {seg}: {stats['count']} SKUs (${stats['total_value']:,.2f})")
```

### 2. Analyze Directly from CSV

Given a CSV with `sku`, `unit_cost`, and monthly demand columns (`m_1`, `m_2`, ...):

```python
from abc_xyz import analyze_csv

results = analyze_csv("examples/sample_inventory.csv")
for r in results:
    print(r.sku, r.segment, r.abc_class, r.xyz_class)
```

You can also run the included example script:

```bash
python examples/quickstart.py
```

---

## How to Configure Thresholds (`AbcXyzConfig`)

By default, `abc_xyz` uses standard retail cutoffs (`80/95` for ABC and `0.5/1.0` for XYZ). You can customize any threshold with `AbcXyzConfig`:

```python
from abc_xyz import AbcXyzConfig, analyze_skus

config = AbcXyzConfig(
    abc_a_limit=0.75,   # Top 75% of cumulative value -> Class A
    abc_b_limit=0.90,   # From 75% up to 90% -> Class B (above 90% -> Class C)
    xyz_x_limit=0.40,   # CV <= 0.40 -> Class X
    xyz_y_limit=0.90,   # 0.40 < CV <= 0.90 -> Class Y (above 0.90 -> Class Z)
    use_sample_std=True # True = sample std dev (n - 1), False = population (n)
)

results = analyze_skus(items, config=config)
```

| Parameter | Default | Rule | Meaning |
| :--- | :--- | :--- | :--- |
| `abc_a_limit` | `0.80` | `0 < abc_a_limit < abc_b_limit` | Cumulative value share cutoff for **A** |
| `abc_b_limit` | `0.95` | `abc_a_limit < abc_b_limit <= 1.0` | Cumulative value share cutoff for **B** (rest is **C**) |
| `xyz_x_limit` | `0.50` | `0 <= xyz_x_limit < xyz_y_limit` | Max Coefficient of Variation for **X** (stable) |
| `xyz_y_limit` | `1.00` | `xyz_x_limit < xyz_y_limit` | Max Coefficient of Variation for **Y** (above is **Z**) |
| `use_sample_std` | `True` | `bool` | Use `n - 1` (`True`) or `n` (`False`) for standard deviation |

---

## Input & Output Reference

### Input (`SkuInput` or `dict`)
- `sku` (`str`): Product identifier.
- `unit_cost` (`float`): Cost or price per unit.
- `demand_history` (`list[float]`): Demand across time periods (e.g., 6 or 12 months).
- `annual_qty` (`float | None`, optional): Total annual quantity. If omitted, `sum(demand_history)` is used.

### Output (`SkuResult`)
Each item returned by `analyze_skus` / `analyze_csv` has:
- `segment`: Combined class (`"AX"` .. `"CZ"`)
- `abc_class` / `xyz_class`: Individual `"A"|"B"|"C"` and `"X"|"Y"|"Z"` labels
- `annual_value`: `annual_qty * unit_cost`
- `cumulative_value_pct`: Cumulative share (`0.0` to `1.0`) after sorting descending by value
- `mean_demand`, `std_demand`, `cv`: Demand statistics

---

## Benchmarks

Measured on **Python 3.12.4** (12 months of demand history per SKU, `analyze_skus`):

| Dataset Size | Pure Python (`abc_xyz`) | Pure Rust (`abc-xyz-core`) | Hybrid (`PyO3` + `maturin`) |
| :--- | :--- | :--- | :--- |
| **1,000 SKUs** | `13.88 ms` | Planned | Planned |
| **10,000 SKUs** | `107.66 ms` | Planned | Planned |
| **50,000 SKUs** | `640.79 ms` | Planned | Planned |
| **100,000 SKUs** | `2,235.15 ms` | Planned | Planned |

---

## Project Structure

```text
abc_xyz/
├── .github/
│   ├── ISSUE_TEMPLATE/
│   ├── PULL_REQUEST_TEMPLATE.md
│   └── workflows/ci.yml        # Automated tests on push & PR
├── assets/
│   └── icon.svg                # Modern 3x3 matrix SVG logo
├── examples/
│   ├── quickstart.py           # Runnable Python example
│   └── sample_inventory.csv    # Sample retail SKU dataset
├── src/
│   └── abc_xyz/
│       ├── __init__.py         # Public API exports
│       └── analyzer.py         # Core ABC-XYZ engine
├── tests/
│   └── test_analyzer.py        # Unit tests
├── .gitignore
├── CHANGELOG.md
├── CODE_OF_CONDUCT.md
├── CONTRIBUTING.md
├── LICENSE
├── pyproject.toml
└── README.md
```

---

## Running Tests

```bash
python -m unittest discover -s tests -v
```

---

## Roadmap

- [x] Pure Python zero-dependency core (`analyze_skus`, `analyze_csv`, `summarize_matrix`)
- [ ] Pure Rust crate (`abc-xyz-core`) for native Rust pipelines
- [ ] Hybrid Rust + Python bindings via `PyO3` & `maturin` for million-SKU datasets

---

## Contributing & License

Contributions are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
Released under the [MIT License](LICENSE).
