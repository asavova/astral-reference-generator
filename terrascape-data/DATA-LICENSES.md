# Third-party data: sources, attribution and licences

This directory contains preparation code, not third-party scientific data yet. The terms below apply to generated subsets. Preserve the source metadata, attribution, licence links and change notices with any distributed data. These licences are independent of any repository software licence.

## Ellenberg (harmonised European vascular plant indicators)
Tichý, L. et al. (2022), Ellenberg-type indicator values for European vascular plant species, version 2.0, Zenodo. https://doi.org/10.5281/zenodo.7427088
Associated paper: Tichý, L. et al. (2023), Journal of Vegetation Science 34, e13168, https://doi.org/10.1111/jvs.13168.
Licence: Creative Commons Attribution 4.0 International (CC BY 4.0), https://creativecommons.org/licenses/by/4.0/legalcode.
Planned changes: extract harmonised sheet, convert to CSV; retain source values and missing values. Full creator list and source metadata are at the DOI.

## World Checklist of Vascular Plants (WCVP)
Primary source: Govaerts, R. (2026), The World Checklist of Vascular Plants (WCVP), Royal Botanic Gardens, Kew. Checklist dataset via GBIF, https://doi.org/10.15468/6h8ucr.
Licence for the GBIF edition: CC BY 4.0, https://creativecommons.org/licenses/by/4.0/legalcode.
Alternative: WCVP v16 (4 June 2026), Royal Botanic Gardens, Kew, https://doi.org/10.34885/egs6-cp24. Direct Kew edition: CC BY 3.0, https://creativecommons.org/licenses/by/3.0/legalcode.
Use only the terms of the actual downloaded archive; preserve its original citation, metadata, version and access date. Record the selected edition in the generated manifest.
Planned changes: filter taxa by matching Ellenberg names, retain linked accepted names and matching distribution records, export to CSV. Unmatched and ambiguous names require review.

## ERA5-Land hourly time-series data
Copernicus Climate Change Service (C3S), Climate Data Store, ERA5 Land hourly time-series data from 1950 to present. https://doi.org/10.24381/ee82e357
Source: https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land-timeseries
Licence: CC BY 4.0, https://creativecommons.org/licenses/by/4.0/legalcode.
Planned changes: subset five grid-point locations, selected variables, 2020–2024 UTC hourly timestamps; export to CSV. Record actual retrieval date and version. Retain official citation supplied by CDS.
Contains modified Copernicus Climate Change Service information (2020–2024 data; insert actual retrieval/production year if required by the source terms). Neither the European Commission nor ECMWF is responsible for any use of the Copernicus information or data contained here. No endorsement is implied.

## Limitations
Ellenberg indicators are ecological preference scores, not growth rates or physiological thresholds. WCVP is a taxonomic and distribution reference, not a garden suitability database. ERA5-Land is gridded reanalysis, not a garden weather station. Missing traits must not be presented as observed measurements.
