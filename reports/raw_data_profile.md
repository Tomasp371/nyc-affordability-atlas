# Raw Data Profile — NYC True Affordability Heatmap

Generated: `2026-12-04T03:08:52.723009+00:00`  
Total raw files: **18** | Total disk footprint: **759.83 MB**

## Inventory Summary

| Dataset | Path | Rows / Features | Size (MB) |
|---|---|---:|---:|
| Census ACS 2024 5-Yr Table Shells (Data Dictionary) | `data/raw/census_acs2024_5yr/ACS20245YR_Table_Shells_filtered.txt` | 81 | 0.01 |
| Census ACS 2024 5-Yr B01003 (Total Population) | `data/raw/census_acs2024_5yr/acsdt5y2024-b01003_nyc_tracts.dat` | 2,327 | 0.07 |
| Census ACS 2024 5-Yr B08201 (Household Size by Vehicles Available) | `data/raw/census_acs2024_5yr/acsdt5y2024-b08201_nyc_tracts.dat` | 2,327 | 0.49 |
| Census ACS 2024 5-Yr B08301 (Means of Transportation to Work) | `data/raw/census_acs2024_5yr/acsdt5y2024-b08301_nyc_tracts.dat` | 2,327 | 0.35 |
| Census ACS 2024 5-Yr B08303 (Travel Time to Work) | `data/raw/census_acs2024_5yr/acsdt5y2024-b08303_nyc_tracts.dat` | 2,327 | 0.25 |
| Census ACS 2024 5-Yr B19013 (Median Household Income in the Past 12 Months) | `data/raw/census_acs2024_5yr/acsdt5y2024-b19013_nyc_tracts.dat` | 2,327 | 0.08 |
| Census ACS 2024 5-Yr B25003 (Tenure (Owner-Occupied vs Renter-Occupied Housing Units)) | `data/raw/census_acs2024_5yr/acsdt5y2024-b25003_nyc_tracts.dat` | 2,327 | 0.10 |
| Census ACS 2024 5-Yr B25064 (Median Gross Rent (Dollars)) | `data/raw/census_acs2024_5yr/acsdt5y2024-b25064_nyc_tracts.dat` | 2,327 | 0.07 |
| Census ACS 2024 5-Yr B25070 (Gross Rent as a Percentage of Household Income (Rent Burden)) | `data/raw/census_acs2024_5yr/acsdt5y2024-b25070_nyc_tracts.dat` | 2,327 | 0.22 |
| MTA Subway Stations | `data/raw/mta_subway_stations.csv` | 496 | 0.07 |
| NYC 2020 Census Tracts (CSV Crosswalk) | `data/raw/nyc_2020_census_tracts.csv` | 2,325 | 7.09 |
| NYC 2020 Census Tracts (GeoJSON) | `data/raw/nyc_2020_census_tracts.geojson` | 2,325 | 7.76 |
| NYC 2020 Neighborhood Tabulation Areas (NTAs) | `data/raw/nyc_2020_ntas.geojson` | 262 | 4.59 |
| NYC DOHMH Restaurant Inspection Results | `data/raw/nyc_dohmh_restaurant_inspections.csv` | 294,597 | 144.59 |
| NYC HPD Housing Maintenance Code Violations (2026 YTD) | `data/raw/nyc_hpd_violations_2026_ytd.csv` | 888,193 | 570.74 |
| NYC Parks Properties | `data/raw/nyc_parks_properties.geojson` | 2,061 | 7.94 |
| NYS Liquor Authority Active Licenses (Statewide Raw) | `data/raw/nys_liquor_active_licenses.csv` | 58,296 | 12.21 |
| NYS Retail Food Stores (Statewide Raw) | `data/raw/nys_retail_food_stores.csv` | 23,664 | 3.21 |

## Empirical Messiness & Schema Findings

### 1. NYC 2020 Neighborhood Tabulation Areas (`data/raw/nyc_2020_ntas.geojson`)
- **Total polygons:** 262
- **By `boroname`:** {'Queens': 82, 'Brooklyn': 69, 'Bronx': 50, 'Manhattan': 38, 'Staten Island': 23}
- **By `ntatype`:** {'0': 197, '9': 40, '7': 14, '6': 8, '8': 2, '5': 1} (`0` = residential neighborhood; non-`0` = parks, airports, cemeteries, Rikers, etc.)
- **Sample non-residential polygons to flag/separate:** BK0261 (Brooklyn Navy Yard, ntatype=6), BK0471 (The Evergreens Cemetery, ntatype=7), BK0571 (Highland Park-Cypress Hills Cemeteries (South), ntatype=7), BK0771 (Green-Wood Cemetery, ntatype=7), BK0891 (Lincoln Terrace Park, ntatype=9), BK1061 (Fort Hamilton, ntatype=6)

