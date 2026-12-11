# NYC affordability | Data quality audit

## What changes when rent is only one part of affordability?

Downtown Brooklyn-DUMBO-Boerum Hill places first out of 197 eligible neighborhoods at 73.7/100. Its estimated monthly gross rent is $3,092, rank 188 on rent alone. Its transport and leisure scores are 86.1 and 81.0. The least expensive rent estimate is $889 in Spring Creek-Starrett City, which places 31 on the composite. The score compares conditions for existing residents across five dimensions. A household looking for a lease may face different prices.

## Why expensive Manhattan neighborhoods can rank highly

21 of Manhattan’s 32 eligible neighborhoods are in the highest fifth of composite scores. 16 of those are also in the highest fifth for monthly rent. Across Manhattan NTAs the average score exceeds the average across all ranked NYC NTAs by 12.0 points. The transport pillar accounts for 7.0 points of that gap under the specified weights. Each neighborhood counts once in this comparison.

Rent in dollars carries one third of the 40% housing weight, or 13⅓% of the full index. A high neighborhood median income can improve the rent-to-income component. In Midtown South-Flatiron-Union Square, estimated monthly rent is $3,302 and median income across all households is $186,086. Their annualized ratio is 21.3%. Among renter households with a computed burden, 43.4% spend at least 30% of their own income on rent. A household shopping for a new lease at a fixed income faces a different question. The atlas’s Median rent paid layer shows the estimated dollars existing tenants paid during the ACS period.

## Household income explorer

Every eligible neighborhood receives the same user-selected annual gross household income. Monthly gross income equals annual income divided by 12. The map divides estimated monthly gross rent paid, plus modeled transport when selected, by this monthly income. The remainder is gross monthly income minus the selected costs. Taxes, food and other bills are still payable from it. Income shares above 100% and negative remainders are retained.

The default scenario starts at $75,000 with a user-adjustable 40% spending ceiling. The budget map uses fixed cut points of 20%, 30%, 40% and 50% so a change in income can change the color of a neighborhood. The ceiling counts neighborhoods whose unrounded share is at or below the chosen percentage. Users can highlight them across the seven original layers, including groceries, parks and housing quality. Rankings by budget share order neighborhoods by the selected monthly costs. A common income changes the shares and which areas meet the ceiling, while the order for a given cost basis stays the same.

## Source reconciliation

The change column gives the count and share of starting records removed from the stated analytical grain. A raw file can still contain valid observations that sit outside the analysis population. All 18 source files and their checksums are listed in the [input manifest](../data/raw/manifest.json). The [raw profile](raw_data_profile.md) documents their schemas and snapshot dates.

| Source | Before | After | Change | Grain and reconciliation |
| --- | --- | --- | --- | --- |
| 2020 NTAs | 262 | 197 | 65 (24.81%) | Ranked neighborhoods. All 262 geometries retained. Residential flag comes from type 0. |
| 2020 tracts | 2,325 | 2,325 | 0 (0.00%) | City tract keys. CSV and GeoJSON have identical GEOID-to-NTA assignments. Each tract contributes once. |
| 2024 ACS 5-year | 2,327 | 2,325 | 2 (0.09%) | Tracts per table, eight tables. 128 income and 142 rent estimate cells cleared (5.50% and 6.10% of tracts). |
| MTA stations | 496 | 445 | 51 (10.28%) | Station rows to unique complexes. 445 of 445 complex coordinates lie inside an NTA. |
| NYS retail food | 23,664 | 10,928 | 12,736 (53.82%) | Statewide licenses to mapped NYC stores. 11,159 NYC rows. 227 invalid coordinates and 4 additional points outside polygons. |
| DOHMH inspections | 294,597 | 31,509 | 263,088 (89.30%) | Violation rows to distinct CAMIS. 30,693 mapped (97.41% of establishments). |
| NYS active liquor licenses | 58,296 | 12,066 | 46,230 (79.30%) | Statewide permits to mapped primary social licenses. 24,674 NYC rows, 12,216 qualifying rows, 12,216 distinct primary permits. |
| NYC Parks properties | 2,061 | 1,483 | 578 (28.04%) | Properties in recreational classes. Intersected and dissolved overlaps before measuring acreage. |
| HPD violations | 888,193 | 888,065 | 128 (0.01%) | Violation events with 2020 NTA assignment. 128 unusable coordinates. Matched 99.99% of all events. |

