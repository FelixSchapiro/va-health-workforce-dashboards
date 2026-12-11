---
title: Nursing home staffing
style: style.css
---

```js
import {asOf, empty} from "./components/util.js";
const raw = FileAttachment("data/nursing_homes.csv").csv({typed: true});
const log = FileAttachment("data/refresh_log.json").json();
```

# How stable is nursing home staffing in Virginia?

```js
display(asOf(log, "nursing_homes"));
const homes = raw.filter((d) => d.provider_name);
const turnover = homes.filter((d) => d.total_turnover_pct != null);
const medTurn = d3.median(turnover, (d) => d.total_turnover_pct);
const medRn = d3.median(homes, (d) => d.rn_turnover_pct);
const medHours = d3.median(homes, (d) => d.total_nurse_hours_per_resident);
```

```js
display(homes.length ? html`<p class="lede">At the typical Virginia nursing home, <b>${d3.format(".0f")(medTurn)}%</b> of nursing staff left in a year, and each resident got <b>${d3.format(".2f")(medHours)}</b> hours of nursing care a day.</p>` : empty());
```

<div class="grid grid-cols-3">
  <div class="card"><h2>Nursing homes</h2><div class="big">${homes.length ? d3.format(",")(homes.length) : "—"}</div><div class="sub">certified by CMS in Virginia</div></div>
  <div class="card"><h2>Median staff turnover</h2><div class="big">${medTurn != null ? d3.format(".0f")(medTurn) + "%" : "—"}</div><div class="sub">all nursing staff, past year</div></div>
  <div class="card"><h2>Median RN turnover</h2><div class="big">${medRn != null ? d3.format(".0f")(medRn) + "%" : "—"}</div><div class="sub">registered nurses, past year</div></div>
</div>

<div class="grid grid-cols-2">
  <div class="card">
    <h2>Turnover across facilities</h2>
    <h3>Number of nursing homes by yearly nursing staff turnover</h3>
    ${turnover.length ? resize((width) => Plot.plot({
      width, height: 260, x: {label: "Nursing staff turnover (%)"}, y: {grid: true, label: "Nursing homes"},
      marks: [Plot.rectY(turnover, Plot.binX({y: "count"}, {x: "total_turnover_pct", tip: true})), Plot.ruleY([0])]
    })) : ""}
  </div>
  <div class="card">
    <h2>Staffing and turnover</h2>
    <h3>Each dot is a nursing home</h3>
    ${turnover.length ? resize((width) => Plot.plot({
      width, height: 260, grid: true,
      x: {label: "Nurse hours per resident per day"}, y: {label: "Nursing staff turnover (%)"},
      marks: [Plot.dot(turnover, {x: "total_nurse_hours_per_resident", y: "total_turnover_pct", r: 3, fillOpacity: 0.6, fill: "currentColor", tip: true, title: (d) => `${d.provider_name}, ${d.city}`})]
    })) : ""}
  </div>
</div>

<div class="card">
  <h2>Highest turnover</h2>

```js
const search = view(Inputs.search(homes, {placeholder: "Search by name, city or county"}));
```

```js
display(homes.length ? Inputs.table(search, {
  columns: ["provider_name", "city", "county", "certified_beds", "overall_rating", "total_nurse_hours_per_resident", "total_turnover_pct", "rn_turnover_pct"],
  header: {provider_name: "Nursing home", city: "City", county: "County", certified_beds: "Beds", overall_rating: "Stars", total_nurse_hours_per_resident: "Nurse hrs/resident/day", total_turnover_pct: "Staff turnover %", rn_turnover_pct: "RN turnover %"},
  sort: "total_turnover_pct", reverse: true, select: false
}) : empty());
```

</div>

Source: CMS Care Compare, Nursing Home Provider Information, updated monthly.
