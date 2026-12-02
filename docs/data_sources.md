# Data sources

## Battery inventory
- Wang et al. (2022), Journal of Environmental Management. Bill of materials and energy use for a 1 kWh LFP pack, and the inventory for repurposing a used pack. DOI: 10.1016/j.jenvman.2022.115083
- Lai et al. (2024), Science of the Total Environment. Used as a cross-check, especially for manufacturing electricity (60.8 kWh per kWh against 15.54 kWh in Wang et al.). DOI: 10.1016/j.scitotenv.2024.175123
- NIST Technical Note 2370 and its supplement, which compile published LFP inventories. Supplement DOI: 10.6028/NIST.TN.2370sup1 (not stored in this repository)

## Background data and method
- ELCD 3.2 database, openLCA Nexus (free)
- openLCA LCIA Methods 2.8.2, IPCC 2013 GWP 100a
- openLCA 2.7.1

## Planned (not yet used)
- NREL BLAST-Lite, for battery degradation in first and second life
- NASA POWER hourly temperature (T2M) for Kampala and Kigali
- Rwanda grid emission factor: IFI Harmonized Grid Factors v2.0 (UNFCCC), CDM standardized baseline ASB0017, IEA

All values in `data/inventory` are marked "to verify against paper" until they have been checked against the original publications.

## Notes on the inventory
- The listed components add up to 8.649 kg. Wang et al. state a pack mass of 8.73 kg. The source does not explain the 0.08 kg difference.
- NIST TN 2370 labels the binder as "Polyvinylidene chloride (PVDF)". PVDF is polyvinylidene fluoride, so the fluoride form is used here.
- The new-battery inventory is for an EV power battery pack (it includes a cooling pipe). It is used as a proxy for a new stationary pack.


## GREET emission factors
- Argonne National Laboratory, R&D GREET 2 (Vehicle-Cycle Model), 2025 Rev1, released May 2026. https://greet.anl.gov
- Values are GHGs in grams per short ton (907.185 kg), converted to kg CO2-eq per kg. Sheet and cell for each value are in data/inventory/greet_emission_factors.csv.
- Licence: Creative Commons Attribution-NonCommercial 4.0 (modified), see https://greet.anl.gov/copyright
- GREET uses its default production assumptions, mostly US. Battery production in China likely has higher emissions, so these factors may understate the impact of a new battery.


## Solar PV life cycle emissions (sensitivity)
- IPCC (2014), Climate Change 2014: Mitigation of Climate Change, WGIII AR5, Annex III, Table A.III.2. Rooftop solar PV: 26 / 41 / 60 g CO2-eq per kWh (min / median / max).