## Housing and geography

The unit of analysis is the 2020 NTA. The ACS tables cover 2020–2024. Every selected estimate is looked up by its official table, indentation and label in the supplied shells. The prefix 1400000US is stripped before matching 11-digit tract IDs. Extra ACS tracts 36047990100, 36081990100 lack city crosswalk entries and contribute to no neighborhood. All city tract keys matched.

Estimate cells at or below −222,222,222 become missing before aggregation. Counts are summed. The NTA income estimate averages valid tract median incomes weighted by occupied homes. Gross rent uses valid tract medians weighted by renter-occupied units. Each calculation drops a missing tract's weight from its own denominator. These are approximations of neighborhood medians. Ratio of annualized rent to median income compares two neighborhood statistics. The separate burden measures count renter households in the 30%+ and 50%+ brackets and exclude the “Not computed” category from their denominator. Sampling margins of error are outside this descriptive index.

Point locations use strict containment in full-resolution polygons. Geometries, areas, distances and buffers use EPSG:2263 in US survey feet. Only the web export is simplified and reprojected to EPSG:4326. A zero count means no qualifying records mapped inside the polygon. Undefined rates retain a null when their denominator is zero.

## Transport and subway access

One coordinate per MTA complex is the median component latitude and longitude. Daytime routes are unioned. Separate flags preserve a fully accessible or partially accessible component. Borough codes expand to full names. The access count includes complexes within 2,640 feet of any part of an NTA, including stations across a street boundary. Nearest-complex distance is measured from the polygon. These measures describe geographic proximity and can overstate access in a large NTA.

The monthly transport scenario is **$700 × share of households with a vehicle + $132 × share of workers commuting by transit**. Shares enter as fractions from zero to one. The first term assumes one car per vehicle-owning household, with illustrative monthly allocations of $300 insurance, $140 fuel, $100 maintenance and $160 parking/tolls. The second allows one representative worker per household and a fixed transit budget drawn from the handoff. Walking, cycling and working from home add zero transit fare. A car-owning household can still use transit. These scenario amounts estimate relative cost under common assumptions. Household composition, financing, purchase costs and actual fare choices can change a household's bill.

The vehicle share uses all households. Mode shares use all workers age 16 and over. The commute-time estimate excludes workers at home and weights the published 12 travel brackets by representative minutes of 2, 7, 12, 17, 22, 27, 32, 37, 42, 52, 74.5 and 105. The last bracket is open-ended.

## Grocery access and price-tier assumptions

Counties map to the five boroughs. Blank, malformed and out-of-envelope coordinates receive no ZIP-centroid fallback. A ZIP can span several NTAs. Of 11,159 NYC licenses, 2,710 (24.29%) have unknown floor area. The common establishment-type codes among those records are A,C (2,268), A (423), A,B,C (6). These broad license codes cannot reliably distinguish a deli from a supermarket. 1,486 unknown-size records have insufficient name evidence for either format.

The classifier standardizes case, punctuation, store numbers and corporate or supermarket suffixes. It checks whole-name aliases and bounded grocery suffix rules, then applies RapidFuzz whole-name similarity of at least 92 with an identical first two letters. The interim store table retains the original and normalized names, chain, rule, match score, floor-area flags, location and tier for every NYC license. Match counts are unmatched 10,518, exact 584, rule 48, fuzzy 9.

