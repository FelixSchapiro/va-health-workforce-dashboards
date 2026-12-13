---
title: Future shortages
style: style.css
---

```js
import {asOf, empty} from "./components/util.js";
const raw = FileAttachment("data/hrsa_projections.csv").csv({typed: true});
const defsRaw = FileAttachment("data/hrsa_projection_definitions.csv").csv({typed: true});
const log = FileAttachment("data/refresh_log.json").json();
```

# Will Virginia have enough health workers?

```js
display(asOf(log, "hrsa_projections"));
const fPct = d3.format(".0%"), f0 = d3.format(",.0f");
const GROUP_LABEL = {"All Health Workforce": "Nurses, physicians and other clinicians", "Allied Health": "Allied health", "Behavioral Health": "Behavioral health", "Long-Term Care": "Long-term care", "Oral Health": "Dental", "Primary Care": "Primary care", "Women's Health": "Women's health"};
const defs = new Map(defsRaw.map((d) => [d.Profession, d["Profession Definition"]]));
const rows = raw.filter((d) => d.State === "Virginia" && (d.Rurality ?? "Total") === "Total" && d.Demand != null)
  .map((d) => ({year: d.Year, group: GROUP_LABEL[d["Profession Group"]] ?? d["Profession Group"], profession: d.Profession, definition: defs.get(d.Profession), supply: d.Supply, demand: d.Demand, adequacy: d["Percent Adequacy"] ?? (d.Supply != null && d.Demand ? d.Supply / d.Demand : null)}));
const years = [...new Set(rows.map((d) => d.year))].sort((a, b) => a - b);
const thisYear = new Date().getFullYear();
const startYear = years.includes(thisYear) ? thisYear : years[0];
const endYear = years.at(-1);
const groups = [...new Set(rows.filter((d) => d.supply != null).map((d) => d.group))];
// One row per profession comparing the start and end years
const byProf = d3.groups(rows, (d) => d.profession).map(([profession, v]) => {
  const a = v.find((d) => d.year === startYear), b = v.find((d) => d.year === endYear);
  return a && b ? {profession, group: a.group, definition: a.definition, startAdequacy: a.adequacy, endAdequacy: b.adequacy, startDemand: a.demand, endDemand: b.demand, endSupply: b.supply, demandGrowth: b.demand / a.demand - 1, gap: b.supply != null ? b.supply - b.demand : null} : null;
}).filter(Boolean);
const withSupply = byProf.filter((d) => d.endAdequacy != null);
const short = withSupply.filter((d) => d.endAdequacy < 0.95);
const keyRow = (name) => byProf.find((d) => d.profession === name);
const phys = keyRow("All Physicians"), rn = keyRow("Registered Nurses"), pcp = keyRow("All Primary Care Physicians");
```

```js
display(withSupply.length ? html`<p class="lede">By ${endYear}, HRSA projects Virginia will have fewer workers than it needs in <b>${short.length} of ${withSupply.length}</b> occupations it models, counting a shortfall as less than 95% of demand.${phys?.endAdequacy ? html` Supply would cover <b>${fPct(phys.endAdequacy)}</b> of the demand for physicians` : ""}${pcp?.endAdequacy ? html`, <b>${fPct(pcp.endAdequacy)}</b> for primary care physicians` : ""}${rn?.endAdequacy ? html` and <b>${fPct(rn.endAdequacy)}</b> for registered nurses` : ""}.</p>` : empty());
```

```js
const groupPick = view(Inputs.select(groups, {label: "Workforce area", value: groups[0]}));
```

<div class="card">
  <h2>Share of projected demand that supply would meet</h2>
  <h3>${groupPick}, ${startYear} (open circle) to ${endYear} (arrow). 100% means enough workers.</h3>
  ${(() => {
    const list = withSupply.filter((d) => d.group === groupPick).sort((a, b) => a.endAdequacy - b.endAdequacy);
    if (!list.length) return empty("HRSA does not publish supply projections for this area.");
    return resize((width) => { const narrow = width < 640; return Plot.plot({
      width, height: (narrow ? 44 : 26) * list.length + 50,
      marginLeft: narrow ? 8 : 300, marginRight: 50, marginTop: narrow ? 18 : 10,
      x: {label: "Supply as a share of demand", tickFormat: ".0%", grid: true, domain: [0, Math.max(1.5, d3.max(list, (d) => Math.max(d.startAdequacy ?? 0, d.endAdequacy)))], ticks: narrow ? 4 : undefined},
      y: {label: null, domain: list.map((d) => d.profession), axis: narrow ? null : "left"},
      marks: [
        Plot.ruleX([1], {stroke: "var(--theme-foreground-muted)", strokeDasharray: "4,3"}),
        narrow ? Plot.text(list, {y: "profession", text: "profession", frameAnchor: "left", textAnchor: "start", dy: -14, fontSize: 12, fill: "currentColor"}) : null,
        Plot.arrow(list.filter((d) => d.startAdequacy != null), {y: "profession", x1: "startAdequacy", x2: "endAdequacy", stroke: (d) => d.endAdequacy < 0.95 ? "var(--theme-red)" : "var(--theme-foreground-focus)", strokeWidth: 2, headLength: 6, dy: narrow ? 3 : 0}),
        Plot.dot(list, {y: "profession", x: "startAdequacy", r: 3.5, stroke: "currentColor", fill: "var(--theme-background)", dy: narrow ? 3 : 0}),
        Plot.text(list, {y: "profession", x: "endAdequacy", text: (d) => fPct(d.endAdequacy), textAnchor: (d) => d.endAdequacy >= (d.startAdequacy ?? 0) ? "start" : "end", dx: (d) => d.endAdequacy >= (d.startAdequacy ?? 0) ? 10 : -10, dy: narrow ? 3 : 0, fontSize: 11, fill: "currentColor"}),
        Plot.tip(list, Plot.pointerY({y: "profession", x: "endAdequacy", title: (d) => `${d.profession}\n${startYear}: ${d.startAdequacy != null ? fPct(d.startAdequacy) : "n/a"} of demand\n${endYear}: ${fPct(d.endAdequacy)} of demand\n${endYear} supply ${f0(d.endSupply)}, demand ${f0(d.endDemand)}`}))
      ]
    }); });
  })()}