### 2. NYC 2020 Census Tracts Crosswalk (`data/raw/nyc_2020_census_tracts.csv` & `.geojson`)
- **Total tracts:** 2,325 | **Unique `geoid`:** 2,325 | **Unique `nta2020`:** 262
- **Missing `nta2020`:** 0
- **Key columns:** `the_geom, ctlabel, borocode, boroname, ct2020, boroct2020, cdeligibil, ntaname, nta2020, cdta2020, cdtaname, geoid`
- **Join quirk:** NYC Open Data uses 11-digit `geoid` (e.g., `36061000100`), whereas Census ACS `.dat` files use 20-char `GEO_ID` (`1400000US36061000100`). Strip the `1400000US` prefix to join.

### 3. US Census 2024 ACS 5-Year Tables (`data/raw/census_acs2024_5yr/*.dat`)
- **`acsdt5y2024-b01003_nyc_tracts.dat`:** 2,327 tracts, 3 cols | Estimate sentinel cells: 0 | Blank estimate cells: 0 | Tract mismatch vs NYC GeoJSON: +2 extra / -0 missing
- **`acsdt5y2024-b08201_nyc_tracts.dat`:** 2,327 tracts, 61 cols | Estimate sentinel cells: 0 | Blank estimate cells: 0 | Tract mismatch vs NYC GeoJSON: +2 extra / -0 missing
- **`acsdt5y2024-b08301_nyc_tracts.dat`:** 2,327 tracts, 43 cols | Estimate sentinel cells: 0 | Blank estimate cells: 0 | Tract mismatch vs NYC GeoJSON: +2 extra / -0 missing
- **`acsdt5y2024-b08303_nyc_tracts.dat`:** 2,327 tracts, 27 cols | Estimate sentinel cells: 0 | Blank estimate cells: 0 | Tract mismatch vs NYC GeoJSON: +2 extra / -0 missing
- **`acsdt5y2024-b19013_nyc_tracts.dat`:** 2,327 tracts, 3 cols | Estimate sentinel cells: {'-666666666': 128} | Blank estimate cells: 0 | Tract mismatch vs NYC GeoJSON: +2 extra / -0 missing
- **`acsdt5y2024-b25003_nyc_tracts.dat`:** 2,327 tracts, 7 cols | Estimate sentinel cells: 0 | Blank estimate cells: 0 | Tract mismatch vs NYC GeoJSON: +2 extra / -0 missing
- **`acsdt5y2024-b25064_nyc_tracts.dat`:** 2,327 tracts, 3 cols | Estimate sentinel cells: {'-666666666': 142} | Blank estimate cells: 0 | Tract mismatch vs NYC GeoJSON: +2 extra / -0 missing
- **`acsdt5y2024-b25070_nyc_tracts.dat`:** 2,327 tracts, 23 cols | Estimate sentinel cells: 0 | Blank estimate cells: 0 | Tract mismatch vs NYC GeoJSON: +2 extra / -0 missing
- **Metadata dictionary:** `data/raw/census_acs2024_5yr/ACS20245YR_Table_Shells_filtered.txt` maps every `_E###` / `_M###` column to its official Census label.

### 4. MTA Subway Stations (`data/raw/mta_subway_stations.csv`)
- **Total station rows:** 496 | **Unique `Complex ID`:** 445 (multi-line complexes appear on multiple rows!)
- **Borough codes (non-standard):** {'Bk': 169, 'M': 153, 'Q': 83, 'Bx': 70, 'SI': 21}
- **Missing lat/lon:** 0 | **ADA values:** {'0': 322, '1': 166, '2': 8}
- **Columns:** `GTFS Stop ID, Station ID, Complex ID, Division, Line, Stop Name, Borough, CBD, Daytime Routes, Structure, GTFS Latitude, GTFS Longitude, North Direction Label, South Direction Label, ADA, ADA Northbound, ADA Southbound, ADA Notes, Georeference`

### 5. NYS Retail Food Stores (`data/raw/nys_retail_food_stores.csv`)
- **Statewide rows:** 23,664 | **NYC 5-county rows:** 11,159 (47.2%)
- **NYC County breakdown:** {'KINGS': 4087, 'QUEENS': 2489, 'BRONX': 2195, 'NEW YORK': 1876, 'RICHMOND': 512}
- **NYC rows with `Square Footage` missing or 0:** 2,710 (24.3%)
- **NYC rows with missing/unparseable `Georeference`:** 227 (2.0%)
- **Top `Establishment Type` codes (NYC):** {'A,C': 8973, 'A': 1614, 'A,B,C': 258, 'A,B,C,H': 56, 'A,C,H': 55, 'A,C,K': 31}
- **Top raw `DBA Name` strings (NYC):** [('KEY FOOD', 38), ('C TOWN', 29), ('FINE FARE SUPERMARKET', 28), ('IDEAL FOOD BASKET', 23), ('BRAVO SUPERMARKET', 20), ('FOOD BAZAAR', 20), ('C TOWN SUPERMARKET', 18), ('FINE FARE', 16)]
- **Columns:** `County, License Number, Operation Type, Establishment Type, Entity Name, DBA Name, Street Number, Street Name, Address Line 2, Address Line 3, City, State, Zip Code, Square Footage, Georeference`