| Assumed tier | Chain assignment |
| --- | --- |
| Budget | Aldi, Lidl, Trader Joe's, Food Bazaar, Western Beef, Target, Costco, BJ's, ShopRite, Stop & Shop, Fine Fare, C-Town, Key Food, Bravo, Compare Foods, Foodtown, Ideal Food Basket, Met Food, Associated, Pioneer, H Mart, 99 Ranch, Jmart, Hong Kong Supermarket |
| Premium | Whole Foods, Wegmans, Citarella, Eataly, Morton Williams, Gristedes, D'Agostino, Westside Market, Fairway, Gourmet Garage, Brooklyn Fare, Butterfield Market, Dean & DeLuca, Erewhon |
| Mid Tier | The Fresh Market, The Food Emporium |

A verified chain qualifies as full service. Other outlets qualify at 5,000 square feet or more unless the name indicates a convenience store, deli, smoke shop or pharmacy. Remaining stores under 2,500 square feet or with those format cues enter the bodega count. Other sizes and unknowns can remain unclassified. Tier shares use all full supermarkets as denominator, including independents with unknown tiers. The budget and premium shares can sum to less than 100%. A chain's assigned tier is a price proxy. The inventory contains no observed basket prices, and the classification does not infer price from a store's language or cuisine.

**Fuzzy assignments observed in this snapshot**

| Normalized DBA | Assigned chain | Similarity / 100 |
| --- | --- | --- |
| FINEFARE | Fine Fare | 94.1 |
| KEYFOOD | Key Food | 93.3 |
| SUPER FOOD TOWN | Foodtown | 96.6 |
| WHOLE FOOD MARKET | Whole Foods | 97.1 |
| WHOLEFOODSMARKET | Whole Foods | 94.1 |

## Dining, social venues and parks

Inspection rows would inflate the establishment count by 9.35×. The latest valid inspection date is selected per CAMIS. For same-day ties the rules prefer a letter grade, a later grade date, a recorded score and valid coordinates. 4,147 placeholder dates (01/01/1900) become missing, leaving 4,147 establishments with no valid inspection. They remain in the inventory. The latest selected visit has an A, B or C for 19,936 establishments. Only that graded group enters the A-share denominator. An ungraded latest visit keeps its missing grade. The borough field is unknown for 278 source rows and 101 selected establishments. Coordinates govern geographic membership. Cuisine diversity is Shannon entropy in natural-log units across known, whitespace-normalized cuisines within each NTA. Restaurants and social licenses per 1,000 residents can be especially high in employment and visitor districts.

The on-premises proxy counts primary licenses for fixed social venues. Classes admitted are 0111 (Restaurant), 0138 (Food & Beverage Business), 0186 (Outdoor Athletic Fields and Stadiums), 0240 (Restaurant), 0243 (Hotel), 0246 (Catering Establishment), 0249 (Club), 0267 (Food & Beverage Business), 0270 (Legitimate Theatre), 0272 (Winter Legitimate Theatre), 0340 (Restaurant), 0343 (Hotel), 0346 (Catering Establishment), 0349 (Club), 0370 (Food & Beverage Business), 0372 (Winter Food & Beverage Business), 0373 (Legitimate theatre), 0376 (Concert Hall), 0388 (Night Club), 0391 (Golf Venue), 0409 (Athletic/Sporting Event/Expositions/Large Gathering Venue), 0415 (Bottle Club), 0416 (Restaurant Brewer), 0417 (Cabaret), 0425 (For-profit Club). Off-premises, transport, temporary and additional-bar permits are excluded. Each remaining permit ID counts once. Across all NYC permits 406 have missing, malformed or out-of-envelope coordinates, including 150 qualifying rows. A license can represent a restaurant, hotel or entertainment venue, so this measure extends beyond standalone bars.

