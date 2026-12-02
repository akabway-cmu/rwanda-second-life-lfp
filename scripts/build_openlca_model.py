"""
Build the new and second-life LFP battery models in openLCA and calculate
their global warming impact (IPCC 2013 GWP 100a).

What it does
1. Creates one simple process per GREET material: output 1 kg of the
   material, emission of its GREET GHG factor as "Carbon dioxide, fossil".
2. Creates "Electricity, Rwanda grid (Ember 2024)": output 1 kWh, emission
   of the Ember grid factor.
3. Builds "LFP battery pack, 1 kWh, new" from the Wang et al. (2022)
   inventory, linking each input to an ELCD or GREET process.
4. Builds "LFP battery pack, 1 kWh, repurposed for second life".
5. Creates a product system for each pack and calculates GWP 100a.
6. Writes results to results/openlca/gwp_results.csv and prints the
   break-even second-life cycle life.

How to run
- Open openLCA, activate the ELCD GreenDelta database (with the openLCA
  LCIA methods imported into it).
- Start the IPC server: Tools > Developer tools > IPC Server, port 8080.
- From the repository folder:  python scripts/build_openlca_model.py

Running it again updates the same processes instead of making copies.
"""

import csv
import sys
import uuid
from pathlib import Path

import olca_ipc as ipc
import olca_schema as o

PORT = 8080
REPO = Path(__file__).resolve().parents[1]
INV = REPO / "data" / "inventory"
OUT = REPO / "results" / "openlca"
CATEGORY = "My battery LCA"
NS = uuid.UUID("6f1c2b1e-9d2a-4c55-9a51-3a0b2c7d8e10")  # fixed namespace for stable ids

# Mass of the new 1 kWh pack in the inventory (sum of listed components, kg).
NEW_PACK_MASS_KG = 8.649

client = ipc.Client(PORT)


def uid(name: str) -> str:
    return str(uuid.uuid5(NS, name))


def fail(msg: str):
    print("\nSTOPPED: " + msg)
    sys.exit(1)


# ---------------------------------------------------------------- lookups
print("Reading the database ...")
PROCESSES = client.get_descriptors(o.Process)
FLOWS = client.get_descriptors(o.Flow)


def find_process(prefix: str, location: str | None = None) -> o.Ref:
    """Find exactly one process whose name starts with the given text.
    openLCA stores the region (e.g. EU-27) as the process location,
    not in the name, so it is matched separately."""
    hits = [p for p in PROCESSES if p.name and p.name.startswith(prefix)]
    if location:
        hits = [p for p in hits if p.location and location.lower() in p.location.lower()]
    if len(hits) == 1:
        return hits[0]
    if not hits:
        word = prefix.split(",")[0]
        near = [f"{p.name} [{p.location}]" for p in PROCESSES
                if p.name and word.lower() in p.name.lower()]
        fail(f"no process starts with '{prefix}' in location '{location}'. Similar:\n  "
             + "\n  ".join(near[:20]))
    fail(f"more than one process starts with '{prefix}':\n  "
         + "\n  ".join(f"{p.name} [{p.location}]" for p in hits))


def reference_exchange(process_ref: o.Ref) -> o.Exchange:
    proc = client.get(o.Process, process_ref.id)
    for e in proc.exchanges or []:
        if e.is_quantitative_reference:
            return e
    fail(f"process '{process_ref.name}' has no reference flow")


def co2_fossil() -> o.Ref:
    hits = [f for f in FLOWS if f.name == "Carbon dioxide, fossil"
            and f.category and "air" in f.category.lower()]
    if not hits:
        fail("elementary flow 'Carbon dioxide, fossil' (emission to air) not found")
    hits.sort(key=lambda f: ("unspecified" not in f.category.lower(), f.category))
    print(f"  CO2 flow: {hits[0].name} [{hits[0].category}]")
    return hits[0]


def flow_property(name: str) -> o.Ref:
    ref = client.find(o.FlowProperty, name)
    if ref is None:
        fail(f"flow property '{name}' not found")
    return ref


def ref_unit(prop: o.Ref) -> o.Ref:
    """Reference unit of a flow property, e.g. kg for Mass."""
    fp = client.get(o.FlowProperty, prop.id)
    ug = client.get(o.UnitGroup, fp.unit_group.id)
    for u in ug.units or []:
        if u.is_ref_unit:
            return o.Ref(id=u.id, name=u.name, ref_type=o.RefType.Unit)
    fail(f"no reference unit for '{prop.name}'")