### 6. NYC DOHMH Restaurant Inspection Results (`data/raw/nyc_dohmh_restaurant_inspections.csv`)
- **Total rows:** 294,597 | **Unique restaurants (`CAMIS`):** 31,509 (**9.3x row duplication** from 1-row-per-violation grain!)
- **Placeholder `01/01/1900` inspection dates (never-inspected records):** 4,147
- **Missing or `(0, 0)` coordinates:** 4,622 (1.6%)
- **Missing `GRADE`:** 150,116 (51.0%)
- **`BORO` values (note `'0'` / blanks):** {'Manhattan': 109098, 'Brooklyn': 74170, 'Queens': 74149, 'Bronx': 27587, 'Staten Island': 9315, '0': 278}
- **Distinct `CUISINE DESCRIPTION` values:** 91 | Top 5: [('American', 43460), ('Chinese', 28431), ('Coffee/Tea', 21404), ('Pizza', 16889), ('Latin American', 15497)]
- **Columns:** `CAMIS, DBA, BORO, BUILDING, STREET, ZIPCODE, PHONE, CUISINE DESCRIPTION, INSPECTION DATE, ACTION, VIOLATION CODE, VIOLATION DESCRIPTION, CRITICAL FLAG, SCORE, GRADE, GRADE DATE, RECORD DATE, INSPECTION TYPE, Latitude, Longitude, Community Board, Council District, Census Tract, BIN, BBL, NTA, Location`

### 7. NYS Liquor Authority Active Licenses (`data/raw/nys_liquor_active_licenses.csv`)
- **Statewide rows:** 58,296 | **NYC 5-county rows (`Premises County`):** 24,674
- **NYC rows missing `Georeference`:** 382 (1.5%)
- **Top license types (`Type` in NYC):** [('1', 23724), ('2', 950)]
- **Columns:** `License Permit ID, Premises County, Type, Class, Description, LegalName, DBA, Actual Address Of Premises, Additional Address Information, City, State Name, Zip Code, Original Issue Date, Last Issue Date, Effective Date, Expiration Date, Parent License ID, Legacy Serial Number, AKA Address, Georeference`

### 8. NYC Parks Properties (`data/raw/nyc_parks_properties.geojson`)
- **Total park polygons:** 2,061
- **`borough` codes (single-letter DPR codes):** {'B': 628, 'Q': 478, 'X': 399, 'M': 396, 'R': 160}
- **Missing or `<= 0` `acres`:** 0
- **Top `typecategory` values (note triangles/strips/cemeteries vs real parks):** [('Triangle/Plaza', 356), ('Garden', 351), ('Neighborhood Park', 295), ('Jointly Operated Playground', 260), ('Playground', 250), ('Community Park', 113), ('Nature Area', 89), ('Recreational Field/Courts', 75)]

### 9. NYC HPD Housing Maintenance Code Violations — 2026 YTD (`data/raw/nyc_hpd_violations_2026_ytd.csv`)
- **Total rows:** 888,193 | **Unique `violationid`:** 888,193 | **Exact duplicate IDs:** 0
- **Inspection date span:** `2026-01-01` to `2026-12-02` (covers winter heating season + summer)
- **`violationstatus`:** {'Open': 551298, 'Close': 336895}
- **`class` (A=Non-Hazardous, B=Hazardous, C=Immediately Hazardous, I=Info Order):** {'B': 357973, 'C': 250488, 'A': 213712, 'I': 66020}
- **`boro`:** {'BROOKLYN': 301231, 'BRONX': 300028, 'MANHATTAN': 149351, 'QUEENS': 118166, 'STATEN ISLAND': 19417}
- **Missing `latitude`/`longitude`:** 128 (0.0%) | **Missing `nta`:** 128 (0.0%) | **Missing `bbl`:** 828 (0.1%)
- **Warning on HPD `nta` column:** HPD's built-in `nta` text field often uses **2010 NTA names** rather than 2020 NTA codes (`nta2020`)! Always verify and prefer spatial join (`latitude`/`longitude` -> 2020 NTA polygons) or Census Tract crosswalk.
- **Columns:** `violationid, buildingid, registrationid, boroid, boro, housenumber, lowhousenumber, highhousenumber, streetname, streetcode, zip, apartment, story, block, lot, class, inspectiondate, approveddate, originalcertifybydate, originalcorrectbydate, newcertifybydate, newcorrectbydate, certifieddate, ordernumber, novid, novdescription, novissueddate, currentstatusid, currentstatus, currentstatusdate, novtype, violationstatus, rentimpairing, latitude, longitude, communityboard, councildistrict, censustract, bin, bbl, nta`
