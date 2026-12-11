"""Exercise the offline income explorer in installed Chrome/Chromium, using the mart as the oracle."""
import json
import os
from pathlib import Path
import shutil
import subprocess
from html import escape, unescape

import pandas as pd
import pytest

from conftest import ROOT


# Run against an exact copy of the generated document with a trailing interaction probe.
# Return only the small set of observations, keeping the full GeoJSON out of pytest output.
PROBE = """
<script>
try {
  const el = id => document.getElementById(id);
  function change(id, value, event="change") {
    el(id).value = String(value);
    el(id).dispatchEvent(new Event(event, {bubbles:true}));
  }
  const geo = Object.values(atlasMap._layers).find(layer => layer instanceof L.GeoJSON);
  const paths = geo.getLayers();
  const flatiron = paths.find(s => s.feature.properties.nta2020 === "MN0501");
  const result = {initial: el("budget-view").getAttribute("aria-pressed"), cases: [],
    viewport: innerWidth, pageWidth: document.documentElement.scrollWidth,
    inputsVisible: ["income-slider","income-amount","budget-view","budget-basis","budget-limit"].every(id => {
      const box=el(id).getBoundingClientRect();
      return box.width>0 && box.left>=0 && box.right<=innerWidth+1;
    })};
  for (const [income,basis] of [[50000,"combined"],[75000,"combined"],[150000,"combined"],[75000,"rent"]]) {
    change("income-slider",income,"input");
    change("budget-basis",basis);
    change("budget-limit",40);
    result.cases.push({income,basis,count:el("budget-count").textContent,
      colors:Object.fromEntries(paths.map(s=>[s.feature.properties.nta2020,s.options.fillColor])),
      cuts:el("bins").textContent,tip:flatiron.getTooltip().getContent()(flatiron)});
  }
  // This click near the top edge used to start Leaflet's automatic pan.
  const camera = () => [atlasMap.getCenter().lat, atlasMap.getCenter().lng, atlasMap.getZoom(), scrollX, scrollY];
  const beforeClick = camera();
  let moves = 0;
  const onMove = () => {moves++;};
  atlasMap.on("movestart autopanstart", onMove);
  const target = atlasMap.containerPointToLatLng([atlasMap.getSize().x / 2, 10]);
  flatiron.fire("click", {latlng:target});
  const box = flatiron.getPopup().getElement().getBoundingClientRect();
  const frame = atlasMap.getContainer().getBoundingClientRect();
  result.stillOnClick = flatiron.isPopupOpen() && !moves && JSON.stringify(beforeClick) === JSON.stringify(camera());
  result.cardInView = box.top >= frame.top && box.bottom <= frame.bottom && box.left >= frame.left && box.right <= frame.right;
  atlasMap.off("movestart autopanstart", onMove);
  flatiron.closePopup();
  change("select-nta","MN0501");
  change("income-amount",82501);
  result.profile = document.querySelector(".leaflet-popup-content").textContent;
  change("income-amount",500000);
  result.typed = el("view-title").textContent;
  change("income-amount",0);
  result.invalid = !el("income-amount").validity.valid;
  result.lastValid = el("view-title").textContent;
  change("income-slider",75000,"input");
  change("budget-basis","combined");
  el("budget-filter").click();
  document.querySelector('[data-key="grocery_score"]').click();
  change("income-slider",50000,"input");
  result.overlay = {title:el("view-title").textContent,
    muted:paths.filter(s=>s.options.dashArray==="2 3").map(s=>s.feature.properties.nta2020)};
  result.highlightedLayers = Array.from(document.querySelectorAll(".layer"), button => {
    button.click();
    return {key:button.dataset.key, muted:paths.filter(s=>s.options.dashArray==="2 3").map(s=>s.feature.properties.nta2020)};
  });
  change("income-amount",1000);
  el("budget-view").click();
  el("rankings-button").click();
  result.empty = el("rank-table").textContent;
  el("rankings").close();
  el("budget-filter").click();
  change("income-slider",75000,"input");
  el("rankings-button").click();
  result.top = Array.from(el("rank-table").querySelectorAll("button"), b=>b.dataset.code);
  el("rankings").close();
  change("select-nta","MN0501");
  document.querySelector('[data-explore-nta="MN0501"]').click();
  const currentPaths = () => Object.values(atlasMap._layers).find(layer => layer instanceof L.GeoJSON).getLayers();
  const scoped = currentPaths();
  const data = result.tracts = {scope:el("tract-scope").textContent, ids:scoped.map(s=>s.feature.properties.geoid)};
  const bounded = scoped.find(s=>s.feature.properties.geoid === "36061005800");
  const beforeTractClick = camera();
  moves = 0;
  atlasMap.on("movestart autopanstart",onMove);
  bounded.fire("click",{latlng:atlasMap.containerPointToLatLng([atlasMap.getSize().x / 2, 10])});
  const card = bounded.getPopup().getElement();
  const rect = card.getBoundingClientRect(), viewport = atlasMap.getContainer().getBoundingClientRect();
  data.stationary = !moves && JSON.stringify(beforeTractClick) === JSON.stringify(camera());
  data.cardVisible = rect.top >= viewport.top && rect.bottom <= viewport.bottom && rect.left >= viewport.left && rect.right <= viewport.right;
  data.profile = card.textContent;
  data.censusLink = card.querySelector("a[target='_blank']").href;
  atlasMap.off("movestart autopanstart",onMove);
  bounded.closePopup();
  change("tract-measure","median_gross_rent_monthly");
  data.rents = Object.fromEntries(scoped.map(s=>[s.feature.properties.geoid,s.options.fillColor]));
  data.scopeOptions = Array.from(el("tract-measure").options, option=>option.value);
  el("fit").click();
  const city = currentPaths().sort((a,b)=>a.feature.properties.geoid.localeCompare(b.feature.properties.geoid));
  data.cityScope = el("tract-scope").textContent;
  data.allLayersVisible = city.length === 2325;
  data.budgets = [];
  const colors = {"#30786c":"W","#a25140":"A","#d4ab59":"U","#c4cdca":"M"};
  for (const [income, basis] of [[50000,"rent"],[120000,"rent"],[75000,"combined"]]) {
    change("income-slider",income,"input");
    change("budget-basis",basis);
    data.budgets.push({income,basis,title:el("view-title").textContent,summary:el("budget-count").textContent,
      classes:city.map(s=>colors[s.options.fillColor] || "?").join("")});
  }
  el("budget-filter").click();
  change("tract-measure","full_supermarkets_within_025mi");
  data.highlight = city.map(s=>s.options.fillOpacity === 1 ? "Y" : "N").join("");
  data.pageFits = document.documentElement.scrollWidth <= innerWidth + 1;
  el("geo-nta").click();
  data.restored = currentPaths().length === 262 && !el("layers").hidden && el("income-amount").value === "75000";
  window.incomeProbe = result;
} catch (error) {
  window.incomeProbe = {error:String(error.stack || error)};
}
const host = parent.document;
const output = host.createElement("pre");
output.id = "income-probe"; output.textContent = JSON.stringify(window.incomeProbe);
host.body.replaceChildren(output);
</script>
"""