Included park categories are Community Park, Flagship Park, Garden, Historic House Park, Jointly Operated Playground, Nature Area, Neighborhood Park, Playground, Recreational Field/Courts, Waterfront Facility. Excluded categories are Buildings/Institutions, Cemetery, Lot, Mall, Managed Sites, Operations, Parkway, Strip, Triangle/Plaza, Undeveloped. The pipeline repairs park geometries, clips them to each NTA boundary and to its 1,320-foot buffer, and unions overlaps in each footprint. One acre is 43,560 square feet. For example, Upper West Side (Central) has 88.9 acres inside its boundary and 422.4 within the expanded footprint. Park Slope has 6.1 and 166.4 respectively. This credits neighborhoods bordering the separate Central Park and Prospect Park NTAs. The per-capita metric uses buffered acreage. Adjacent neighborhoods can share access to the same park, so these buffered totals are non-additive. Straight-line buffers omit entrance locations and barriers.

## Housing quality

HPD inspections span 2026-01-01 through 2026-12-02. Each violation ID counts once. Status is the value in the frozen December snapshot. Of 551,298 open records, 131,821 are Class C. Spatial matching assigns 131,802 open Class C records to 2020 NTAs. Legacy NTA text is ignored. Distinct affected buildings use HPD building IDs. The quality pillar compares open immediately hazardous Class C violations and open rent-impairing violations per 1,000 ACS renter-occupied homes. This measures recorded enforcement burden. Reporting, inspections and the number of violations per building affect the rate.

## Index construction

Eligibility requires residential type 0, at least 1,000 residents and positive non-missing rent and income. **197 neighborhoods qualify**. 0 residential NTAs are excluded and 65 non-residential areas are shown in gray. Non-residential NTAs receive no ranks or scores.

Within eligible neighborhoods each input receives 100 × (average rank − 1) / (number of observed values − 1), oriented so larger scores are better. Inputs have equal weight within each pillar. Housing (40%) rewards lower rent, rent-to-income and 30%+ burden. Transport (20%) rewards lower modeled spend, more nearby subway complexes and shorter commutes. Grocery (15%) rewards more supermarkets per resident, fewer bodegas per supermarket and greater budget share. With zero supermarkets the ratio receives the least favorable ordering and budget presence is zero for scoring. Raw shares stay undefined. Leisure (10%) rewards restaurant density, cuisine entropy, on-premises license density and buffered park access. Housing quality (15%) rewards lower open Class C and rent-impairing rates. The composite is their weighted sum. Pillar weights and assumed prices express analytical choices.

Both final ranks use competition ranking, with 1 best. Places gained equals rent-only rank minus composite rank. “Hidden Gems” and “Cheap Rent Traps” below denote the largest positive and negative changes under this particular model. A positive change can occur in an expensive neighborhood with strong transit or a high local income.

## Top 10 | True affordability

| NTA | Neighborhood | Borough | Index / 100 | Index rank | Rent-only rank | Places gained | Monthly rent | Modeled transport | Open C / 1k renter units |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| BK0202 | Downtown Brooklyn-DUMBO-Boerum Hill | Brooklyn | 73.7 | 1 | 188 | +187 | $3,092 | $255 | 10.2 |
| MN0501 | Midtown South-Flatiron-Union Square | Manhattan | 73.6 | 2 | 195 | +193 | $3,302 | $158 | 10.3 |
| MN0302 | Lower East Side | Manhattan | 73.0 | 3 | 38 | +35 | $1,433 | $211 | 22.6 |
| MN0202 | Greenwich Village | Manhattan | 72.7 | 4 | 182 | +178 | $2,976 | $222 | 14.4 |
| MN0502 | Midtown-Times Square | Manhattan | 72.5 | 5 | 186 | +181 | $3,036 | $144 | 9.2 |
| BK0203 | Fort Greene | Brooklyn | 70.9 | 6 | 165 | +159 | $2,357 | $241 | 21.3 |
| MN0701 | Upper West Side-Lincoln Square | Manhattan | 70.5 | 7 | 192 | +185 | $3,150 | $250 | 8.8 |
| MN0101 | Financial District-Battery Park City | Manhattan | 70.4 | 8 | 197 | +189 | $3,501 | $187 | 5.8 |
| QN0201 | Long Island City-Hunters Point | Queens | 69.7 | 9 | 196 | +187 | $3,304 | $324 | 7.1 |
| MN0102 | Tribeca-Civic Center | Manhattan | 69.5 | 10 | 193 | +183 | $3,166 | $300 | 14.9 |

