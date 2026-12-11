"""Render the data-quality report from the exact records that generated the map."""
from .clean_food import CHAINS
from .clean_transit import CAR_USD, TRANSIT_USD


def percent(count, base):
    return f"{100 * count / base:.2f}%" if base else "—"


def table(headers, rows):
    def line(cells):
        return "| " + " | ".join(str(c).replace("|", r"\|") for c in cells) + " |"
    return "\n".join([line(headers), line(["---"] * len(headers)), *(line(row) for row in rows)])


def ranking(rows):
    return table(["NTA", "Neighborhood", "Borough", "Index / 100", "Index rank", "Rent-only rank",
                  "Places gained", "Monthly rent", "Modeled transport", "Open C / 1k renter units"],
                 ([key, r.ntaname, r.boroname, f"{r.true_affordability_index:.1f}", int(r.true_affordability_rank),
                   int(r.rent_only_rank), f"{r.rank_shift_vs_rent_only:+d}", f"\u0024{r.median_gross_rent_monthly:,.0f}",
                   f"\u0024{r.est_monthly_transport_usd:,.0f}", f"{r.open_class_c_per_1k_renter_units:.1f}"]
                  for key, r in rows.iterrows()))


def write(data, stats, path):
    c, t, f, d, l, p, h = [stats[k] for k in ("census", "transit", "food", "restaurants", "liquor", "parks", "hpd")]
    eligible = data[data.is_eligible]
    ranked = eligible.sort_values(["true_affordability_rank", "nta2020"])
    rental = eligible.sort_values(["rent_only_rank", "nta2020"])
    gains = eligible.sort_values(["rank_shift_vs_rent_only", "nta2020"], ascending=[False, True])
    losses = eligible.sort_values(["rank_shift_vs_rent_only", "nta2020"])
    lead = ranked.iloc[0]
    manhattan = eligible[eligible.boroname.eq("Manhattan")]
    top_index = manhattan.true_affordability_index.gt(eligible.true_affordability_index.quantile(.8))
    high_rent = manhattan.median_gross_rent_monthly.gt(eligible.median_gross_rent_monthly.quantile(.8))
    midtown = eligible.loc["MN0501"]
    mean_gap = manhattan.true_affordability_index.mean() - eligible.true_affordability_index.mean()
    transport_gap = .20 * (manhattan.transport_score.mean() - eligible.transport_score.mean())
    excluded = data.loc[~data.is_eligible]
    excluded_names = table(["Code", "NTA", "Borough", "Reason"], (
        (key, r.ntaname, r.boroname, "Non-residential type " + str(r.ntatype) if not r.is_residential
         else "Population below 1,000 or missing positive income/rent") for key, r in excluded.iterrows()))
    rows = []

    def flow(source, before, after, unit, change):
        rows.append([source, f"{before:,}", f"{after:,}", f"{before-after:,} ({percent(before-after,before)})",
                     f"{unit}. {change}"])

    flow("2020 NTAs", len(data), len(eligible), "Ranked neighborhoods",
         f"All {len(data)} geometries retained. Residential flag comes from type 0.")
    flow("2020 tracts", c["matched"], c["matched"], "City tract keys",
         "CSV and GeoJSON have identical GEOID-to-NTA assignments. Each tract contributes once.")
    flow("2024 ACS 5-year", c["tracts"], c["matched"], "Tracts per table, eight tables",
         f"{c['sentinels']['B19013']} income and {c['sentinels']['B25064']} rent estimate cells cleared "
         f"({percent(c['sentinels']['B19013'], c['tracts'])} and {percent(c['sentinels']['B25064'], c['tracts'])} of tracts).")
    flow("MTA stations", t["rows"], t["complexes"], "Station rows to unique complexes",
         f"{t['matched']} of {t['complexes']} complex coordinates lie inside an NTA.")
    flow("NYS retail food", f["rows"], f["matched"], "Statewide licenses to mapped NYC stores",
         f"{f['nyc']:,} NYC rows. {f['invalid_coords']:,} invalid coordinates and "
         f"{f['nyc']-f['matched']-f['invalid_coords']} additional points outside polygons.")
    flow("DOHMH inspections", d["rows"], d["entities"], "Violation rows to distinct CAMIS",
         f"{d['matched']:,} mapped ({percent(d['matched'],d['entities'])} of establishments).")
    flow("NYS active liquor licenses", l["rows"], l["matched"], "Statewide permits to mapped primary social licenses",
         f"{l['nyc']:,} NYC rows, {l['eligible']:,} qualifying rows, {l['entities']:,} distinct primary permits.")
    flow("NYC Parks properties", p["rows"], p["included"], "Properties in recreational classes",
         "Intersected and dissolved overlaps before measuring acreage.")
    flow("HPD violations", h["rows"], h["matched"], "Violation events with 2020 NTA assignment",
         f"{h['invalid_coords']} unusable coordinates. Matched {percent(h['matched'], h['rows'])} of all events.")
    fuzzy = table(["Normalized DBA", "Assigned chain", "Similarity / 100"],
                  ((name, chain, f"{score:.1f}") for name, chain, score in f["fuzzy"]))
    tiers = table(["Assumed tier", "Chain assignment"], ((tier.replace("_", " ").title(), ", ".join(chains))
                                                         for tier, chains in CHAINS.items()))
    licenses = ", ".join(f"{key} ({value})" for key, value in l["classes"].items())
    body = f"""# NYC affordability | Data quality audit

## What changes when rent is only one part of affordability?

{lead.ntaname} places first out of {len(eligible)} eligible neighborhoods at {lead.true_affordability_index:.1f}/100. Its estimated monthly gross rent is \u0024{lead.median_gross_rent_monthly:,.0f}, rank {lead.rent_only_rank} on rent alone. Its transport and leisure scores are {lead.transport_score:.1f} and {lead.leisure_score:.1f}. The least expensive rent estimate is \u0024{rental.iloc[0].median_gross_rent_monthly:,.0f} in {rental.iloc[0].ntaname}, which places {rental.iloc[0].true_affordability_rank} on the composite. The score compares conditions for existing residents across five dimensions. A household looking for a lease may face different prices.

## Why expensive Manhattan neighborhoods can rank highly

{int(top_index.sum())} of Manhattan’s {len(manhattan)} eligible neighborhoods are in the highest fifth of composite scores. {int((top_index & high_rent).sum())} of those are also in the highest fifth for monthly rent. Across Manhattan NTAs the average score exceeds the average across all ranked NYC NTAs by {mean_gap:.1f} points. The transport pillar accounts for {transport_gap:.1f} points of that gap under the specified weights. Each neighborhood counts once in this comparison.

Rent in dollars carries one third of the 40% housing weight, or 13⅓% of the full index. A high neighborhood median income can improve the rent-to-income component. In {midtown.ntaname}, estimated monthly rent is ${midtown.median_gross_rent_monthly:,.0f} and median income across all households is ${midtown.median_household_income:,.0f}. Their annualized ratio is {midtown.rent_to_income_pct:.1f}%. Among renter households with a computed burden, {midtown.pct_rent_burdened_30:.1f}% spend at least 30% of their own income on rent. A household shopping for a new lease at a fixed income faces a different question. The atlas’s Median rent paid layer shows the estimated dollars existing tenants paid during the ACS period.

## Household income explorer

Every eligible neighborhood receives the same user-selected annual gross household income. Monthly gross income equals annual income divided by 12. The map divides estimated monthly gross rent paid, plus modeled transport when selected, by this monthly income. The remainder is gross monthly income minus the selected costs. Taxes, food and other bills are still payable from it. Income shares above 100% and negative remainders are retained.

The default scenario starts at $75,000 with a user-adjustable 40% spending ceiling. The budget map uses fixed cut points of 20%, 30%, 40% and 50% so a change in income can change the color of a neighborhood. The ceiling counts neighborhoods whose unrounded share is at or below the chosen percentage. Users can highlight them across the seven original layers, including groceries, parks and housing quality. Rankings by budget share order neighborhoods by the selected monthly costs. A common income changes the shares and which areas meet the ceiling, while the order for a given cost basis stays the same.

## Source reconciliation

The change column gives the count and share of starting records removed from the stated analytical grain. A raw file can still contain valid observations that sit outside the analysis population. All 18 source files and their checksums are listed in the [input manifest](../data/raw/manifest.json). The [raw profile](raw_data_profile.md) documents their schemas and snapshot dates.

{table(["Source", "Before", "After", "Change", "Grain and reconciliation"], rows)}

## Housing and geography

The unit of analysis is the 2020 NTA. The ACS tables cover 2020–2024. Every selected estimate is looked up by its official table, indentation and label in the supplied shells. The prefix 1400000US is stripped before matching 11-digit tract IDs. Extra ACS tracts {", ".join(c['extras'])} lack city crosswalk entries and contribute to no neighborhood. All city tract keys matched.

Estimate cells at or below −222,222,222 become missing before aggregation. Counts are summed. The NTA income estimate averages valid tract median incomes weighted by occupied homes. Gross rent uses valid tract medians weighted by renter-occupied units. Each calculation drops a missing tract's weight from its own denominator. These are approximations of neighborhood medians. Ratio of annualized rent to median income compares two neighborhood statistics. The separate burden measures count renter households in the 30%+ and 50%+ brackets and exclude the “Not computed” category from their denominator. Sampling margins of error are outside this descriptive index.

Point locations use strict containment in full-resolution polygons. Geometries, areas, distances and buffers use EPSG:2263 in US survey feet. Only the web export is simplified and reprojected to EPSG:4326. A zero count means no qualifying records mapped inside the polygon. Undefined rates retain a null when their denominator is zero.

## Transport and subway access

One coordinate per MTA complex is the median component latitude and longitude. Daytime routes are unioned. Separate flags preserve a fully accessible or partially accessible component. Borough codes expand to full names. The access count includes complexes within 2,640 feet of any part of an NTA, including stations across a street boundary. Nearest-complex distance is measured from the polygon. These measures describe geographic proximity and can overstate access in a large NTA.

The monthly transport scenario is **\u0024{CAR_USD} × share of households with a vehicle + \u0024{TRANSIT_USD} × share of workers commuting by transit**. Shares enter as fractions from zero to one. The first term assumes one car per vehicle-owning household, with illustrative monthly allocations of \u0024300 insurance, \u0024140 fuel, \u0024100 maintenance and \u0024160 parking/tolls. The second allows one representative worker per household and a fixed transit budget drawn from the handoff. Walking, cycling and working from home add zero transit fare. A car-owning household can still use transit. These scenario amounts estimate relative cost under common assumptions. Household composition, financing, purchase costs and actual fare choices can change a household's bill.

The vehicle share uses all households. Mode shares use all workers age 16 and over. The commute-time estimate excludes workers at home and weights the published 12 travel brackets by representative minutes of 2, 7, 12, 17, 22, 27, 32, 37, 42, 52, 74.5 and 105. The last bracket is open-ended.

## Grocery access and price-tier assumptions

Counties map to the five boroughs. Blank, malformed and out-of-envelope coordinates receive no ZIP-centroid fallback. A ZIP can span several NTAs. Of {f['nyc']:,} NYC licenses, {f['missing_sqft']:,} ({percent(f['missing_sqft'],f['nyc'])}) have unknown floor area. The common establishment-type codes among those records are {", ".join(f"{key} ({count:,})" for key,count in f['missing_sqft_types'].items())}. These broad license codes cannot reliably distinguish a deli from a supermarket. {f['missing_sqft_unclassified']:,} unknown-size records have insufficient name evidence for either format.

The classifier standardizes case, punctuation, store numbers and corporate or supermarket suffixes. It checks whole-name aliases and bounded grocery suffix rules, then applies RapidFuzz whole-name similarity of at least 92 with an identical first two letters. The interim store table retains the original and normalized names, chain, rule, match score, floor-area flags, location and tier for every NYC license. Match counts are {", ".join(f"{key} {value:,}" for key,value in f['match_rules'].items())}.

{tiers}

A verified chain qualifies as full service. Other outlets qualify at 5,000 square feet or more unless the name indicates a convenience store, deli, smoke shop or pharmacy. Remaining stores under 2,500 square feet or with those format cues enter the bodega count. Other sizes and unknowns can remain unclassified. Tier shares use all full supermarkets as denominator, including independents with unknown tiers. The budget and premium shares can sum to less than 100%. A chain's assigned tier is a price proxy. The inventory contains no observed basket prices, and the classification does not infer price from a store's language or cuisine.

**Fuzzy assignments observed in this snapshot**

{fuzzy}

## Dining, social venues and parks

Inspection rows would inflate the establishment count by {d['rows']/d['entities']:.2f}×. The latest valid inspection date is selected per CAMIS. For same-day ties the rules prefer a letter grade, a later grade date, a recorded score and valid coordinates. {d['placeholders']:,} placeholder dates (01/01/1900) become missing, leaving {d['never_inspected']:,} establishments with no valid inspection. They remain in the inventory. The latest selected visit has an A, B or C for {d['graded']:,} establishments. Only that graded group enters the A-share denominator. An ungraded latest visit keeps its missing grade. The borough field is unknown for {d['raw_unknown_borough']:,} source rows and {d['unknown_borough']} selected establishments. Coordinates govern geographic membership. Cuisine diversity is Shannon entropy in natural-log units across known, whitespace-normalized cuisines within each NTA. Restaurants and social licenses per 1,000 residents can be especially high in employment and visitor districts.

The on-premises proxy counts primary licenses for fixed social venues. Classes admitted are {licenses}. Off-premises, transport, temporary and additional-bar permits are excluded. Each remaining permit ID counts once. Across all NYC permits {l['nyc_invalid_coords']:,} have missing, malformed or out-of-envelope coordinates, including {l['invalid_coords']:,} qualifying rows. A license can represent a restaurant, hotel or entertainment venue, so this measure extends beyond standalone bars.

Included park categories are {", ".join(p['include'])}. Excluded categories are {", ".join(p['exclude'])}. The pipeline repairs park geometries, clips them to each NTA boundary and to its 1,320-foot buffer, and unions overlaps in each footprint. One acre is 43,560 square feet. For example, Upper West Side (Central) has {data.at['MN0702','usable_park_acres_inside']:.1f} acres inside its boundary and {data.at['MN0702','usable_park_acres_within_025mi']:.1f} within the expanded footprint. Park Slope has {data.at['BK0602','usable_park_acres_inside']:.1f} and {data.at['BK0602','usable_park_acres_within_025mi']:.1f} respectively. This credits neighborhoods bordering the separate Central Park and Prospect Park NTAs. The per-capita metric uses buffered acreage. Adjacent neighborhoods can share access to the same park, so these buffered totals are non-additive. Straight-line buffers omit entrance locations and barriers.

## Housing quality

HPD inspections span {h['start']} through {h['end']}. Each violation ID counts once. Status is the value in the frozen December snapshot. Of {h['open']:,} open records, {h['open_c']:,} are Class C. Spatial matching assigns {data.hpd_open_class_c_2026.sum():,} open Class C records to 2020 NTAs. Legacy NTA text is ignored. Distinct affected buildings use HPD building IDs. The quality pillar compares open immediately hazardous Class C violations and open rent-impairing violations per 1,000 ACS renter-occupied homes. This measures recorded enforcement burden. Reporting, inspections and the number of violations per building affect the rate.

## Index construction

Eligibility requires residential type 0, at least 1,000 residents and positive non-missing rent and income. **{len(eligible)} neighborhoods qualify**. {int((data.is_residential & ~data.is_eligible).sum())} residential NTAs are excluded and {int((~data.is_residential).sum())} non-residential areas are shown in gray. Non-residential NTAs receive no ranks or scores.

Within eligible neighborhoods each input receives 100 × (average rank − 1) / (number of observed values − 1), oriented so larger scores are better. Inputs have equal weight within each pillar. Housing (40%) rewards lower rent, rent-to-income and 30%+ burden. Transport (20%) rewards lower modeled spend, more nearby subway complexes and shorter commutes. Grocery (15%) rewards more supermarkets per resident, fewer bodegas per supermarket and greater budget share. With zero supermarkets the ratio receives the least favorable ordering and budget presence is zero for scoring. Raw shares stay undefined. Leisure (10%) rewards restaurant density, cuisine entropy, on-premises license density and buffered park access. Housing quality (15%) rewards lower open Class C and rent-impairing rates. The composite is their weighted sum. Pillar weights and assumed prices express analytical choices.

Both final ranks use competition ranking, with 1 best. Places gained equals rent-only rank minus composite rank. “Hidden Gems” and “Cheap Rent Traps” below denote the largest positive and negative changes under this particular model. A positive change can occur in an expensive neighborhood with strong transit or a high local income.

## Top 10 | True affordability

{ranking(ranked.head(10))}

## Top 10 | Rent only

{ranking(rental.head(10))}

## Hidden Gems | Largest gains over rent alone

{ranking(gains.head(10))}

## Cheap Rent Traps | Largest declines from rent alone

{ranking(losses.head(10))}

<details><summary>All {len(excluded)} excluded areas and reasons</summary>

{excluded_names}

</details>

The [interactive atlas](../output/nyc_affordability_map.html) displays the same neighborhood estimates. [Reproducible tests](../tests/) check source totals, denominators, spatial coverage, ranks and export parity.
"""
    path.write_text(body, encoding="utf-8")