def flow_unit(flow_ref: o.Ref):
    """Reference flow property and unit of a flow."""
    flow = client.get(o.Flow, flow_ref.id)
    for f in flow.flow_properties or []:
        if f.is_ref_flow_property:
            return f.flow_property, ref_unit(f.flow_property)
    fail(f"flow '{flow_ref.name}' has no reference flow property")


MASS = flow_property("Mass")
ITEMS = flow_property("Number of items")
CO2 = co2_fossil()
CO2_PROP, CO2_UNIT = flow_unit(CO2)


def convert(amount: float, unit: str, ref_unit: str) -> float:
    """Convert inventory units to the provider's reference unit."""
    if unit == ref_unit or unit == "item":
        return amount
    table = {("kWh", "MJ"): 3.6, ("MJ", "kWh"): 1 / 3.6}
    if (unit, ref_unit) in table:
        return amount * table[(unit, ref_unit)]
    fail(f"cannot convert {unit} to {ref_unit}")


# ------------------------------------------------- simple emission processes
def emission_process(name: str, prop: o.Ref, kg_co2e: float, note: str) -> o.Ref:
    flow = o.new_product(name, prop)
    flow.id = uid("flow:" + name)
    flow.category = CATEGORY
    client.put(flow)
    proc = o.new_process(name)
    proc.id = uid("process:" + name)
    proc.category = CATEGORY + "/Emission factors"
    proc.description = note
    ref = o.new_output(proc, flow, 1.0, ref_unit(prop))
    ref.flow_property = prop
    ref.is_quantitative_reference = True
    em = o.new_output(proc, CO2, kg_co2e, CO2_UNIT)
    em.flow_property = CO2_PROP
    client.put(proc)
    print(f"  {name}: {kg_co2e} kg CO2-eq per unit")
    return o.Ref(id=proc.id, name=name, ref_type=o.RefType.Process)


print("Creating GREET emission factor processes ...")
greet = {}
with open(INV / "greet_emission_factors.csv", newline="", encoding="utf-8") as f:
    for row in csv.DictReader(f):
        if row["kg_co2e_per_kg"]:
            greet[row["material"]] = float(row["kg_co2e_per_kg"])


def greet_process(label: str, material: str) -> o.Ref:
    return emission_process(
        f"{label}, GREET 2025 Rev1", MASS, greet[material],
        f"R&D GREET 2 2025 Rev1, GHG factor for {material}. See greet_emission_factors.csv.")


LFP = greet_process("LFP cathode material (solid state)", "LFP cathode (base)")
GRAPHITE = greet_process("Graphite, synthetic", "graphite")
PVDF = greet_process("PVDF binder", "PVDF binder")
LIPF6 = greet_process("LiPF6", "LiPF6")
EC = greet_process("Ethylene carbonate", "ethylene carbonate (EC)")
DMC = greet_process("Dimethyl carbonate", "dimethyl carbonate (DMC)")

print("Creating Rwanda electricity process ...")
with open(INV / "assumptions.csv", newline="", encoding="utf-8") as f:
    assumptions = {r["parameter"]: r for r in csv.DictReader(f)}
grid = float(assumptions["grid_emission_factor_rwanda"]["new_battery"])
ENERGY = flow_property("Energy")
RW_ELEC_NAME = "Electricity, Rwanda grid, Ember 2024"
# the Energy flow property's reference unit is MJ in openLCA, so the factor is per MJ
if ref_unit(ENERGY).name != "MJ":
    fail("expected MJ as the reference unit of Energy")
RW_ELEC = emission_process(RW_ELEC_NAME, ENERGY, grid / 3.6,
                           "Ember via Our World in Data, Rwanda 2024: 353.98 g CO2-eq per kWh (per MJ here).")

# ------------------------------------------------------------ battery packs
ELCD = {
    # name starts with ..., location (None = any)
    "aluminium sheet": ("Aluminium sheet, production mix, at plant", None),
    "aluminium extrusion": ("Aluminium extrusion profile, production mix, at plant", None),
    "copper sheet": ("Copper sheet, consumption mix, at plant", None),
    "copper wire": ("Copper wire, consumption mix, at plant", None),
    "polypropylene": ("Polypropylene granulate (PP), production mix, at plant", None),
    "polybutadiene": ("Polybutadiene granulate (PB), production mix", None),
    "electricity EU": ("Electricity grid mix 1kV-60kV, consumption mix, at consumer, AC, 1kV - 60kV", "EU-27"),
    "steam EU": ("Process steam from natural gas, consumption mix, at plant, heat plant, MJ", "EU-27"),
}