## Top 10 | Rent only

| NTA | Neighborhood | Borough | Index / 100 | Index rank | Rent-only rank | Places gained | Monthly rent | Modeled transport | Open C / 1k renter units |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| BK0504 | Spring Creek-Starrett City | Brooklyn | 62.9 | 31 | 1 | -30 | $889 | $287 | 6.1 |
| BK1602 | Brownsville | Brooklyn | 48.7 | 100 | 2 | -98 | $992 | $279 | 62.5 |
| BX0302 | Claremont Village-Claremont (East) | Bronx | 44.2 | 137 | 3 | -134 | $1,011 | $240 | 79.4 |
| BX0101 | Mott Haven-Port Morris | Bronx | 47.8 | 106 | 4 | -102 | $1,031 | $242 | 79.7 |
| BK1302 | Coney Island-Sea Gate | Brooklyn | 51.4 | 86 | 5 | -81 | $1,067 | $354 | 35.4 |
| MN0301 | Chinatown-Two Bridges | Manhattan | 65.7 | 18 | 6 | -12 | $1,089 | $159 | 20.0 |
| BX0902 | Soundview-Clason Point | Bronx | 58.7 | 45 | 7 | -38 | $1,145 | $420 | 29.5 |
| BX0601 | West Farms | Bronx | 40.6 | 158 | 8 | -150 | $1,171 | $245 | 118.7 |
| BX0102 | Melrose | Bronx | 46.0 | 121 | 9 | -112 | $1,194 | $220 | 99.2 |
| BX0301 | Morrisania | Bronx | 37.9 | 169 | 10 | -159 | $1,205 | $272 | 145.3 |

## Hidden Gems | Largest gains over rent alone

| NTA | Neighborhood | Borough | Index / 100 | Index rank | Rent-only rank | Places gained | Monthly rent | Modeled transport | Open C / 1k renter units |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MN0501 | Midtown South-Flatiron-Union Square | Manhattan | 73.6 | 2 | 195 | +193 | $3,302 | $158 | 10.3 |
| MN0101 | Financial District-Battery Park City | Manhattan | 70.4 | 8 | 197 | +189 | $3,501 | $187 | 5.8 |
| BK0202 | Downtown Brooklyn-DUMBO-Boerum Hill | Brooklyn | 73.7 | 1 | 188 | +187 | $3,092 | $255 | 10.2 |
| QN0201 | Long Island City-Hunters Point | Queens | 69.7 | 9 | 196 | +187 | $3,304 | $324 | 7.1 |
| MN0701 | Upper West Side-Lincoln Square | Manhattan | 70.5 | 7 | 192 | +185 | $3,150 | $250 | 8.8 |
| MN0102 | Tribeca-Civic Center | Manhattan | 69.5 | 10 | 193 | +183 | $3,166 | $300 | 14.9 |
| MN0502 | Midtown-Times Square | Manhattan | 72.5 | 5 | 186 | +181 | $3,036 | $144 | 9.2 |
| MN0202 | Greenwich Village | Manhattan | 72.7 | 4 | 182 | +178 | $2,976 | $222 | 14.4 |
| MN0802 | Upper East Side-Carnegie Hill | Manhattan | 69.5 | 11 | 185 | +174 | $3,026 | $314 | 10.8 |
| BK0201 | Brooklyn Heights | Brooklyn | 65.1 | 20 | 191 | +171 | $3,146 | $303 | 16.5 |