</div>

```js
const profOptions = withSupply.filter((d) => d.group === groupPick).sort((a, b) => a.endAdequacy - b.endAdequacy).map((d) => d.profession);
const profPick = view(Inputs.select(profOptions, {label: "Occupation", value: profOptions[0]}));
```

```js
const line = rows.filter((d) => d.profession === profPick).flatMap((d) => [{year: d.year, measure: "Demand", value: d.demand}, ...(d.supply != null ? [{year: d.year, measure: "Supply", value: d.supply}] : [])]);
const info = byProf.find((d) => d.profession === profPick);
```

<div class="grid grid-cols-2">
  <div class="card">
    <h2>${profPick ?? ""}: workers available and workers needed</h2>
    <h3>Full-time equivalent workers, HRSA baseline projection</h3>
    ${line.length ? resize((width) => Plot.plot({
      width, height: 300, x: {label: null, tickFormat: "d", ticks: width < 640 ? 4 : 8}, y: {grid: true, label: "Workers", tickFormat: "~s", zero: true},
      color: {legend: true, domain: ["Supply", "Demand"], range: ["var(--theme-foreground-focus)", "var(--theme-red)"]},
      marks: [
        Plot.areaY(rows.filter((d) => d.profession === profPick && d.supply != null), {x: "year", y1: "supply", y2: "demand", fill: "var(--theme-red)", fillOpacity: 0.08}),
        Plot.line(line, {x: "year", y: "value", stroke: "measure", strokeWidth: 2}),
        Plot.tip(line, Plot.pointerX({x: "year", y: "value", title: (d) => `${d.measure}, ${d.year}: ${f0(d.value)}`}))
      ]
    })) : empty("Pick an occupation.")}
  </div>
  <div class="card">
    <h2>What HRSA counts</h2>
    ${info ? html`<p>${info.definition}</p>
    <p class="big">${info.gap != null ? `${info.gap < 0 ? "" : "+"}${f0(info.gap)}` : "—"}</p>
    <p class="sub">${info.gap != null ? (info.gap < 0 ? `workers short of demand in ${endYear}` : `workers more than demand in ${endYear}`) : ""}. Demand grows ${d3.format("+.0%")(info.demandGrowth)} from ${startYear} to ${endYear}.</p>` : empty("Pick an occupation.")}
  </div>
</div>

<div class="card">
  <h2>Where demand grows fastest</h2>
  <h3>Change in workers needed, ${startYear} to ${endYear}, every occupation HRSA models for Virginia, including those without a supply projection</h3>
  ${(() => {
    const top = [...byProf].sort((a, b) => b.demandGrowth - a.demandGrowth).slice(0, 15);
    if (!top.length) return empty();
    return resize((width) => { const narrow = width < 640; return Plot.plot({
      width, height: (narrow ? 44 : 26) * top.length + 40,
      marginLeft: narrow ? 8 : 300, marginRight: 60, marginTop: narrow ? 18 : 10,
      x: {label: "Growth in demand", tickFormat: "+.0%", grid: true, ticks: narrow ? 4 : undefined},
      y: {label: null, domain: top.map((d) => d.profession), axis: narrow ? null : "left"},
      marks: [
        narrow ? Plot.text(top, {y: "profession", text: "profession", frameAnchor: "left", textAnchor: "start", dy: -14, fontSize: 12, fill: "currentColor"}) : null,
        Plot.barX(top, {y: "profession", x: "demandGrowth", fill: "var(--theme-foreground-focus)", insetTop: narrow ? 14 : 5, insetBottom: narrow ? 12 : 5}),
        Plot.text(top, {y: "profession", x: "demandGrowth", text: (d) => `${d3.format("+.0%")(d.demandGrowth)}`, textAnchor: "start", dx: 4, dy: narrow ? 1 : 0, fontSize: 11, fill: "currentColor"}),
        Plot.ruleX([0])
      ]
    }); });
  })()}
</div>

Source: HRSA National Center for Health Workforce Analysis, Health Workforce Projections, Virginia baseline scenario. Figures are full-time equivalent workers. Supply as a share of demand is HRSA's "percent adequacy". HRSA updates the projections about once a year; the nightly job checks for a new release each week.
