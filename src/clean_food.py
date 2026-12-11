"""Conservative DBA matching with explicit price-tier and unknown-size provenance."""
import re
import unicodedata
from functools import lru_cache

import numpy as np
import pandas as pd
from rapidfuzz import fuzz, process

from .geo_utils import counts, geo_counts, locate, parse_wkt, ratio, read_counties

# Project price-tier hypotheses. Each key is a canonical chain, never a measured price.
CHAINS = {
    "budget": {
        "Aldi": ["ALDI"], "Lidl": ["LIDL"], "Trader Joe's": ["TRADER JOES"],
        "Food Bazaar": ["FOOD BAZAAR", "FOOD BAZAR"], "Western Beef": ["WESTERN BEEF"],
        "Target": ["TARGET", "TARGET STORE"], "Costco": ["COSTCO", "COSTCO WHOLESALE"],
        "BJ's": ["BJS", "BJS WHOLESALE CLUB"], "ShopRite": ["SHOPRITE", "SHOP RITE"],
        "Stop & Shop": ["STOP AND SHOP", "STOP N SHOP"], "Fine Fare": ["FINE FARE"],
        "C-Town": ["C TOWN", "CTOWN", "C TOWN LA BELLA MKTPLC", "STEVES C TOWN",
                   "DOMINICKS MARKET C TOWN"],
        "Key Food": ["KEY FOOD", "KEY FOODS", "KEY FOOD UWS", "SUPERFRESH KEY FOOD", "BONAVITA KEY FOOD",
                     "VITELIOS MARKETPLACE KEY FOOD"],
        "Bravo": ["BRAVO"], "Compare Foods": ["COMPARE FOODS", "COMPARE"],
        "Foodtown": ["FOODTOWN", "FOOD TOWN", "SUPER FOODTOWN"], "Ideal Food Basket": ["IDEAL FOOD BASKET"],
        "Met Food": ["MET FOOD", "MET FOODS", "MET FRESH", "MET FOODMARKETS"],
        "Associated": ["ASSOCIATED"], "Pioneer": ["PIONEER"], "H Mart": ["H MART", "HMART"],
        "99 Ranch": ["99 RANCH", "99 RANCH MARKET"], "Jmart": ["J MART", "JMART"],
        "Hong Kong Supermarket": ["HONG KONG SUPERMARKET"],
    },
    "premium": {
        "Whole Foods": ["WHOLE FOODS", "WHOLE FOODS MARKET"], "Wegmans": ["WEGMANS", "WEGMANS FOOD"],
        "Citarella": ["CITARELLA"], "Eataly": ["EATALY"], "Morton Williams": ["MORTON WILLIAMS"],
        "Gristedes": ["GRISTEDES"], "D'Agostino": ["DAGOSTINO", "DAGOSTINOS"],
        "Westside Market": ["WESTSIDE MARKET", "WEST SIDE MARKET"], "Fairway": ["FAIRWAY", "FAIRWAY MARKET"],
        "Gourmet Garage": ["GOURMET GARAGE"], "Brooklyn Fare": ["BROOKLYN FARE"],
        "Butterfield Market": ["BUTTERFIELD MARKET"], "Dean & DeLuca": ["DEAN AND DELUCA"],
        "Erewhon": ["EREWHON"],
    },
    "mid_tier": {"The Fresh Market": ["THE FRESH MARKET"], "The Food Emporium": ["FOOD EMPORIUM", "THE FOOD EMPORIUM"]},
}
CONVENIENCE = r"\b(?:CVS|WALGREEN[S]?|DUANE READE|7 ELEVEN|7ELEVEN|DELI|BODEGA|SMOKE SHOP|PHARMACY|CONVENIENCE)\b"
GENERIC = r"\b(?:INCORPORATED|INC|LLC|CORPORATION|CORP|SUPERMARKETS?|MKT)\b\.?$"