## Cheap Rent Traps | Largest declines from rent alone

| NTA | Neighborhood | Borough | Index / 100 | Index rank | Rent-only rank | Places gained | Monthly rent | Modeled transport | Open C / 1k renter units |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| BX0602 | Tremont | Bronx | 33.4 | 191 | 12 | -179 | $1,263 | $265 | 164.2 |
| BX0301 | Morrisania | Bronx | 37.9 | 169 | 10 | -159 | $1,205 | $272 | 145.3 |
| BX0901 | Soundview-Bruckner-Bronx River | Bronx | 34.6 | 187 | 28 | -159 | $1,390 | $330 | 92.7 |
| BX0303 | Crotona Park East | Bronx | 39.0 | 164 | 13 | -151 | $1,281 | $271 | 140.6 |
| BX0402 | Highbridge | Bronx | 36.0 | 180 | 29 | -151 | $1,399 | $268 | 170.0 |
| BX0501 | University Heights (South)-Morris Heights | Bronx | 37.3 | 173 | 22 | -151 | $1,366 | $262 | 120.6 |
| BX0601 | West Farms | Bronx | 40.6 | 158 | 8 | -150 | $1,171 | $245 | 118.7 |
| BX1104 | Allerton | Bronx | 38.2 | 167 | 17 | -150 | $1,307 | $340 | 106.7 |
| BX0403 | Mount Eden-Claremont (West) | Bronx | 36.2 | 179 | 37 | -142 | $1,424 | $237 | 143.2 |
| BX0701 | University Heights (North)-Fordham | Bronx | 34.2 | 188 | 50 | -138 | $1,545 | $292 | 136.7 |

<details><summary>All 65 excluded areas and reasons</summary>

