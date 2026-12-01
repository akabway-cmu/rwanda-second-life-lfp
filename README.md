# Second-life LFP batteries for solar storage in Rwanda

A life cycle assessment comparing new and second-life lithium iron phosphate (LFP) batteries for stationary solar storage in Rwanda.

## Question
Is it better for the climate to reuse retired electric motorcycle LFP batteries for solar storage in Rwanda than to buy new ones, measured per MWh of electricity delivered?

## Method
- Functional unit: 1 MWh of electricity delivered over the battery's life
- Tool: openLCA 2.7.1 with the ELCD 3.2 database
- Impact method: IPCC 2013 GWP 100a
- Battery inventory: Wang et al. (2022), cross-checked against Lai et al. (2024)

See `docs/data_sources.md` for full references.

## Repository structure
```
data/inventory/   bill of materials and repurposing inventory (CSV)
data/raw/         raw input data (not all shared, see below)
results/openlca/  openLCA exports and calculation results
results/figures/  charts
scripts/          Python scripts
docs/             data sources and notes
```

## Status
Work in progress.
- [x] Project set up and inventory data collected
- [ ] Assumptions filled and sourced
- [ ] Materials matched to ELCD processes
- [ ] New and second-life battery processes built in openLCA
- [ ] Global warming results per MWh delivered
- [ ] Cost comparison (levelized cost of storage)
- [ ] Degradation modelling with NREL BLAST-Lite
- [ ] Inverter and BMS added to the system boundary

## Data not shared
Operating data from the battery swap station used in the first-life analysis belongs to the operator and is not included in this repository.

## Author
Akabway Rurangwa
