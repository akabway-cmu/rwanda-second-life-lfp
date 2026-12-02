"""
Sensitivity analysis for the new vs second-life LFP battery comparison.

Reads the openLCA results (results/openlca/gwp_results.csv) and the sourced
inputs in data/inventory, changes one uncertain input at a time, and reports
for each case:
  - total kg CO2-eq per MWh delivered by a new battery
  - the break-even second-life cycle life (cycles a repurposed pack must
    last to match a new one per MWh delivered)

No openLCA connection is needed. Run from the repository folder:
    python scripts/sensitivity.py

Outputs: results/sensitivity/sensitivity.csv and break_even_cycles.png
"""

import csv
import math
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
INV = REPO / "data" / "inventory"
OUT = REPO / "results" / "sensitivity"

# IPCC AR5 WGIII (2014), Annex III, Table A.III.2: life cycle emissions of
# rooftop solar PV, min / median / max = 26 / 41 / 60 g CO2-eq per kWh.
PV_MIN, PV_MED, PV_MAX = 0.026, 0.041, 0.060

# Share of a new pack used as replacement cells in repurposing (same as the
# openLCA model): 0.82 kg of 8.649 kg.
REPLACED_SHARE = 0.82 / 8.649
LFP_KG_PER_KWH = 2.66


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ------------------------------------------------------------------ inputs
A = {r["parameter"]: r for r in read_csv(INV / "assumptions.csv")}
G = {r["material"]: float(r["kg_co2e_per_kg"]) for r in read_csv(INV / "greet_emission_factors.csv")
     if r["kg_co2e_per_kg"]}

gwp = [r for r in read_csv(REPO / "results" / "openlca" / "gwp_results.csv") if "100" in r["impact_category"]]
NEW_PROD = float(next(r["value"] for r in gwp if r["system"].endswith(", new")))
SL_PROD = float(next(r["value"] for r in gwp if "second life" in r["system"]))

BASE = {
    "new_prod": NEW_PROD,                      # kg CO2-eq per kWh rated
    "sl_prod": SL_PROD,
    "cap_new": float(A["usable_capacity"]["new_battery"]),
    "cyc_new": float(A["cycle_life"]["new_battery"]),
    "dod_new": float(A["depth_of_discharge"]["new_battery"]),
    "rte_new": float(A["round_trip_efficiency"]["new_battery"]),
    "cap_sl": float(A["usable_capacity"]["second_life_battery"]),
    "dod_sl": float(A["depth_of_discharge"]["second_life_battery"]),
    "rte_sl": float(A["round_trip_efficiency"]["second_life_battery"]),
    "charge": float(A["grid_emission_factor_rwanda"]["new_battery"]),  # kg per kWh used to charge
}


def evaluate(p):
    """Return (new battery total per MWh, break-even second-life cycles)."""
    delivered_new = p["cap_new"] * p["cyc_new"] * p["dod_new"]          # kWh per kWh rated
    prod_new = p["new_prod"] / delivered_new * 1000                       # kg per MWh
    loss_new = (1 / p["rte_new"] - 1) * 1000 * p["charge"]
    loss_sl = (1 / p["rte_sl"] - 1) * 1000 * p["charge"]
    total_new = prod_new + loss_new
    margin = total_new - loss_sl                                          # room left for production
    if margin <= 0:
        return total_new, math.inf
    return total_new, p["sl_prod"] * 1000 / (margin * p["cap_sl"] * p["dod_sl"])


def case(name, group, **changes):
    p = dict(BASE, **changes)
    total, be = evaluate(p)
    return {"group": group, "case": name, "new_total_per_mwh": total, "break_even_cycles": be,
            "changes": "; ".join(f"{k}={v:.4g}" for k, v in changes.items()) or "none"}