def normalize(value):
    s = unicodedata.normalize("NFKD", str(value)).encode("ascii", "ignore").decode().upper()
    s = s.replace("'", "").replace("&", " AND ")
    s = re.sub(r"(?:#\s*\d+|\b(?:STORE\s*)?T[- ]?\d{3,}|\b\d+)\s*$", "", s)
    s = re.sub(r"(?<=[A-Z])(?=SUPERMARKET)", " ", s)
    s = re.sub(r"[^A-Z0-9 ]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    while re.search(GENERIC, s):
        s = re.sub(GENERIC, "", s).strip()
    return s


# Hong Kong alone is too ambiguous after stripping SUPERMARKET.
ALIASES = {alias: (chain, tier) for tier, chains in CHAINS.items()
           for chain, aliases in chains.items() for alias in aliases}
FUZZY = [a for a in ALIASES if len(a) >= 7 and a not in {"ASSOCIATED", "PIONEER"}]
SUFFIX = r"(?: (?:FRESH|GOLD|MARKET|FOOD|STORES?|GROCERY|WHOLESALE|CLUB|MARKET ?PLACE|NYC|SUPERMARKET)S?)*"


@lru_cache(maxsize=None)
def match(raw):
    name = normalize(raw)
    if re.fullmatch(r"HONG KONG SUPERMARKETS?(?: INC)?", raw.upper().strip()):
        return "Hong Kong Supermarket", "budget", "exact", 100.0
    if name in ALIASES:
        return *ALIASES[name], "exact", 100.0
    branch = re.fullmatch(r"(SHOPRITE|FOODTOWN|C TOWN|PIONEER)(?: SUPERMARKET)? OF [A-Z0-9 ]+", name)
    cobranded = re.fullmatch(r"[\w ]+ (?:MARKETPLACE|JUMBO) BY (KEY FOOD|C TOWN|ASSOCIATED)", name)
    if branch or cobranded:
        return *ALIASES[(branch or cobranded).group(1)], "rule", 100.0
    for alias in sorted(ALIASES, key=len, reverse=True):
        if re.fullmatch(re.escape(alias) + SUFFIX, name):
            return *ALIASES[alias], "rule", 100.0
    if len(name) >= 7:
        found = process.extractOne(name, FUZZY, scorer=fuzz.ratio, score_cutoff=92)
        if found and name[:2] == found[0][:2]:
            return *ALIASES[found[0]], "fuzzy", found[1]
    return None, "unknown", "unmatched", np.nan


def clean(spine, census, interim):
    df, total = read_counties("nys_retail_food_stores.csv", "County")
    df = parse_wkt(df).rename(columns={"DBA Name": "dba_name", "License Number": "license_number",
                                       "Establishment Type": "establishment_type"})
    df["normalized_name"] = df.dba_name.fillna("").map(normalize)
    classified = [match(raw) for raw in df.dba_name.fillna("")]
    df[["chain", "tier", "match_rule", "match_similarity"]] = pd.DataFrame(classified, index=df.index)
    sqft = pd.to_numeric(df["Square Footage"], errors="coerce")
    df["square_footage"] = sqft.where(sqft.gt(0))
    df["sqft_known"] = df.square_footage.notna()
    df["sqft_missing"] = ~df.sqft_known
    convenience = df.normalized_name.str.contains(CONVENIENCE)
    # A named drugstore or convenience outlet stays in that format even in a large building.
    df["is_supermarket"] = df.chain.notna() | (df.square_footage.ge(5000) & ~convenience)
    df["is_bodega"] = ~df.is_supermarket & (convenience | df.square_footage.lt(2500))
    df["budget"] = df.tier.eq("budget")
    df["premium"] = df.tier.eq("premium")
    df["nta2020"] = locate(df, spine)
    fields = ["license_number", "dba_name", "normalized_name", "establishment_type", "borough",
              "square_footage", "sqft_known", "sqft_missing", "chain", "tier", "match_rule",
              "match_similarity", "is_supermarket", "is_bodega", "longitude", "latitude", "nta2020"]
    df[fields].to_parquet(interim / "food_stores.parquet", index=False)
    nta = counts(df, spine, retail_food_stores=("license_number", "size"), full_supermarkets=("is_supermarket", "sum"),
                 bodegas=("is_bodega", "sum"), budget_grocers=("budget", "sum"), premium_grocers=("premium", "sum"),
                 stores_missing_sqft=("sqft_missing", "sum"))
    nta["full_supermarkets_per_10k"] = ratio(nta.full_supermarkets, census.population, 10000)
    nta["bodega_to_supermarket_ratio"] = ratio(nta.bodegas, nta.full_supermarkets)
    nta["pct_budget_grocery_share"] = ratio(nta.budget_grocers, nta.full_supermarkets, 100)
    nta["pct_premium_grocery_share"] = ratio(nta.premium_grocers, nta.full_supermarkets, 100)
    fuzzy = df.loc[df.match_rule.eq("fuzzy"), ["normalized_name", "chain", "match_similarity"]]
    return nta, {"rows": total, "nyc": len(df), "missing_sqft": int(df.sqft_missing.sum()),
                 "missing_sqft_unclassified": int((df.sqft_missing & ~df.is_supermarket & ~df.is_bodega).sum()),
                 "missing_sqft_types": df.loc[df.sqft_missing, "establishment_type"].value_counts().head(3).to_dict(),
                 "match_rules": df.match_rule.value_counts().to_dict(),
                 "fuzzy": fuzzy.drop_duplicates().sort_values("normalized_name").values.tolist(), **geo_counts(df)}
