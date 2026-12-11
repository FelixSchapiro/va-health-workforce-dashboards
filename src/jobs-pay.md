---
title: Jobs and pay
style: style.css
---

```js
import {asOf, empty, GROUPS, GROUP_LIST} from "./components/util.js";
const oews = FileAttachment("data/oews.csv").csv({typed: true});
const metro = FileAttachment("data/oews_metro.csv").csv({typed: true});
const seps = FileAttachment("data/occ_separations.csv").csv({typed: true});
const log = FileAttachment("data/refresh_log.json").json();
```

# How does Virginia pay its health workforce?

```js
display(asOf(log, "oews"));
const us = new Map(oews.filter((d) => d.area === "United States").map((d) => [d.soc, d]));
const sep = new Map(seps.map((d) => [d.soc, d]));
const all = oews.filter((d) => d.area === "Virginia").map((d) => {
  const u = us.get(d.soc), s = sep.get(d.soc);
  const median = d.annual_median_wage, usMedian = u?.annual_median_wage;
  return {
    occupation: d.occupation, soc: d.soc, group: GROUPS[d.soc] ?? "Other",
    employment: d.employment, median, usMedian, mean: d.annual_mean_wage,
    p10: d.p10, p25: d.p25, p75: d.p75, p90: d.p90, lq: d.location_quotient,
    gap: median && usMedian ? median / usMedian - 1 : null,
    growth: d.p10 && d.p90 ? d.p90 / d.p10 - 1 : null,
    sepRate: s?.separations_rate, exitRate: s?.exit_rate, transferRate: s?.transfer_rate,
    leavers: s?.separations_rate != null && d.employment ? d.employment * s.separations_rate / 100 : null
  };
});
const fmt$ = d3.format("$,.0f"), fmtN = d3.format(",.0f"), fmtPct = (v) => v == null ? "—" : d3.format("+.0%")(v);
```

```js
const below = all.filter((d) => d.gap != null && d.gap < 0);
const widest = d3.greatest(all.filter((d) => d.growth != null), (d) => d.growth);
display(all.length ? html`<p class="lede">The typical worker in Virginia earns less than the national median in <b>${below.length}</b> of ${all.filter((d) => d.gap != null).length} health occupations tracked here.${widest ? html` Pay rises most from entry level to the most experienced for <b>${widest.occupation.toLowerCase()}</b>, where the top tenth earn <b>${d3.format(".1f")(widest.p90 / widest.p10)} times</b> what the bottom tenth earn.` : ""}</p>` : empty());
```

<div class="grid grid-cols-2" style="grid-auto-rows: auto;">

```js
const group = view(Inputs.select(GROUP_LIST, {label: "Occupation group"}));
```

```js
const sortBy = view(Inputs.select(new Map([["Median pay", "median"], ["Virginia jobs", "employment"], ["Pay gap with the US", "gap"], ["Pay growth over a career", "growth"], ["Share leaving each year", "sepRate"]]), {label: "Sort by"}));
```

</div>

```js
const rows = all.filter((d) => group === "All groups" || d.group === group)
  .sort((a, b) => (sortBy === "gap" ? (a.gap ?? 9) - (b.gap ?? 9) : (b[sortBy] ?? -1) - (a[sortBy] ?? -1)));
const hasLadder = rows.some((d) => d.p10 != null);
```

