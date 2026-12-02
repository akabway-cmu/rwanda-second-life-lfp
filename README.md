# Second-life LFP batteries for solar storage in Rwanda

A life cycle assessment comparing new and second-life lithium iron phosphate (LFP) batteries for stationary solar storage in Rwanda.

## Question
Is it better for the climate to reuse retired electric motorcycle LFP batteries for solar storage in Rwanda than to buy new ones, measured per MWh of electricity delivered?

## First results (IPCC 2013 GWP 100a)
| | kg CO2-eq per kWh of battery |
|---|---|
| New LFP pack (production) | 44.45 |
| Second-life pack (repurposing) | 6.08 |

A repurposed pack (80% of original capacity) must last at least about **1,026 cycles** in second life to match a new battery per MWh delivered. This break-even value is calculated because no verified source gives the actual second-life cycle life. It will be estimated later with NREL BLAST-Lite.

Per MWh delivered, charging losses on the Rwanda grid (62.5 kg CO2-eq) are much larger than battery production (7.8 kg CO2-eq). When both batteries are equally efficient, these losses cancel and the break-even stays at about 1,026 cycles. But if a second-life pack is even 2 percentage points less efficient than a new one, grid-charged second life never breaks even, while solar-charged second life breaks even at about 1,200 cycles. The round-trip efficiency of retired packs is therefore the key unknown. See `results/sensitivity/`.

Graphite (12.9) and LFP cathode material (11.7) are the largest contributors to the new pack. See `results/openlca/gwp_contributions.csv`.

## Method
- Functional unit: 1 MWh of electricity delivered over the battery's life
- Tool: openLCA 2.7.1 with the ELCD 3.2 database
- Battery materials not in ELCD: Argonne R&D GREET 2 (2025 Rev1)
- Battery inventory: Wang et al. (2022), via NIST TN 2370
- Second life: cut-off approach (only repurposing is counted; first-life production belongs to the motorcycle use)
- GREET factors are entered in openLCA as kg CO2-eq of fossil CO2

Sources for every value are in `docs/data_sources.md` and `data/inventory/`.

## How to reproduce
1. Open openLCA with the ELCD 3.2 database (and the openLCA LCIA methods) active.
2. Start the IPC server: Tools > Developer tools > IPC Server, port 8080.
3. Run `pip install olca-ipc olca-schema`, then `python scripts/build_openlca_model.py`.

## Limitations
- Manufacturing electricity and process heat use EU-27 proxies, and GREET factors reflect mostly US production. Batteries made in China likely have higher emissions, so the new-battery impact is probably understated. This makes the result conservative for second life.
- The inventory is for an EV battery pack, used as a proxy for a stationary pack.
- Capacity is held constant over life, so energy delivered is overstated for both batteries.
- Transport (factory to Rwanda, Kampala to Kigali) is not yet included.
- Proxies: DEC and EMC use the GREET dimethyl carbonate factor; SBR binder uses ELCD polybutadiene.

## Next steps
- [ ] Solar-charged case (charging losses with a PV life cycle factor)
- [ ] Sensitivity: LFP hydrothermal route, grid factor range 2018-2024
- [ ] Transport for both packs
- [ ] Second-life degradation with NREL BLAST-Lite
- [ ] Inverter and BMS in the system boundary

## Author
Akabway Rurangwa