@pytest.mark.parametrize("width", [390, 1280], ids=["mobile", "desktop"])
def test_income_explorer_in_browser(tmp_path, mart, width):
    browser = next((shutil.which(name) for name in ("google-chrome", "chromium", "chromium-browser")
                    if shutil.which(name)), None)
    if not browser and os.name == "nt":
        for base, suffix in [("ProgramFiles", "Google/Chrome/Application/chrome.exe"),
                             ("ProgramFiles(x86)", "Microsoft/Edge/Application/msedge.exe")]:
            candidate = Path(os.environ.get(base, "")) / suffix
            if candidate.is_file():
                browser = str(candidate)
                break
    if not browser:
        pytest.skip("Install Chrome or Chromium to run the offline browser acceptance test")
    html = (ROOT / "output" / "nyc_affordability_map.html").read_text(encoding="utf-8")
    page = tmp_path / "income-test.html"
    # A fixed iframe viewport avoids Chromium's minimum desktop-window width in headless mode.
    # The emulated frame uses srcdoc, so explicitly activate the real budget button in the probe.
    inner = html.replace("</body></html>", PROBE.replace("  const result =", '  el("budget-view").click();\n  const result =') + "</body></html>")
    page.write_text(f'<iframe style="width:{width}px;height:844px;border:0" srcdoc="{escape(inner, quote=True)}"></iframe>', encoding="utf-8")
    proc = subprocess.run([browser, "--headless", "--disable-gpu", "--disable-extensions",
                           "--disable-background-networking", "--no-first-run", "--no-default-browser-check",
                           f"--user-data-dir={tmp_path / 'profile'}", "--dump-dom", page.as_uri() + "#budget"],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=45)
    assert proc.returncode == 0, proc.stderr[-1000:]
    tag = '<pre id="income-probe">'
    if tag not in proc.stdout:
        pytest.fail("Browser did not return the income explorer probe")
    result = json.loads(unescape(proc.stdout.split(tag, 1)[1].split("</pre>", 1)[0]))
    assert "error" not in result, result.get("error")
    assert result["initial"] == "true"
    assert result["stillOnClick"] and result["cardInView"]
    assert width - 20 <= result["viewport"] <= width   # some platforms reserve a vertical scrollbar
    assert result["pageWidth"] <= result["viewport"] + 1 and result["inputsVisible"]
    eligible = mart[mart.is_eligible]
    rent = eligible.median_gross_rent_monthly
    combined = rent + eligible.est_monthly_transport_usd
    palette = ["#f4e4ba", "#e5c080", "#d99859", "#b76649", "#814248"]
    for case in result["cases"]:
        monthly = combined if case["basis"] == "combined" else rent
        shares = monthly / (case["income"] / 12) * 100
        assert case["count"].startswith(f"{(shares <= 40).sum()} of {len(eligible)} ")
        assert case["cuts"] == "≤20%>20–30%>30–40%>40–50%>50%"
        assert f"{shares.at['MN0501']:.1f}% of income" in case["tip"]
        for code, share in shares.items():
            assert case["colors"][code] == palette[sum(share > cut for cut in (20, 30, 40, 50))]
        assert {case["colors"][code] for code in mart.index.difference(eligible.index)} == {"#bec8c2"}
    assert "$82,501/year" in result["profile"]
    assert f"{rent.at['MN0501'] * 1200 / 82501:.1f}%" in result["profile"]
    assert result["invalid"] and "$500,000" in result["typed"]
    assert result["typed"] == result["lastValid"]
    assert result["overlay"]["title"] == "Grocery access & price tier"
    over = set(combined[combined * 1200 / 50000 > 40].index)
    assert set(result["overlay"]["muted"]) == over
    assert len({row["key"] for row in result["highlightedLayers"]}) == 7
    for row in result["highlightedLayers"]:
        assert set(row["muted"]) == over, row["key"]
    assert "No neighborhoods" in result["empty"]
    assert result["top"] == list(combined.nsmallest(10).index)
    check_tract_view(result["tracts"])