<div class="card">
  <h2>Pay from entry level to most experienced, in Virginia</h2>
  <h3>Each row runs from the lowest-paid tenth of workers to the highest-paid tenth. Most people start near the left end and move right as they gain experience. The pay scale doubles at each gridline, so low- and high-paid jobs are equally easy to read.</h3>
  <div class="ladder-key">
    <span><svg width="22" height="12"><line x1="1" x2="21" y1="6" y2="6" stroke="var(--theme-foreground-faint)" stroke-width="2"/></svg>Bottom to top tenth</span>
    <span><svg width="22" height="12"><rect x="1" y="1" width="20" height="10" fill="var(--theme-foreground-focus)" fill-opacity="0.25"/></svg>Middle half</span>
    <span><svg width="12" height="12"><circle cx="6" cy="6" r="5" fill="var(--theme-foreground-focus)"/></svg>Virginia median</span>
    <span><svg width="8" height="14"><line x1="4" x2="4" y1="1" y2="13" stroke="var(--theme-red)" stroke-width="2.5"/></svg>US median</span>
  </div>
  ${rows.length ? resize((width) => {
    const narrow = width < 640;
    const lo = d3.min(rows, (d) => d.p10 ?? d.median ?? d.usMedian);
    const hi = d3.max(rows, (d) => d.p90 ?? d.median ?? d.usMedian);
    const domain = [lo * 0.92, hi * 1.06];
    const steps = hi / lo > 6 ? [25e3, 50e3, 100e3, 200e3, 400e3, 800e3] : [20e3, 30e3, 40e3, 50e3, 60e3, 80e3, 100e3, 125e3, 150e3, 200e3, 250e3, 300e3, 400e3];
    const ticks = steps.filter((t) => t >= domain[0] && t <= domain[1]);
    return Plot.plot({
      width, height: (narrow ? 46 : 32) * rows.length + 40,
      marginLeft: narrow ? 8 : 260, marginRight: 24, marginTop: narrow ? 18 : 10,
      x: {type: "log", domain, ticks, tickFormat: "$~s", grid: true, label: "Yearly pay ($) →", labelArrow: false},
      y: {label: null, domain: rows.map((d) => d.occupation), axis: narrow ? null : "left"},
      marks: [
        narrow ? Plot.text(rows, {y: "occupation", text: "occupation", frameAnchor: "left", textAnchor: "start", dy: -15, fontSize: 12, fill: "currentColor"}) : null,
        hasLadder ? Plot.ruleY(rows, {y: "occupation", x1: "p10", x2: "p90", stroke: "var(--theme-foreground-faint)", strokeWidth: 2}) : null,
        hasLadder ? Plot.barX(rows, {y: "occupation", x1: "p25", x2: "p75", fill: "var(--theme-foreground-focus)", fillOpacity: 0.25, insetTop: narrow ? 14 : 8, insetBottom: narrow ? 14 : 8}) : null,
        Plot.dot(rows, {y: "occupation", x: "median", fill: "var(--theme-foreground-focus)", r: 5}),
        Plot.tickX(rows, {y: "occupation", x: "usMedian", stroke: "var(--theme-red)", strokeWidth: 2.5, insetTop: narrow ? 12 : 6, insetBottom: narrow ? 12 : 6}),
        Plot.tip(rows, Plot.pointerY({y: "occupation", x: "median", title: (d) => [
          d.occupation,
          `Bottom tenth: ${d.p10 ? fmt$(d.p10) : "not published"}`,
          `Middle half: ${d.p25 ? fmt$(d.p25) : "—"} to ${d.p75 ? fmt$(d.p75) : "—"}`,
          `Virginia median: ${d.median ? fmt$(d.median) : "—"}`,
          `Top tenth: ${d.p90 ? fmt$(d.p90) : "not published (very high)"}`,
          `US median: ${d.usMedian ? fmt$(d.usMedian) : "—"}`
        ].join("\n")}))
      ]
    });
  }) : empty()}
</div>

## One occupation up close

```js
const pick = view(Inputs.select(all.map((d) => d.occupation).sort(), {label: "Occupation", value: all.some((d) => d.occupation === "Registered nurses") ? "Registered nurses" : undefined}));
```

```js
const o = all.find((d) => d.occupation === pick);
const regionName = (n) => n.startsWith("Washington DC") ? "Northern Virginia (DC metro)" : n.replace("(nonmetro)", "(rural areas)");
const m = metro.filter((d) => d.occupation === pick && d.annual_median_wage != null).map((d) => ({...d, area: regionName(d.area)})).sort((a, b) => b.annual_median_wage - a.annual_median_wage);
const hi = m[0], lo = m[m.length - 1];
```

```js
display(o ? html`<div class="grid grid-cols-4">
  <div class="card"><h2>Median pay in Virginia</h2><div class="big">${o.median ? fmt$(o.median) : "—"}</div><div class="sub">${o.gap != null ? html`${fmtPct(o.gap)} compared with the US median of ${fmt$(o.usMedian)}` : ""}</div></div>
  <div class="card"><h2>Career pay range</h2><div class="big">${o.p10 && o.p90 ? `${fmt$(o.p10)} to ${fmt$(o.p90)}` : "—"}</div><div class="sub">${o.growth != null ? `The top tenth earn ${d3.format(".1f")(o.p90 / o.p10)} times the bottom tenth` : "Bottom and top tenth of earners"}</div></div>
  <div class="card"><h2>Jobs in Virginia</h2><div class="big">${o.employment ? fmtN(o.employment) : "—"}</div><div class="sub">${o.lq ? (o.lq >= 1 ? `${d3.format(".0%")(o.lq - 1)} more of these jobs per worker than the US average` : `${d3.format(".0%")(1 - o.lq)} fewer of these jobs per worker than the US average`) : ""}</div></div>
  ${o.sepRate != null ? html`<div class="card"><h2>Leaving each year</h2><div class="big">${d3.format(".1f")(o.sepRate)}%</div><div class="sub">About <b>${fmtN(o.leavers)}</b> Virginia workers a year, ${d3.format(".1f")(o.exitRate)}% leaving work altogether and ${d3.format(".1f")(o.transferRate)}% moving to another occupation (estimate from national rates)</div></div>`
  : html`<div class="card"><h2>Regional pay gap</h2><div class="big">${hi && lo && hi !== lo ? fmt$(hi.annual_median_wage - lo.annual_median_wage) : "—"}</div><div class="sub">${hi && lo && hi !== lo ? `Between the median in ${hi.area} and in ${lo.area}` : "Median pay across Virginia regions"}</div></div>`}
</div>` : empty());
```