# (label, provider, amount, unit). Provider is an ELCD key or a Ref made above.
NEW_PACK = [
    ("LFP cathode", LFP, 2.66, "kg"),
    ("aluminium foil", "aluminium sheet", 0.67, "kg"),
    ("binder PVDF", PVDF, 0.12, "kg"),
    ("graphite", GRAPHITE, 1.15, "kg"),
    ("copper foil", "copper sheet", 0.99, "kg"),
    ("binder SBR (proxy: polybutadiene)", "polybutadiene", 0.58, "kg"),
    ("LiPF6", LIPF6, 0.27, "kg"),
    ("DMC", DMC, 0.23, "kg"),
    ("EC", EC, 0.65, "kg"),
    ("DEC (proxy: DMC)", DMC, 0.21, "kg"),
    ("EMC (proxy: DMC)", DMC, 0.63, "kg"),
    ("separator (polypropylene)", "polypropylene", 0.035, "kg"),
    ("aluminium cooling pipe", "aluminium extrusion", 0.033, "kg"),
    ("aluminium non-cell components", "aluminium sheet", 0.033, "kg"),
    ("copper non-cell", "copper wire", 0.038, "kg"),
    ("polypropylene non-cell", "polypropylene", 0.35, "kg"),
    ("manufacturing electricity (proxy: EU-27)", "electricity EU", 15.54, "kWh"),
    ("process heat, natural gas (proxy: EU-27)", "steam EU", 22.13, "MJ"),
]


USED_PROVIDERS = set()


def add_input(proc: o.Process, label: str, provider, amount: float, unit: str):
    prov = find_process(*ELCD[provider]) if isinstance(provider, str) else provider
    USED_PROVIDERS.add(prov.name)
    ref_ex = reference_exchange(prov)
    r_unit = ref_ex.unit.name if ref_ex.unit else unit
    value = convert(amount, unit, r_unit)
    ex = o.new_input(proc, ref_ex.flow, value, ref_ex.unit)
    ex.flow_property = ref_ex.flow_property
    ex.default_provider = prov
    ex.description = label
    print(f"  {label}: {value:.4g} {r_unit} <- {prov.name} [{prov.location}]")


def pack_process(name: str, items, note: str) -> o.Ref:
    flow = o.new_product(name, ITEMS)
    flow.id = uid("flow:" + name)
    flow.category = CATEGORY
    client.put(flow)
    proc = o.new_process(name)
    proc.id = uid("process:" + name)
    proc.category = CATEGORY
    proc.description = note
    ref = o.new_output(proc, flow, 1.0, ref_unit(ITEMS))
    ref.flow_property = ITEMS
    ref.is_quantitative_reference = True
    for label, provider, amount, unit in items:
        add_input(proc, label, provider, amount, unit)
    client.put(proc)
    return o.Ref(id=proc.id, name=name, ref_type=o.RefType.Process)


print("Building the new battery pack ...")
NEW_NAME = "LFP battery pack, 1 kWh, new"
NEW = pack_process(NEW_NAME, NEW_PACK,
                   "Wang et al. 2022 inventory (via NIST TN 2370 Sup1). Transport from factory not yet included.")

print("Building the second-life battery pack ...")
SECOND = [
    ("electricity for testing and repurposing (Rwanda grid)", RW_ELEC, 2.17, "kWh"),
    ("replacement cells (share of a new pack by mass)", NEW, 0.82 / NEW_PACK_MASS_KG, "item"),
    ("aluminium", "aluminium sheet", 0.11, "kg"),
    ("copper", "copper wire", 0.038, "kg"),
    ("polypropylene", "polypropylene", 0.35, "kg"),
]
SL_NAME = "LFP battery pack, 1 kWh, repurposed for second life"
SL = pack_process(SL_NAME, SECOND,
                  "Wang et al. 2022 repurposing inventory. Cut-off approach: first-life production not included. "
                  "Replacement cells modelled as 0.82/8.649 of a new pack by mass. Transport not yet included.")


# ------------------------------------------------------------- calculation
def impact_method() -> o.Ref:
    methods = client.get_descriptors(o.ImpactMethod)
    hits = [m for m in methods if m.name and "IPCC 2013" in m.name]
    if not hits:
        fail("no impact method with 'IPCC 2013' in its name. Import the openLCA LCIA methods first.")
    hits.sort(key=lambda m: ("100" not in m.name, m.name))
    print(f"Impact method: {hits[0].name}")
    return hits[0]