hydro_extra = LFP_KG_PER_KWH * (G["LFP cathode (sensitivity)"] - G["LFP cathode (base)"])
CASES = [
    case("Base: grid charging, equal efficiency", "Base"),
    # charging source, equal efficiency
    case("Solar charging (PV median)", "Charging source", charge=PV_MED),
    case("Grid factor low (2020, 0.247)", "Charging source", charge=0.247),
    case("Grid factor high (2018, 0.390)", "Charging source", charge=0.390),
    # efficiency of both batteries
    case("Efficiency 0.80, both", "Efficiency", rte_new=0.80, rte_sl=0.80),
    case("Efficiency 0.95, both", "Efficiency", rte_new=0.95, rte_sl=0.95),
    # second-life pack less efficient than new (scenario, not sourced)
    case("Second life 2 points less efficient, grid", "Second-life efficiency", rte_sl=BASE["rte_sl"] - 0.02),
    case("Second life 5 points less efficient, grid", "Second-life efficiency", rte_sl=BASE["rte_sl"] - 0.05),
    case("Second life 2 points less efficient, solar", "Second-life efficiency", rte_sl=BASE["rte_sl"] - 0.02, charge=PV_MED),
    case("Second life 5 points less efficient, solar", "Second-life efficiency", rte_sl=BASE["rte_sl"] - 0.05, charge=PV_MED),
    # materials and capacity
    case("LFP made by hydrothermal route", "Materials",
         new_prod=NEW_PROD + hydro_extra, sl_prod=SL_PROD + REPLACED_SHARE * hydro_extra),
    case("Second-life capacity 0.7", "Capacity", cap_sl=0.7),
    case("Second-life capacity 0.9", "Capacity", cap_sl=0.9),
]

# ----------------------------------------------------------------- outputs
OUT.mkdir(parents=True, exist_ok=True)
with open(OUT / "sensitivity.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["group", "case", "new_battery_kg_co2e_per_mwh", "break_even_second_life_cycles", "changes"])
    for c in CASES:
        be = "never" if math.isinf(c["break_even_cycles"]) else f"{c['break_even_cycles']:.0f}"
        w.writerow([c["group"], c["case"], f"{c['new_total_per_mwh']:.1f}", be, c["changes"]])

print(f"{'Case':48} {'New, kg/MWh':>12} {'Break-even':>11}")
for c in CASES:
    be = "never" if math.isinf(c["break_even_cycles"]) else f"{c['break_even_cycles']:.0f}"
    print(f"{c['case']:48} {c['new_total_per_mwh']:12.1f} {be:>11}")

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
except ImportError:
    print("\nmatplotlib not installed, so no chart. Install with: pip install matplotlib")
else:
    names = [c["case"] for c in CASES][::-1]
    cap = 4000
    vals = [min(c["break_even_cycles"], cap) for c in CASES][::-1]
    base_val = CASES[0]["break_even_cycles"]
    fig, ax = plt.subplots(figsize=(9, 6))
    colors = ["#c0392b" if math.isinf(c["break_even_cycles"]) else "#2e86c1" for c in CASES][::-1]
    ax.barh(names, vals, color=colors)
    ax.axvline(base_val, color="black", linestyle="--", linewidth=1, label=f"Base: {base_val:.0f} cycles")
    for y, c in enumerate(CASES[::-1]):
        if math.isinf(c["break_even_cycles"]):
            ax.text(cap - 60, y, "never breaks even", va="center", ha="right", fontsize=8, color="white")
        else:
            ax.text(c["break_even_cycles"] + 40, y, f"{c['break_even_cycles']:.0f}", va="center", fontsize=8)
    ax.set_xlim(0, cap + 200)
    ax.set_xlabel("Second-life cycles needed to match a new battery (per MWh delivered)")
    ax.set_title("Break-even second-life cycle life: sensitivity")
    ax.legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(OUT / "break_even_cycles.png", dpi=150)
    print(f"\nSaved: {OUT / 'sensitivity.csv'} and break_even_cycles.png")