<div class="card">
  <h2>${pick ?? "Occupation"}: median pay by region of Virginia</h2>
  <h3>The red line is the statewide median. Regions where BLS doesn't publish a figure are left out.</h3>
  ${m.length ? resize((width) => { const narrow = width < 640; return Plot.plot({
    width, height: (narrow ? 44 : 28) * m.length + 40, marginLeft: narrow ? 8 : 240, marginRight: 24, marginTop: narrow ? 18 : 10,
    x: {label: "Median yearly pay ($)", grid: true, tickFormat: "$~s", nice: true, ticks: narrow ? 4 : undefined},
    y: {label: null, domain: m.map((d) => d.area), axis: narrow ? null : "left"},
    marks: [
      narrow ? Plot.text(m, {y: "area", text: "area", frameAnchor: "left", textAnchor: "start", dy: -14, fontSize: 12, fill: "currentColor"}) : null,
      o?.median ? Plot.ruleX([o.median], {stroke: "var(--theme-red)", strokeWidth: 2}) : null,
      o?.median ? Plot.link(m, {y1: "area", y2: "area", x1: () => o.median, x2: "annual_median_wage", stroke: "var(--theme-foreground-faint)"}) : null,
      Plot.dot(m, {y: "area", x: "annual_median_wage", fill: "var(--theme-foreground-focus)", r: 6, tip: {format: {x: "$,.0f"}}})
    ]
  }); }) : empty("Pay by region arrives with the next refresh.")}
</div>

## Who leaves each occupation

```js
const sepRows = rows.filter((d) => d.sepRate != null).flatMap((d) => [
  {occupation: d.occupation, kind: "Leave the workforce", rate: d.exitRate, total: d.sepRate},
  {occupation: d.occupation, kind: "Move to another occupation", rate: d.transferRate, total: d.sepRate}
]);
const sepOrder = rows.filter((d) => d.sepRate != null).sort((a, b) => b.sepRate - a.sepRate).map((d) => d.occupation);
```

```js
display(sepRows.length ? html`<div class="grid grid-cols-2">
  <div class="card">
    <h2>Share of workers who leave each year</h2>
    <h3>National averages from BLS projections, split by why they leave</h3>
    ${resize((width) => Plot.plot({
      width, height: 28 * sepOrder.length + 60, marginLeft: 260,
      x: {label: "Percent of workers per year", grid: true},
      y: {label: null, domain: sepOrder},
      color: {legend: true, range: ["var(--theme-foreground-focus)", "#f2a541"]},
      marks: [Plot.barX(sepRows, {y: "occupation", x: "rate", fill: "kind", tip: true}), Plot.ruleX([0])]
    }))}
  </div>
  <div class="card">
    <h2>Estimated Virginia workers to replace each year</h2>
    <h3>Virginia jobs times the national rate of leaving, before any growth in demand</h3>
    ${resize((width) => Plot.plot({
      width, height: 28 * sepOrder.length + 60, marginLeft: 260,
      x: {label: "Workers per year", grid: true, tickFormat: "~s"},
      y: {label: null, domain: rows.filter((d) => d.leavers).sort((a, b) => b.leavers - a.leavers).map((d) => d.occupation)},
      marks: [Plot.barX(rows.filter((d) => d.leavers), {y: "occupation", x: "leavers", fill: "#f2a541", tip: {format: {x: ",.0f"}}}), Plot.ruleX([0])]
    }))}
  </div>
</div>` : html`<div class="card empty">Turnover by occupation will appear here once the BLS projections file can be downloaded by the nightly refresh. Turnover by sector and age is on the <a href="./careers">Careers and turnover</a> page.</div>`);
```

<div class="card">
  <h2>All occupations</h2>

```js
display(rows.length ? Inputs.table(rows, {
  columns: ["occupation", "group", "employment", "p10", "median", "p90", "usMedian", "gap", "lq", "sepRate"],
  header: {occupation: "Occupation", group: "Group", employment: "Virginia jobs", p10: "Entry (bottom tenth)", median: "Virginia median", p90: "Experienced (top tenth)", usMedian: "US median", gap: "Virginia vs US", lq: "Concentration vs US", sepRate: "Leave each year"},
  format: {employment: fmtN, p10: (v) => v ? fmt$(v) : "—", median: (v) => v ? fmt$(v) : "—", p90: (v) => v ? fmt$(v) : "—", usMedian: (v) => v ? fmt$(v) : "—", gap: fmtPct, lq: (v) => v ? d3.format(".2f")(v) : "—", sepRate: (v) => v == null ? "—" : d3.format(".1f")(v) + "%"},
  select: false
}) : empty());
```

</div>

Sources: BLS Occupational Employment and Wage Statistics (May estimates, published each spring) for pay, jobs and regional pay. BLS Employment Projections for the share of workers leaving each occupation (national). Concentration above 1 means Virginia has more of these jobs per worker than the US. Pay percentiles show the spread of pay at one point in time, which is the best public stand-in for pay growth over a career. The Careers and turnover page follows actual workers by age.
