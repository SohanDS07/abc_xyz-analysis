from abc_xyz import AbcXyzConfig, analyze_csv, analyze_skus, summarize_matrix

items = [
    {"sku": "SKU-001", "unit_cost": 120.0, "demand_history": [100, 105, 98, 102]},
    {"sku": "SKU-002", "unit_cost": 45.0, "demand_history": [40, 80, 35, 90]},
    {"sku": "SKU-003", "unit_cost": 15.0, "demand_history": [5, 0, 25, 0]},
]

config = AbcXyzConfig(
    abc_a_limit=0.80,
    abc_b_limit=0.95,
    xyz_x_limit=0.50,
    xyz_y_limit=1.00,
)

results = analyze_skus(items, config=config)
for r in results:
    print(f"{r.sku}: segment={r.segment} value=${r.annual_value:,.2f} cv={r.cv:.2f}")

print("\nMatrix summary:")
for seg, stats in summarize_matrix(results).items():
    if stats["count"] > 0:
        print(f"  {seg}: {stats['count']} SKUs (${stats['total_value']:,.2f})")

print("\nCSV example:")
for r in analyze_csv("examples/sample_inventory.csv", config=config):
    print(f"  {r.sku}: {r.segment}")
