(() => {
  "use strict";
  const byId = id => document.getElementById(id);
  const features = JSON.parse(byId("features").textContent);
  const layers = JSON.parse(byId("layer-data").textContent);
  const controls = [...document.querySelectorAll(".layer")];
  const greens = ["#e7e4b2", "#b7cf9a", "#78ae8d", "#37877b", "#155a59"];
  const reds = ["#f4e4ba", "#e5c080", "#d99859", "#b76649", "#814248"];
  const blues = ["#dfebef", "#a9cbd9", "#72a9c2", "#447e9c", "#254e70"];
  const compositeKey = "true_affordability_index";
  const rankedAreas = features.features.map(f => f.properties).filter(p => p.is_eligible);
  const cohortSize = rankedAreas.length;
  const neutral = "#bec8c2";
  const entities = new Map();
  const esc = text => String(text).replace(/[&<>"']/g, c =>
    ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const num = (value, digits = 1) => value == null ? "—" :
    Number(value).toLocaleString("en-US", {minimumFractionDigits:digits, maximumFractionDigits:digits});
  const money = value => value == null ? "—" : (value < 0 ? "−$" : "$") + num(Math.abs(value), 0);
  const pct = value => value == null ? "—" : num(value) + "%";
  const shift = value => value == null ? "—" : (value > 0 ? "+" : "") + value;
  const parts = [["Housing", "housing_score"], ["Transport", "transport_score"],
    ["Groceries", "grocery_score"], ["Dining & parks", "leisure_score"], ["Housing quality", "housing_quality_score"]];
  const incomeInput = byId("income-amount");
  const incomeSlider = byId("income-slider");
  const basis = byId("budget-basis");
  const ceiling = byId("budget-limit");
  const highlight = byId("budget-filter");
  const budget = {key:"budget", title:"Share of your income", unit:"pct", adverse:true,
    cuts:[20,30,40,50], note:"Fixed bands show spending as a share of gross income. Rent uses 2020–24 ACS estimates for existing tenants."};
  let annualIncome = incomeInput.valueAsNumber;
  let active = layers[0];

  function monthlyCost(p) {
    return p.median_gross_rent_monthly + (basis.value === "combined" ? p.est_monthly_transport_usd : 0);
  }

  function budgetShare(p) {
    return monthlyCost(p) * 1200 / annualIncome;
  }

  function fits(p) {
    return budgetShare(p) <= Number(ceiling.value);
  }

  function costLabel() {
    return basis.value === "combined" ? "Rent + transport" : "Rent only";
  }

  function measure(value) {
    if (active.unit === "usd") return money(value);
    if (active.unit === "pct") return pct(value);
    return num(value);
  }

  function palette() {
    if (active.key === compositeKey) return blues;
    return active.adverse ? reds : greens;
  }

  function style(feature) {
    const p = feature.properties;
    const value = active === budget ? budgetShare(p) : p[active.key];
    if (highlight.checked && p.is_eligible && !fits(p)) {
      return {color:"#b1bcb5", weight:0.8, dashArray:"2 3", opacity:1, fillOpacity:1, fillColor:"#f2f1e9"};
    }
    const index = active.cuts.filter(cut => value > cut).length;
    const color = palette()[index];
    return {color:"#f8f8eb", dashArray:null, weight:0.8, opacity:0.95, fillOpacity:1,
      fillColor:p.is_eligible && value != null ? color : neutral};
  }

  function heading(p) {
    return `<div class="small-label">${esc(p.boroname)} · ${esc(p.nta2020)}</div><h3>${esc(p.ntaname)}</h3>`;
  }

  function tooltip(p) {
    const start = `<div class="hover-card"><b>${esc(p.ntaname)}</b><small>${esc(p.boroname)} · ${esc(p.nta2020)}</small>`;
    if (!p.is_eligible) return start + "<span>Outside residential rankings</span></div>";
    if (active === budget) {
      return start + `<div>${costLabel()} <strong>${pct(budgetShare(p))} of income</strong></div>
        <small>${money(monthlyCost(p))}/mo at ${money(annualIncome)}/year · ${fits(p) ? "Within" : "Above"} your ${ceiling.value}% ceiling</small></div>`;
    }
    const note = active.key === "est_monthly_transport_usd" ? `<small>${esc(active.note)}</small>` : "";
    return start + `<div>${esc(active.title)} <strong>${measure(p[active.key])}</strong></div>
      <small>Composite rank #${p.true_affordability_rank} of ${cohortSize}</small><small>Rent paid ${money(p.median_gross_rent_monthly)}/mo · Rent rank #${p.rent_only_rank} of ${cohortSize} (1 = lowest)</small><small>${costLabel()} at your income: ${pct(budgetShare(p))}</small>${note}</div>`;
  }

  function profile(p) {
    const info = tractView.info(p.nta2020);
    const drill = `<button type="button" class="tract-drill" data-explore-nta="${esc(p.nta2020)}">Explore census tracts (${info.count}) →</button>`;
    const capped = info.censored ? '<p class="foot">This neighborhood approximation includes open-ended tract rent or income values. Inspect the tracts for the published bounds.</p>' : "";
    const start = '<article class="profile">' + heading(p) + drill + capped;
    if (!p.is_eligible) return start + "<p>Outside residential rankings. This polygon is retained for geographic context.</p></article>";
    const budgetCard = `<section class="profile-budget"><b>Your budget at ${money(annualIncome)}/year</b>
      <span>${costLabel()}: ${money(monthlyCost(p))}/mo · ${pct(budgetShare(p))}</span>
      <span>${money(annualIncome / 12 - monthlyCost(p))}/mo left before taxes and other expenses</span>
      <strong>${fits(p) ? "Within" : "Above"} your ${ceiling.value}% ceiling</strong></section>`;
    const bars = parts.map(([label, key]) => `<div class="profile-line"><span>${label}</span><span class="track"><i style="width:${p[key]}%"></i></span><b>${num(p[key],0)}</b></div>`).join("");
    const metrics = [
      ["Monthly gross rent paid", money(p.median_gross_rent_monthly)],
      ["Median household income", money(p.median_household_income)],
      ["Annual rent / local median income", pct(p.rent_to_income_pct)],
      ["Rent-burdened households", pct(p.pct_rent_burdened_30)],
      ["Modeled transport / month", money(p.est_monthly_transport_usd)],
      ["Subway complexes within ½ mi", num(p.subway_complexes_within_05mi,0)],
      ["Full supermarkets / 10k people", num(p.full_supermarkets_per_10k)],
      ["Budget / premium store share", pct(p.pct_budget_grocery_share) + " / " + pct(p.pct_premium_grocery_share)],
      ["Restaurants / 1k people", num(p.restaurants_per_1k_pop)],
      ["On-premises licenses / 1k people", num(p.on_premises_bars_per_1k_pop)],
      ["Park acres within ¼ mi", num(p.usable_park_acres_within_025mi)],
      ["Open Class C / 1k renter homes", num(p.open_class_c_per_1k_renter_units)]
    ];
    const list = metrics.map(([label,value]) => `<dt>${label}</dt><dd>${value}</dd>`).join("");
    return start + budgetCard + `<div class="profile-summary">Index ${num(p.true_affordability_index)} / 100 · Rank #${p.true_affordability_rank}</div>
      <div>Rent rank #${p.rent_only_rank} of ${cohortSize} (1 = lowest) · Shift <b>${shift(p.rank_shift_vs_rent_only)}</b></div>
      <hr>${bars}<dl>${list}</dl><div class="foot">Pillars shown on a 0–100 scale. Higher is better.</div></article>`;
  }

  const polygons = L.geoJSON(features, {
    style,
    onEachFeature(feature, shape) {
      const p = feature.properties;
      entities.set(p.nta2020, shape);
      shape.bindTooltip(() => tooltip(p), {sticky:true, direction:"auto", opacity:1});
      shape.bindPopup(() => profile(p), {minWidth:240, maxWidth:330, maxHeight:300, autoPan:false});
      shape.on({
        mouseover: () => shape.setStyle({weight:2, color:"#153f3a"}),
        mouseout: () => polygons.resetStyle(shape),
        popupopen: ({popup}) => {
          shape.closeTooltip();
          byId("select-nta").value = p.nta2020;
          fitCard(popup);
        },
        popupclose: () => {byId("select-nta").value = "";}
      });
    }
  }).addTo(atlasMap);

  function fitCard(popup) {
    const card = popup.getElement();
    card.style.translate = "";
    const box = card.getBoundingClientRect();
    const frame = atlasMap.getContainer().getBoundingClientRect();
    const dx = Math.max(0, frame.left + 6 - box.left) - Math.max(0, box.right - frame.right + 6);
    const dy = Math.max(0, frame.top + 6 - box.top) - Math.max(0, box.bottom - frame.bottom + 6);
    card.style.translate = dx + "px " + dy + "px";
    card.querySelector(".leaflet-popup-tip-container").hidden = Boolean(dx || dy);
  }

  const tractView = createTractExplorer({map:atlasMap, byId, esc, num, money, pct, fitCard,
    getScenario:()=>({income:annualIncome,limit:Number(ceiling.value),combined:basis.value==="combined",highlight:highlight.checked})});

  function geography(isTract, parent="", focus=false) {
    atlasMap.closePopup();
    byId("geo-nta").setAttribute("aria-pressed",String(!isTract));
    byId("geo-tract").setAttribute("aria-pressed",String(isTract));
    for (const id of ["nta-heading","layers","rankings-button","neutral-key"]) byId(id).hidden = isTract;
    byId("tract-tools").hidden = !isTract;
    byId("bins").classList.toggle("tract-bins",isTract);
    const finder = byId("select-nta");
    finder.options[0].text = isTract ? "All NYC tracts" : (matchMedia("(max-width:800px)").matches ? "Find an NTA…" : "Find a neighborhood…");
    finder.setAttribute("aria-label",isTract ? "Filter tracts by neighborhood" : "Find a neighborhood");
    if (isTract) {
      polygons.remove();
      byId("over-key").hidden = true;
      tractView.show(parent,focus);
    } else {
      tractView.close();
      polygons.addTo(atlasMap);
      setLayer(active.key);
    }
    finder.value = parent;
  }
  byId("geo-tract").onclick = () => {if (!tractView.enabled) geography(true);};
  byId("geo-nta").onclick = () => {if (tractView.enabled) geography(false);};
  atlasMap.getContainer().addEventListener("click",e=>{
    const drill = e.target.closest("[data-explore-nta]");
    if (drill) geography(true,drill.dataset.exploreNta,true);
  },true);

  for (const [name, coords] of [["MANHATTAN",[40.784,-73.986]],["BRONX",[40.854,-73.872]],
        ["QUEENS",[40.739,-73.817]],["BROOKLYN",[40.636,-73.947]],["STATEN ISLAND",[40.577,-74.151]]]) {
    L.marker(coords,{interactive:false, keyboard:false, icon:L.divIcon({className:"region-label",
      html:name,iconSize:[110,15],iconAnchor:[55,7]})}).addTo(atlasMap);
  }

  function fitCity() {
    atlasMap.closePopup();
    if (tractView.enabled && byId("select-nta").value) geography(true);
    atlasMap.invalidateSize({pan:false});
    atlasMap.fitBounds(polygons.getBounds(), {padding:[16,16], animate:false});
  }
  byId("zoom-in").onclick = () => atlasMap.zoomIn();
  byId("zoom-out").onclick = () => atlasMap.zoomOut();
  byId("fit").onclick = fitCity;

  function setLayer(key) {
    active = key === budget.key ? budget : layers.find(layer => layer.key === key);
    byId("budget-view").setAttribute("aria-pressed", String(active === budget));
    polygons.setStyle(style);
    controls.forEach(button => button.setAttribute("aria-pressed", button.dataset.key === key));
    byId("view-title").textContent = active === budget ? costLabel() + " at " + money(annualIncome) : active.title;
    byId("legend-title").textContent = ({score:"Score out of 100",pct:"Share of renter households (%)",
      usd:"US dollars per month",rate:"Open Class C per 1,000 renter homes"})[active.unit];
    byId("layer-note").textContent = active.note;
    if (active === budget) byId("legend-title").textContent = "Share of gross household income";
    byId("over-key").hidden = !highlight.checked;
    const colors = palette();
    const fifths = ["Bottom 20%", "20–40%", "40–60%", "60–80%", "Top 20%"];
    if (active.key === compositeKey) byId("legend-title").textContent = "Composite standing among " + cohortSize + " neighborhoods";
    byId("bins").innerHTML = colors.map((color,i) => {
      const bound = i === 4 ? "> " + measure(active.cuts[3]) : "≤ " + measure(active.cuts[i]);
      let label = active.key === compositeKey ? fifths[i] : bound;
      if (active === budget) label = ["≤20%", ">20–30%", ">30–40%", ">40–50%", ">50%"][i];
      return `<span class="bin" title="${esc(bound)}"><i style="background:${color}"></i>${esc(label)}</span>`;
    }).join("");
    const within = rankedAreas.filter(fits).length;
    const cap = annualIncome / 12 * Number(ceiling.value) / 100;
    byId("budget-count").textContent = `${within} of ${cohortSize} within ${money(cap)}/mo`;
    for (const shape of entities.values()) {
      if (shape.isPopupOpen()) shape.getPopup().update();
      if (shape.isTooltipOpen()) shape.getTooltip().update();
    }
  }

  function updateScenario() {
    if (tractView.enabled) {
      if (highlight.checked) tractView.render(); else tractView.budget();
      return;
    }
    // An active cross-layer highlight lets users explore the same amenity as income changes.
    setLayer(highlight.checked ? active.key : budget.key);
  }

  function acceptIncome(value) {
    annualIncome = value;
    incomeInput.value = String(value);
    incomeInput.setCustomValidity("");
    incomeSlider.value = String(value);
    incomeSlider.setAttribute("aria-valuetext", money(incomeSlider.valueAsNumber) + " a year");
    updateScenario();
  }

  incomeSlider.oninput = () => acceptIncome(incomeSlider.valueAsNumber);
  function commitIncome() {
    const value = incomeInput.valueAsNumber;
    if (!Number.isSafeInteger(value) || value < 1) {
      incomeInput.setCustomValidity("Enter a positive whole-dollar annual income.");
      incomeInput.reportValidity();
      return;
    }
    acceptIncome(value);
  }
  incomeInput.oninput = () => incomeInput.setCustomValidity("");
  incomeInput.onchange = commitIncome;
  incomeInput.onkeydown = e => {if (e.key === "Enter") {e.preventDefault(); commitIncome();}};
  basis.onchange = updateScenario;
  ceiling.onchange = updateScenario;
  highlight.onchange = () => tractView.enabled ? tractView.render() : setLayer(active.key);
  byId("budget-view").onclick = () => tractView.enabled ? tractView.budget() : setLayer(budget.key);
  controls.forEach(button => {button.onclick = () => setLayer(button.dataset.key);});
  function openLinkedView() {
    if (location.hash === "#tracts") geography(true);
    else {
      if (tractView.enabled) geography(false);
      setLayer(location.hash === "#budget" ? budget.key : layers[0].key);
    }
  }
  openLinkedView();
  window.addEventListener("hashchange", openLinkedView);

  function selectNta(code) {
    const shape = entities.get(code);
    if (!shape) return;
    atlasMap.fitBounds(shape.getBounds(), {maxZoom:13, padding:[25,25], animate:false});
    shape.openPopup(shape.getBounds().getCenter());
  }
  const neighborhoods = features.features.map(f => f.properties).sort((a,b) =>
    a.boroname.localeCompare(b.boroname) || a.ntaname.localeCompare(b.ntaname));
  for (const borough of [...new Set(neighborhoods.map(p => p.boroname))]) {
    const group = document.createElement("optgroup");
    group.label = borough;
    for (const p of neighborhoods.filter(p => p.boroname === borough)) group.append(new Option(p.ntaname,p.nta2020));
    byId("select-nta").append(group);
  }
  byId("select-nta").onchange = event => tractView.enabled ? geography(true,event.target.value,true) : selectNta(event.target.value);
  const finder = byId("select-nta");
  const compact = matchMedia("(max-width:800px)");
  const labelFinder = () => {finder.options[0].text = tractView.enabled ? "All NYC tracts" : (compact.matches ? "Find an NTA…" : "Find a neighborhood…");};
  labelFinder();
  compact.addEventListener("change", labelFinder);
  // Measure after the title, legend and options have their final dimensions.
  fitCity();
  new ResizeObserver(() => atlasMap.invalidateSize({pan:false})).observe(atlasMap.getContainer());

  const staticRankHeader = byId("rank-head").innerHTML;
  function ranking() {
    const mode = byId("rank-type").value;
    const candidates = highlight.checked ? rankedAreas.filter(fits) : rankedAreas.slice();
    const isBudget = mode === "budget";
    byId("rank-head").innerHTML = isBudget
      ? "<th>Neighborhood</th><th>Monthly cost</th><th>Income share</th><th>Left monthly*</th>" : staticRankHeader;
    byId("rankings").querySelector(".rank-key").hidden = isBudget;
    const scope = highlight.checked ? " Includes only areas within your ceiling." : "";
    byId("rank-description").textContent = (isBudget
      ? costLabel() + " at " + money(annualIncome) + "/year. *Remainder before taxes and other expenses."
      : "Rank 1 is the highest composite score or the lowest rent paid. Ranks are citywide.") + scope;
    const value = p => isBudget ? monthlyCost(p) : mode === "gains" ? -p.rank_shift_vs_rent_only :
      mode === "losses" ? p.rank_shift_vs_rent_only : p[mode];
    const top = candidates.sort((a,b) =>
      value(a)-value(b) || a.nta2020.localeCompare(b.nta2020)).slice(0,10);
    if (!top.length) {
      byId("rank-table").innerHTML = '<tr><td colspan="5">No neighborhoods fall within this ceiling.</td></tr>';
      return;
    }
    if (isBudget) {
      byId("rank-table").innerHTML = top.map(p => `<tr><td><button data-code="${esc(p.nta2020)}">${esc(p.ntaname)}</button></td>
        <td>${money(monthlyCost(p))}</td><td>${pct(budgetShare(p))}</td><td>${money(annualIncome / 12 - monthlyCost(p))}</td></tr>`).join("");
      return;
    }
    const cohort = cohortSize;
    function plot(p) {
      const rent = 100 * (p.rent_only_rank - 1) / (cohort - 1);
      const index = 100 * (p.true_affordability_rank - 1) / (cohort - 1);
      return `<div class="rank-track" aria-hidden="true"><i class="span" style="left:${Math.min(rent,index)}%;width:${Math.abs(rent-index)}%"></i>
        <i class="rent-dot" style="left:${rent}%"></i><i class="index-dot" style="left:${index}%"></i></div>`;
    }
    byId("rank-table").innerHTML = top.map(p => `<tr><td><button data-code="${esc(p.nta2020)}">${esc(p.ntaname)}</button></td>
      <td class="plot-cell">${plot(p)}</td><td>${p.true_affordability_rank}</td><td>${p.rent_only_rank}</td><td>${shift(p.rank_shift_vs_rent_only)}</td></tr>`).join("");
  }
  byId("rank-type").onchange = ranking;
  byId("rank-table").onclick = event => {
    const code = event.target.closest("button")?.dataset.code;
    if (code) {byId("rankings").close(); selectNta(code);}
  };
  for (const id of ["methods","rankings"]) {
    const dialog = byId(id);
    byId(id + "-button").onclick = () => {
      if (id === "rankings") {
        byId("rank-type").value = active === budget ? "budget" : "true_affordability_rank";
        ranking();
      }
      dialog.showModal();
    };
    dialog.querySelector(".close").onclick = () => dialog.close();
  }
})();