METHOD = impact_method()
# Link only the providers set explicitly above. ELCD datasets are already
# complete life cycle inventories, so nothing further should be linked.
# (With automatic linking, openLCA attached unrelated processes such as
# container glass to leftover flows and inflated the result.)
config = o.LinkingConfig(prefer_unit_processes=False, provider_linking=o.ProviderLinking.ONLY_DEFAULTS)


def gwp(process_ref: o.Ref):
    """Total impacts, plus the direct contribution of each process to GWP 100."""
    system = client.create_product_system(process_ref, config)
    setup = o.CalculationSetup(target=system, impact_method=METHOD, amount=1.0)
    result = client.calculate(setup)
    result.wait_until_ready()
    rows, contrib = [], []
    impacts = result.get_total_impacts()
    for iv in impacts:
        cat = iv.impact_category
        rows.append((cat.name, iv.amount, cat.ref_unit))
    target = [iv.impact_category for iv in impacts if "100" in iv.impact_category.name] \
        or [iv.impact_category for iv in impacts]
    for tv in result.get_impact_contributions_of(target[0]):
        if tv.amount:
            contrib.append((tv.tech_flow.provider.name, tv.amount))
    contrib.sort(key=lambda r: -abs(r[1]))
    result.dispose()
    return rows, contrib


print("Calculating ...")
new_rows, new_contrib = gwp(NEW)
sl_rows, sl_contrib = gwp(SL)


def gwp100(rows):
    pick = [r for r in rows if "100" in r[0]] or rows
    return pick[0]


cat, new_val, unit = gwp100(new_rows)
_, sl_val, _ = gwp100(sl_rows)

OUT.mkdir(parents=True, exist_ok=True)
with open(OUT / "gwp_results.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["system", "impact_category", "value", "unit"])
    for name, rows in ((NEW_NAME, new_rows), (SL_NAME, sl_rows)):
        for c, v, u in rows:
            w.writerow([name, c, f"{v:.4f}", u])

with open(OUT / "gwp_contributions.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["system", "process", "kg_co2e", "share_of_total"])
    for name, contrib in ((NEW_NAME, new_contrib), (SL_NAME, sl_contrib)):
        total = sum(v for _, v in contrib) or 1
        for proc_name, v in contrib:
            w.writerow([name, proc_name, f"{v:.4f}", f"{v / total:.3f}"])

# break-even second-life cycle life, same formula as the Plan sheet (row 23)
a = assumptions
cap_new = float(a["usable_capacity"]["new_battery"])
cyc_new = float(a["cycle_life"]["new_battery"])
dod_new = float(a["depth_of_discharge"]["new_battery"])
rte = float(a["round_trip_efficiency"]["new_battery"])
cap_sl = float(a["usable_capacity"]["second_life_battery"])
dod_sl = float(a["depth_of_discharge"]["second_life_battery"])
losses = (1 / rte - 1) * 1000 * grid
new_total = new_val * 1000 / (cap_new * cyc_new * dod_new) + losses
break_even = sl_val * 1000 / ((new_total - losses) * cap_sl * dod_sl)

print("\nRESULTS")
print(f"  {cat}")
print(f"  New pack:         {new_val:.2f} {unit} per kWh")
print(f"  Second-life pack: {sl_val:.2f} {unit} per kWh")
print(f"  Second life / new: {sl_val / new_val:.1%}")
print(f"  New battery, total per MWh delivered: {new_total:.1f} kg CO2-eq")
print(f"  Break-even second-life cycle life: {break_even:.0f} cycles")
print("\nBiggest contributors, new pack (kg CO2-eq per kWh):")
for proc_name, v in new_contrib[:10]:
    print(f"  {v:8.2f}  {proc_name[:90]}")
print("\nBiggest contributors, second-life pack (kg CO2-eq per kWh):")
for proc_name, v in sl_contrib[:8]:
    print(f"  {v:8.2f}  {proc_name[:90]}")
expected = USED_PROVIDERS | {NEW_NAME, SL_NAME}
unexpected = sorted({n for n, _ in new_contrib + sl_contrib if n not in expected})
if unexpected:
    print("\nWARNING: these processes were linked but were not chosen in the model:")
    for n in unexpected:
        print("  " + n)
else:
    print("\nCheck passed: every contributing process is one chosen in the model.")
print(f"\nSaved: {OUT / 'gwp_results.csv'} and gwp_contributions.csv")