# NYC census tract audit

The map contains all 2,325 official 2020 city tract polygons
across 262 NTAs. The parent code and tract label come directly from the NYC boundary file.
Each tract uses its own source records. The city crosswalk excludes the two ACS water tract GEOIDs 36047990100 and
36081990100. Both have zero land area, housing units and population in the [Census tract reference](https://tigerweb.geo.census.gov/tigerwebmain/Files/acs24/tigerweb_acs24_tract_2020_tab20_ny.html). The [CSV](../data/processed/nyc_tract_affordability.csv) and
[GeoJSON](../data/processed/nyc_tract_affordability.geojson) share the 11-digit GEOID key.

## Check a source row

Use the [manifest](../data/raw/manifest.json) to locate the frozen source and its SHA-256 digest.
For an ACS row, prepend 1400000US to the tract GEOID. Read B25064_E001 and B25064_M001 for rent or B19013_E001 and
B19013_M001 for household income. They are direct ACS 2020–2024 tract estimates. Rent covers renter-occupied units paying cash rent.
Median household income includes owners. The 90% margin measures sampling uncertainty. Survey rent describes occupied homes during the survey period.

| Field | Point estimate and MOE | Lower bound only | Unavailable |
|---|---:|---:|---:|
| Rent | 2,091 | 94 | 140 |
| Income | 2,186 | 13 | 126 |

In this extract, rent code 3501 paired with MOE −333333333 means $3,500 or more. Income code 250001 with the
same MOE means $250,000 or more. Columns ending in _lower_bound store these thresholds, and the point estimate and MOE are blank.
The missing pair −666666666 and −222222222 also stays blank. A numeric estimate with MOE exceeding half the estimate is
flagged as a wide margin in the tract popup. This is an atlas display convention. See the Census Bureau's
[2024 jam values](https://www2.census.gov/programs-surveys/acs/tech_docs/jam_values/2024_Jam_Values.xlsx) and
[2020–2024 accuracy documentation](https://www2.census.gov/programs-surveys/acs/tech_docs/accuracy/MultiyearACSAccuracyofData2024.pdf).
The existing neighborhood approximations use weighted tract medians, including the numeric codes at the open-ended thresholds.
Neighborhoods containing them can understate the average of tract medians.

### Reconciliation example · Midtown South–Flatiron–Union Square

| 11-digit GEOID | Tract | Monthly gross rent | Published 90% MOE |
|---|---|---:|---:|
| 36061005200 | 52 | $3,500 | ±$781 |
| 36061005400 | 54 | $3,059 | ±$699 |
| 36061005600 | 56 | $2,657 | ±$1,482 |
| 36061005800 | 58 | $3,500+ | Unavailable |
| 36061007400 | 74 | $3,500+ | Unavailable |
| 36061007600 | 76 | $3,304 | ±$249 |
| 36061009500 | 95 | $3,500+ | Unavailable |
| 36061010100 | 101 | $3,500+ | Unavailable |

## Budget and uncertainty

The slider applies one annual gross income everywhere. Monthly ceiling = annual income × selected percentage / 1,200.
The tract view compares the ceiling with rent ± its published MOE (floored at $0), adding the tract transport scenario to
both endpoints when selected. If the entire interval fits, the tract is within. If the lower endpoint exceeds the ceiling,
it is above. If the interval crosses the ceiling, either result is plausible. A lower-bound rent can establish an above-ceiling
result. Otherwise its upper end is unknown. Missing rent or a missing required transport denominator produces an unavailable
comparison. These categories use rent sampling error only. The modeled transport term has no published household-cost margin.

Transport uses the project's $700 × share of households with a vehicle (B08201) + $132 × share of workers commuting by
public transit (B08301). B25070 supplies 30%+ rent-burden counts, with Not computed excluded from the denominator. B25003
supplies renter-occupied units. Census counts and derived rates are survey estimates. Small denominators can yield
large or unstable rates. The tract layer publishes individual measures and retains the five-pillar ranking at neighborhood scale.

## Location-based measures

| Inventory | Before tract join | Inside a tract | Outside or unusable |
|---|---:|---:|---:|
| full_supermarkets | 1,322 | 1,230 | 92 |
| restaurants | 31,509 | 30,693 | 816 |
| on_premises_licenses | 12,216 | 12,066 | 150 |
| hpd_open_class_c_2026 | 131,821 | 131,802 | 19 |

Stores use the existing full-service classifier. Restaurants count one CAMIS each. Social venues count qualifying primary
license IDs. HPD counts open Class C events in the January 1–December 2, 2026 snapshot and divides by B25003 renters for the
per-1,000 rate. All point-in-polygon assignments use original full-resolution tract boundaries and EPSG:2263. A zero count
means zero matched inventory records. It cannot establish absence of unregistered or unmapped activity.

Nearby supermarket counts use mapped full-service stores within 1,320 feet of any part of the tract. Subway access uses
deduplicated station complexes within 2,640 feet of any part. Parks use the same usable-property categories as the
[neighborhood audit](data_quality_audit.md), unioning clipped geometries inside each tract and its 1,320-foot buffer.
Straight-line proximity can cross water or barriers and is non-additive across tracts. Web geometry is simplified only after all joins.
The frozen inputs contain no individual apartment rents, current asking prices or measured grocery basket prices.
