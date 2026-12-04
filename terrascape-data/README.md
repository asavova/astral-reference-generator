# TerraScape offline data preparation

Preparation tools only: the actual scientific data are not bundled yet. Use an internet-enabled machine to retrieve the source archives, then transfer the generated data directory, regions.json and DATA-LICENSES.md to the offline simulator.

## Coverage
Hourly UTC weather, 2020-01-01 through 2024-12-31 inclusive, for Sofia, Lisbon, Amsterdam, Helsinki and Innsbruck (43,848 hours per location; 219,240 total). The plant slice is the harmonised European Ellenberg table plus matching WCVP taxa and distribution records. These are regional grid-point climate records, not garden-level observations.

## Preparation
Requires Python 3.11+. Run `python -m pip install -r requirements.txt`.

1. Download Ellenberg v2 from https://zenodo.org/records/7427088 to raw/ellenberg.xlsx.
2. Download the WCVP Darwin Core Archive with its distribution extension via https://www.gbif.org/dataset/f382f0ce-323a-4091-bb9f-add557f3a9a2/download to raw/wcvp.zip. Retain its original metadata. If using the direct Kew v16 archive instead, select --wcvp-source kew-v16; verify archive format and licence before extracting.
3. Accept the ERA5-Land dataset terms and configure the CDS API on the online machine: https://cds.climate.copernicus.eu/how-to-api. Run `python prepare.py download-weather`. If the service schema has changed, export CSV manually for the five coordinates and dates in regions.json from https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land-timeseries to raw/weather/<location>.csv. Keep source units and UTC. Select temperature, dewpoint, precipitation, surface solar radiation, 10m U/V wind, surface pressure, upper-layer soil water and snow depth. Confirm accumulation conventions before aggregation.
4. Run `python prepare.py bundle --ellenberg raw/ellenberg.xlsx` to list workbook sheets. Identify the harmonised European sheet, header row and scientific-name column. Then run:

```sh
python prepare.py bundle --ellenberg raw/ellenberg.xlsx --sheet "EXACT SHEET NAME" --header 1 --name-column "EXACT NAME COLUMN" --wcvp raw/wcvp.zip
```

Append --wcvp-source kew-v16 only if that is the archive used. Review extracted name matches, source metadata, missing values, variables and units. Do not treat name matching as fully verified taxonomic reconciliation. The script checks hourly coverage, not scientific accuracy.

## Output
data/plants/ellenberg.csv, wcvp_taxa.csv, wcvp_distribution.csv, original WCVP metadata; data/weather/<location>.csv; data/manifest.json. Keep DATA-LICENSES.md alongside the output. Record actual download dates, version, source archive checksums and any changes before redistribution. No raw archives or credentials should be committed.

The original provider downloads and schemas have not been tested end-to-end. No real data are supplied by this preparation package. The FAO-56 soil water balance implementation and validation are separate simulation tasks.
