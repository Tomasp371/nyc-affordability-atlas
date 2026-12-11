/* Census-tract mode uses GEOID-level evidence. NTA scores are never copied to tracts. */
function createTractExplorer({map, byId, esc, num, money, pct, getScenario, fitCard}) {
  const source = JSON.parse(byId("tract-features").textContent);
  const byParent = new Map();
  for (const f of source.features) {
    const parent = f.properties.nta2020;
    if (!byParent.has(parent)) byParent.set(parent, []);
    byParent.get(parent).push(f);
  }
  const good = "#30786c", bad = "#a25140", uncertain = "#d4ab59", absent = "#c4cdca";
  const cool = ["#e5eee2", "#bdd8be", "#90bd9e", "#599e89", "#286f67"];
  const warm = ["#f3e4bf", "#e7ca95", "#dba66b", "#bd7852", "#904b44"];
  const budgetCategories = {
    within:[good,"Within ceiling"], above:[bad,"Above ceiling"], uncertain:[uncertain,"Uncertain"],
    unavailable:[absent,"Unavailable"]
  };
  // Fixed boundaries allow direct comparisons between different neighborhoods.
  const measures = {
    budget: {name:"Your budget", note:"Compares your ceiling with the rent estimate and its 90% margin. Modeled transport is held fixed."},
    median_gross_rent_monthly: {name:"Median gross rent paid", cuts:[1000,1500,2000,2500], format:money, colors:warm,
      note:"ACS B25064, monthly dollars. Gold marks a lower bound or a wide margin. Click a tract for the published value."},
    median_household_income: {name:"Median household income", cuts:[40000,75000,100000,150000], format:money, colors:cool,
      note:"ACS B19013, annual dollars across all households. Gold marks a lower bound or a wide margin."},
    pct_rent_burdened_30: {name:"Rent-burdened households", cuts:[25,40,50,60], format:pct, colors:warm,
      note:"ACS B25070. Share of renters with computed burden who pay at least 30% of income in rent."},
    est_monthly_transport_usd: {name:"Modeled transport per month", cuts:[150,250,350,500], format:money, colors:warm,
      note:"Tract vehicle ownership and transit commuting shares, priced with the same $700 and $132 scenario allowances."},
    full_supermarkets_within_025mi: {name:"Supermarkets within ¼ mile", cuts:[0,2,5,10], format:n=>num(n,0), colors:cool,
      note:"Located full-service stores inside the tract or within 1,320 feet of its boundary. Straight-line proximity."},
    subway_complexes_within_05mi: {name:"Subway complexes within ½ mile", cuts:[0,1,3,6], format:n=>num(n,0), colors:cool,
      note:"Distinct MTA station complexes within 2,640 feet of any part of the tract."},
    restaurants: {name:"Restaurants in the tract", cuts:[0,5,15,40], format:n=>num(n,0), colors:cool,
      note:"Mapped establishments, one per DOHMH restaurant ID. Counts depend on tract size and commercial activity."},
    on_premises_licenses: {name:"On-premises licenses", cuts:[0,2,5,15], format:n=>num(n,0), colors:cool,
      note:"Primary social-venue licenses with coordinates inside the tract."},
    usable_park_acres_within_025mi: {name:"Park acres within ¼ mile", cuts:[2,10,25,75], format:n=>num(n), colors:cool,
      note:"Usable park area inside the tract and its quarter-mile buffer. Adjacent tracts can share the same park."},
    open_class_c_per_1k_renter_units: {name:"Open Class C per 1,000 renter homes", cuts:[10,25,50,100], format:n=>num(n), colors:warm,
      note:"Open HPD Class C events inspected Jan 1–Dec 2, 2026 per 1,000 ACS renter homes. Check the denominator in the profile."}
  };
  const select = byId("tract-measure");
  for (const [key,m] of Object.entries(measures)) select.add(new Option(m.name,key));
  let group = null, visible = [], parentCode = "";

  function comparison(p, scenario) {
    const transport = scenario.combined ? p.est_monthly_transport_usd : 0;
    const ceiling = scenario.income * scenario.limit / 1200;
    if (transport == null || p.rent_status === "unavailable") return "unavailable";
    if (p.rent_status === "lower_bound") return p.rent_lower_bound + transport > ceiling ? "above" : "uncertain";
    if (p.rent_moe90 == null) return "uncertain";
    const rent = p.median_gross_rent_monthly;
    if (rent + p.rent_moe90 + transport <= ceiling) return "within";
    if (Math.max(0, rent - p.rent_moe90) + transport > ceiling) return "above";
    return "uncertain";
  }

  function median(p, field, prefix) {
    if (p[prefix + "_status"] === "lower_bound") return money(p[prefix + "_lower_bound"]) + "+";
    if (p[field] == null) return "Unavailable";
    const moe = p[prefix + "_moe90"];
    const wide = moe > p[field] / 2 ? " · wide margin" : "";
    return money(p[field]) + (moe == null ? " · MOE unavailable" : " ± " + money(moe)) + wide;
  }

  function medianPrefix(key) {
    if (key === "median_gross_rent_monthly") return "rent";
    if (key === "median_household_income") return "income";
    return null;
  }

  function fill(p, scenario) {
    const key = select.value, m = measures[key];
    if (key === "budget") return budgetCategories[comparison(p,scenario)][0];
    const prefix = medianPrefix(key);
    if (prefix && (p[prefix + "_status"] === "lower_bound" ||
        (p[key] != null && p[prefix + "_moe90"] > p[key]/2))) return uncertain;
    if (p[key] == null) return absent;
    return m.colors[m.cuts.filter(c => p[key] > c).length];
  }

  function style(f) {
    const scenario = getScenario();
    const muted = scenario.highlight && select.value !== "budget" && comparison(f.properties, scenario) !== "within";
    return {fillColor:fill(f.properties,scenario), color:"#f8f8eb", weight:.75, opacity:.95, fillOpacity:muted ? .24 : 1};
  }

  function value(p) {
    const key = select.value, m = measures[key], prefix = medianPrefix(key);
    if (key === "budget") return budgetCategories[comparison(p,getScenario())][1];
    if (prefix) return median(p,key,prefix);
    return p[key] == null ? "Unavailable" : m.format(p[key]);
  }

  function tooltip(p) {
    return `<div class="hover-card"><b>Tract ${esc(p.ctlabel)} · ${esc(p.ntaname)}</b>
      <small>${esc(p.boroname)} · ${esc(p.geoid)}</small>${esc(measures[select.value].name)} <strong>${esc(value(p))}</strong></div>`;
  }

  function profile(p) {
    const scenario = getScenario();
    const transport = scenario.combined ? p.est_monthly_transport_usd : 0;
    const rent = p.rent_status === "lower_bound" ? p.rent_lower_bound : p.median_gross_rent_monthly;
    let spending = "Cost estimate unavailable";
    if (rent != null && transport != null) {
      const cost = rent + transport;
      const prefix = p.rent_status === "lower_bound" ? "At least " : "";
      spending = prefix + money(cost) + "/mo · " + prefix.toLowerCase() + pct(cost * 1200 / scenario.income) + " of income";
    }
    const cell = (label,v) => `<dt>${label}</dt><dd>${v}</dd>`;
    const link = "https://data.census.gov/table/ACSDT5Y2024.B25064?g=140XX00US" + encodeURIComponent(p.geoid);
    return `<article class="profile"><div class="small-label">${esc(p.boroname)} · GEOID ${esc(p.geoid)}</div>
      <h3>Census tract ${esc(p.ctlabel)}</h3><div>${esc(p.ntaname)} · ${esc(p.nta2020)}</div>
      <section class="profile-budget"><b>${scenario.combined ? "Rent + transport" : "Rent only"} at ${money(scenario.income)}/year</b>
      <span>${spending}</span><strong>${budgetCategories[comparison(p,scenario)][1]} · ${scenario.limit}% ceiling</strong></section>
      <dl>${cell("Gross rent · 90% MOE",median(p,"median_gross_rent_monthly","rent"))}
      ${cell("Household income · 90% MOE",median(p,"median_household_income","income"))}
      ${cell("Rent-burdened renters",pct(p.pct_rent_burdened_30))}${cell("Renters with computed burden",num(p.rent_burden_denominator_units,0))}
      ${cell("Modeled transport / mo",money(p.est_monthly_transport_usd))}
      ${cell("Subway complexes within ½ mi",num(p.subway_complexes_within_05mi,0))}
      ${cell("Supermarkets inside / within ¼ mi",num(p.full_supermarkets,0)+" / "+num(p.full_supermarkets_within_025mi,0))}
      ${cell("Restaurants / on-premises licenses",num(p.restaurants,0)+" / "+num(p.on_premises_licenses,0))}
      ${cell("Park acres within ¼ mi",num(p.usable_park_acres_within_025mi))}
      ${cell("Open Class C / renter homes",num(p.hpd_open_class_c_2026,0)+" / "+num(p.renter_occupied_units,0))}
      ${cell("Class C per 1,000 renter homes",num(p.open_class_c_per_1k_renter_units))}</dl>
      <p class="foot">ACS 2020–24. “+” is a lower bound. The budget comparison uses the rent margin and a fixed transport scenario.</p>
      <a href="${link}" target="_blank" rel="noopener noreferrer">Verify the Census rent estimate ↗</a></article>`;
  }

  function render() {
    if (!group) return;
    const scenario = getScenario(), key = select.value, m = measures[key];
    group.setStyle(style);
    let bins;
    if (key === "budget") {
      bins = Object.values(budgetCategories);
    } else {
      bins = m.colors.map((color,i) => [color,i < 4 ? "≤ " + m.format(m.cuts[i]) : "> " + m.format(m.cuts[3])]);
      if (medianPrefix(key)) bins.push([uncertain,"Bound / wide MOE"]);
      bins.push([absent,"Unavailable"]);
    }
    byId("view-title").textContent = key === "budget" ? "Tract budget at " + money(scenario.income) : m.name;
    byId("legend-title").textContent = key === "budget" ? "Compared with your " + scenario.limit + "% ceiling" : m.name;
    byId("bins").innerHTML = bins.map(([color,label]) => `<span class="bin"><i style="background:${color}"></i>${esc(label)}</span>`).join("");
    byId("layer-note").textContent = m.note + (scenario.highlight && key !== "budget" ? " Faded tracts lack a confirmed fit." : "");
    byId("budget-view").setAttribute("aria-pressed", String(key === "budget"));
    const counts = {within:0,above:0,uncertain:0,unavailable:0};
    for (const f of visible) counts[comparison(f.properties,scenario)]++;
    byId("budget-count").textContent = `${counts.within} within · ${counts.above} above · ${counts.uncertain} uncertain · ${counts.unavailable} unavailable`;
    byId("tract-scope").textContent = `${visible.length.toLocaleString()} tracts · ${parentCode ? visible[0].properties.ntaname : "All five boroughs"}`;
    group.eachLayer(shape => {
      if (shape.isPopupOpen()) {shape.getPopup().update(); fitCard(shape.getPopup());}
      if (shape.isTooltipOpen()) shape.getTooltip().update();
    });
  }

  function close() {
    if (group) map.removeLayer(group);
    group = null;
  }

  function show(code, zoom) {
    close();
    parentCode = byParent.has(code) ? code : "";
    visible = parentCode ? byParent.get(parentCode) : source.features;
    group = L.geoJSON(visible,{
      style,
      onEachFeature(f,shape) {
        shape.bindTooltip(() => tooltip(f.properties),{sticky:true,opacity:1});
        shape.bindPopup(() => profile(f.properties),{minWidth:235,maxWidth:330,maxHeight:300,autoPan:false});
        shape.on("popupopen",({popup})=>{shape.closeTooltip();fitCard(popup);});
      }
    }).addTo(map);
    if (zoom) map.fitBounds(group.getBounds(),{padding:[18,18],maxZoom:14,animate:false});
    render();
  }

  select.onchange = render;
  return {
    get enabled(){return group !== null;}, show, close, render,
    budget(){select.value = "budget";render();},
    info(code) {
      const children = byParent.get(code) || [];
      const censored = children.some(f=>f.properties.rent_status==="lower_bound" || f.properties.income_status==="lower_bound");
      return {count:children.length,censored};
    }
  };
}