| Code | NTA | Borough | Reason |
| --- | --- | --- | --- |
| BK0261 | Brooklyn Navy Yard | Brooklyn | Non-residential type 6 |
| BK0471 | The Evergreens Cemetery | Brooklyn | Non-residential type 7 |
| BK0571 | Highland Park-Cypress Hills Cemeteries (South) | Brooklyn | Non-residential type 7 |
| BK0771 | Green-Wood Cemetery | Brooklyn | Non-residential type 7 |
| BK0891 | Lincoln Terrace Park | Brooklyn | Non-residential type 9 |
| BK1061 | Fort Hamilton | Brooklyn | Non-residential type 6 |
| BK1091 | Dyker Beach Park | Brooklyn | Non-residential type 9 |
| BK1391 | Calvert Vaux Park | Brooklyn | Non-residential type 9 |
| BK1771 | Holy Cross Cemetery | Brooklyn | Non-residential type 7 |
| BK1891 | Marine Park-Plumb Island | Brooklyn | Non-residential type 9 |
| BK1892 | McGuire Fields | Brooklyn | Non-residential type 9 |
| BK1893 | Canarsie Park & Pier | Brooklyn | Non-residential type 9 |
| BK5591 | Prospect Park | Brooklyn | Non-residential type 9 |
| BK5691 | Barren Island-Floyd Bennett Field | Brooklyn | Non-residential type 9 |
| BK5692 | Jamaica Bay (West) | Brooklyn | Non-residential type 9 |
| BK5693 | Shirley Chisholm State Park | Brooklyn | Non-residential type 9 |
| BX0291 | North & South Brother Islands | Bronx | Non-residential type 9 |
| BX0391 | Crotona Park | Bronx | Non-residential type 9 |
| BX0491 | Yankee Stadium-Macombs Dam Park | Bronx | Non-residential type 9 |
| BX0492 | Claremont Park | Bronx | Non-residential type 9 |
| BX0991 | Soundview Park | Bronx | Non-residential type 9 |
| BX1071 | Hart Island | Bronx | Non-residential type 7 |
| BX1091 | Ferry Point Park-St. Raymond Cemetery | Bronx | Non-residential type 9 |
| BX1161 | Hutchinson Metro Center | Bronx | Non-residential type 6 |
| BX1271 | Woodlawn Cemetery | Bronx | Non-residential type 7 |
| BX2691 | Van Cortlandt Park | Bronx | Non-residential type 9 |
| BX2791 | Bronx Park | Bronx | Non-residential type 9 |
| BX2891 | Pelham Bay Park | Bronx | Non-residential type 9 |
| MN0191 | The Battery-Governors Island-Ellis Island-Liberty Island | Manhattan | Non-residential type 9 |
| MN0661 | United Nations | Manhattan | Non-residential type 6 |
| MN1191 | Randall's Island | Manhattan | Non-residential type 9 |
| MN1291 | Highbridge Park | Manhattan | Non-residential type 9 |
| MN1292 | Inwood Hill Park | Manhattan | Non-residential type 9 |
| MN6491 | Central Park | Manhattan | Non-residential type 9 |
| QN0151 | Rikers Island | Bronx | Non-residential type 5 |
| QN0161 | Sunnyside Yards (North) | Queens | Non-residential type 6 |
| QN0171 | St. Michael's Cemetery | Queens | Non-residential type 7 |
| QN0191 | Astoria Park | Queens | Non-residential type 9 |
| QN0261 | Sunnyside Yards (South) | Queens | Non-residential type 6 |
| QN0271 | Calvary & Mount Zion Cemeteries | Queens | Non-residential type 7 |
| QN0571 | Mount Olivet & All Faiths Cemeteries | Queens | Non-residential type 7 |
| QN0572 | Middle Village Cemetery | Queens | Non-residential type 7 |
| QN0573 | St. John Cemetery | Queens | Non-residential type 7 |
| QN0574 | Highland Park-Cypress Hills Cemeteries (North) | Queens | Non-residential type 7 |
| QN0761 | Fort Totten | Queens | Non-residential type 6 |
| QN0791 | Kissena Park | Queens | Non-residential type 9 |
| QN0871 | Mount Hebron & Cedar Grove Cemeteries | Queens | Non-residential type 7 |
| QN0891 | Cunningham Park | Queens | Non-residential type 9 |
| QN1091 | Spring Creek Park | Queens | Non-residential type 9 |
| QN1191 | Alley Pond Park | Queens | Non-residential type 9 |
| QN1371 | Montefiore Cemetery | Queens | Non-residential type 7 |
| QN1491 | Rockaway Community Park | Queens | Non-residential type 9 |
| QN8081 | LaGuardia Airport | Queens | Non-residential type 8 |
| QN8191 | Flushing Meadows-Corona Park | Queens | Non-residential type 9 |
| QN8291 | Forest Park | Queens | Non-residential type 9 |
| QN8381 | John F. Kennedy International Airport | Queens | Non-residential type 8 |
| QN8491 | Jamaica Bay (East) | Queens | Non-residential type 9 |
| QN8492 | Jacob Riis Park-Fort Tilden-Breezy Point Tip | Queens | Non-residential type 9 |
| SI0191 | Snug Harbor | Staten Island | Non-residential type 9 |
| SI0291 | Freshkills Park (North) | Staten Island | Non-residential type 9 |
| SI0391 | Freshkills Park (South) | Staten Island | Non-residential type 9 |
| SI9561 | Fort Wadsworth | Staten Island | Non-residential type 6 |
| SI9591 | Hoffman & Swinburne Islands | Staten Island | Non-residential type 9 |
| SI9592 | Miller Field | Staten Island | Non-residential type 9 |
| SI9593 | Great Kills Park | Staten Island | Non-residential type 9 |

</details>

The [interactive atlas](../output/nyc_affordability_map.html) displays the same neighborhood estimates. [Reproducible tests](../tests/) check source totals, denominators, spatial coverage, ranks and export parity.