def check_tract_view(observed):
    tracts = pd.read_csv(ROOT / "data/processed/nyc_tract_affordability.csv", dtype={"geoid": str}).set_index("geoid").sort_index()
    assert set(observed["ids"]) == set(tracts.index[tracts.nta2020.eq("MN0501")])
    assert "8 tracts" in observed["scope"] and "2,325 tracts" in observed["cityScope"]
    assert observed["allLayersVisible"] and observed["stationary"] and observed["cardVisible"] and observed["pageFits"]
    assert "$3,500+" in observed["profile"] and "36061005800" in observed["profile"]
    assert observed["censusLink"].endswith("140XX00US36061005800")
    assert observed["rents"]["36061005600"] == observed["rents"]["36061005800"] == "#d4ab59"  # wide and open-ended
    assert observed["rents"]["36061007600"] == "#904b44"
    assert len(observed["scopeOptions"]) == 11 and observed["restored"]
    for case in observed["budgets"]:
        cap = case["income"] * .40 / 12
        transport = tracts.est_monthly_transport_usd if case["basis"] == "combined" else 0
        low = (tracts.median_gross_rent_monthly - tracts.rent_moe90).clip(lower=0).fillna(tracts.rent_lower_bound) + transport
        high = tracts.median_gross_rent_monthly + tracts.rent_moe90 + transport
        expected = pd.Series("U", index=tracts.index)
        expected[high <= cap] = "W"
        expected[low > cap] = "A"
        expected[low.isna()] = "M"
        assert case["classes"] == "".join(expected)
        assert case["summary"] == " · ".join(f"{(expected == code).sum()} {label}" for code, label in
                                              [("W","within"),("A","above"),("U","uncertain"),("M","unavailable")])
        assert f"${case['income']:,}" in case["title"]
    assert observed["highlight"] == "".join("Y" if code == "W" else "N" for code in observed["budgets"][-1]["classes"])
