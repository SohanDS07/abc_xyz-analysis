import math
import tempfile
import unittest
from pathlib import Path

from abc_xyz import AbcXyzConfig, SkuInput, analyze_csv, analyze_skus, summarize_matrix


class TestAbcXyzAnalyzer(unittest.TestCase):
    def test_basic_classification(self) -> None:
        items = [
            {"sku": "SKU-001", "unit_cost": 100.0, "demand_history": [100, 102, 98, 100]},
            {"sku": "SKU-002", "unit_cost": 20.0, "demand_history": [10, 40, 15, 55]},
            {"sku": "SKU-003", "unit_cost": 2.0, "demand_history": [0, 0, 20, 0]},
        ]

        results = analyze_skus(items)
        by_sku = {r.sku: r for r in results}

        self.assertEqual(by_sku["SKU-001"].segment, "AX")
        self.assertEqual(by_sku["SKU-002"].segment, "BY")
        self.assertEqual(by_sku["SKU-003"].segment, "CZ")

        summary = summarize_matrix(results)
        self.assertEqual(summary["AX"]["count"], 1)
        self.assertEqual(summary["BY"]["count"], 1)
        self.assertEqual(summary["CZ"]["count"], 1)

    def test_empty_input(self) -> None:
        self.assertEqual(analyze_skus([]), [])

    def test_single_sku_is_class_a(self) -> None:
        results = analyze_skus([SkuInput(sku="ONLY", unit_cost=10.0, demand_history=[50, 50])])
        self.assertEqual(results[0].abc_class, "A")
        self.assertEqual(results[0].xyz_class, "X")
        self.assertEqual(results[0].cumulative_value_pct, 1.0)

    def test_top_heavy_sku_is_still_class_a(self) -> None:
        items = [
            {"sku": "BIG", "unit_cost": 90.0, "demand_history": [10, 10]},
            {"sku": "SMALL", "unit_cost": 10.0, "demand_history": [10, 10]},
        ]
        results = analyze_skus(items)
        self.assertEqual(results[0].sku, "BIG")
        self.assertEqual(results[0].abc_class, "A")
        self.assertEqual(results[1].sku, "SMALL")
        self.assertEqual(results[1].abc_class, "B")

    def test_all_zero_value_skus_are_cz(self) -> None:
        results = analyze_skus(
            [
                SkuInput(sku="Z1", unit_cost=0.0, demand_history=[10, 10]),
                SkuInput(sku="Z2", unit_cost=5.0, demand_history=[0, 0, 0]),
            ]
        )
        for r in results:
            self.assertEqual(r.abc_class, "C")

    def test_single_period_demand_has_zero_std(self) -> None:
        results = analyze_skus([SkuInput(sku="ONE", unit_cost=10.0, demand_history=[25])])
        self.assertEqual(results[0].std_demand, 0.0)
        self.assertEqual(results[0].cv, 0.0)
        self.assertEqual(results[0].xyz_class, "X")

    def test_empty_demand_history_is_z(self) -> None:
        results = analyze_skus(
            [SkuInput(sku="NODEMAND", unit_cost=10.0, demand_history=[], annual_qty=5)]
        )
        self.assertEqual(results[0].xyz_class, "Z")
        self.assertTrue(math.isinf(results[0].cv))

    def test_duplicate_sku_raises(self) -> None:
        with self.assertRaises(ValueError):
            analyze_skus(
                [
                    {"sku": "DUP", "unit_cost": 10.0, "demand_history": [1]},
                    {"sku": " DUP ", "unit_cost": 20.0, "demand_history": [2]},
                ]
            )

    def test_negative_or_nan_raises(self) -> None:
        with self.assertRaises(ValueError):
            SkuInput(sku="NEG", unit_cost=-1.0, demand_history=[1, 2])
        with self.assertRaises(ValueError):
            SkuInput(sku="NAN", unit_cost=float("nan"), demand_history=[1, 2])
        with self.assertRaises(ValueError):
            SkuInput(sku="INF", unit_cost=10.0, demand_history=[1, float("inf")])

    def test_invalid_config_raises(self) -> None:
        with self.assertRaises(ValueError):
            AbcXyzConfig(abc_a_limit=0.9, abc_b_limit=0.8)
        with self.assertRaises(ValueError):
            AbcXyzConfig(xyz_x_limit=float("nan"))

    def test_analyze_csv_with_bom_and_whitespace(self) -> None:
        csv_text = (
            "\ufeffsku,unit_cost,m_1,m_2,m_3\n"
            "ITEM_A, 50 ,100,102,98\n"
            "ITEM_B,5,10, ,5\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "inventory.csv"
            path.write_text(csv_text, encoding="utf-8")
            results = analyze_csv(path)
            self.assertEqual(len(results), 2)
            self.assertEqual(results[0].sku, "ITEM_A")
            self.assertEqual(results[0].abc_class, "A")

    def test_analyze_csv_missing_column_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.csv"
            path.write_text("name,price\nA,10\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                analyze_csv(path)


if __name__ == "__main__":
    unittest.main()
