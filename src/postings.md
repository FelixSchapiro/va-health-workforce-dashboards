---
title: Job postings
style: style.css
---

```js
import {asOf, empty} from "./components/util.js";
const sectors = FileAttachment("data/indeed_sectors.csv").csv({typed: true});
const regions = FileAttachment("data/indeed_regions.csv").csv({typed: true});
const log = FileAttachment("data/refresh_log.json").json();
```

# Are employers still looking for health workers?

```js
display(asOf(log, "indeed"));
const fChg = (v) => v == null ? "—" : `${v >= 100 ? "+" : "−"}${Math.abs(Math.round(v - 100))}%`;
const fDate = d3.utcFormat("%B %-d, %Y");
const ALL = "All jobs";
const LABEL = {"Nursing": "Nursing", "Physicians & Surgeons": "Physicians and surgeons", "Personal Care & Home Health": "Personal care and home health", "Therapy": "Therapy", "Pharmacy": "Pharmacy", "Dental": "Dental", "Medical Technician": "Medical technicians", "Medical Information": "Medical records and coding", [ALL]: "All jobs"};
const label = (s) => LABEL[s] ?? s;
const last = d3.max(sectors, (d) => d.date);
const latestOf = (rows, key) => d3.rollups(rows, (v) => {
  v.sort((a, b) => a.date - b.date);
  const now = v.at(-1), ago = v.find((d) => +d.date >= +d3.utcDay.offset(now.date, -364));
  return {key: key(now), index: now.index, yearAgo: ago?.index, date: now.date};
}, key).map(([, d]) => d);
const sectorNow = latestOf(sectors, (d) => d.series).sort((a, b) => b.index - a.index);
const all = sectorNow.find((d) => d.key === ALL), nursing = sectorNow.find((d) => d.key === "Nursing"), phys = sectorNow.find((d) => d.key === "Physicians & Surgeons");
const states = regions.filter((d) => d.kind === "State"), metros = regions.filter((d) => d.kind === "Metro area");
const stateNow = latestOf(states, (d) => d.area).sort((a, b) => b.index - a.index);
// End-of-line labels, nudged apart so close values don't overlap (about 13px apart on a 340px chart)
const stateLabels = (() => {
  const gap = (d3.max(states, (d) => d.index) - d3.min(states, (d) => d.index)) * 13 / 270;
  const out = stateNow.map((d) => ({...d, labelY: d.index})).sort((a, b) => a.index - b.index);
  for (let i = 1; i < out.length; i++) out[i].labelY = Math.max(out[i].labelY, out[i - 1].labelY + gap);
  return out;
})();
const va = stateNow.find((d) => d.key === "Virginia");
const vaRank = stateNow.findIndex((d) => d.key === "Virginia") + 1;
```

```js
display(all && nursing ? html`<p class="lede">Across the US, Indeed had <b>${fChg(nursing.index)}</b> nursing job postings compared with February 2020, against ${fChg(all.index)} for all jobs. ${phys ? html`Postings for physicians and surgeons are at <b>${fChg(phys.index)}</b>. ` : ""}${va ? html`In Virginia, postings for all jobs are at ${fChg(va.index)}, ${vaRank === 1 ? "the highest" : `number ${vaRank}`} of ${stateNow.length} in the region.` : ""}</p>` : empty());
```

<div class="card">
  <h2>Health job postings against their February 2020 level</h2>
  <h3>United States, ${last ? fDate(last) : ""}. Each bar is the change in postings since February 1, 2020; the figure after it is the change over the past year.</h3>
  ${sectorNow.length ? resize((width) => { const narrow = width < 640; return Plot.plot({
    width, height: (narrow ? 50 : 34) * sectorNow.length + 40,
    marginLeft: narrow ? 8 : 230, marginRight: narrow ? 16 : 150, marginTop: narrow ? 20 : 10,
    x: {label: "Change since February 2020", tickFormat: (v) => `${v > 0 ? "+" : ""}${v}%`, grid: true, ticks: 5},
    y: {label: null, domain: sectorNow.map((d) => d.key), tickFormat: label, axis: narrow ? null : "left"},
    marks: [
      narrow ? Plot.text(sectorNow, {y: "key", text: (d) => `${label(d.key)}: ${fChg(d.index)}${d.yearAgo ? ` (past year ${d3.format("+.0%")(d.index / d.yearAgo - 1)})` : ""}`, frameAnchor: "left", textAnchor: "start", dy: -16, fontSize: 12, fill: "currentColor"}) : null,
      Plot.barX(sectorNow, {y: "key", x: (d) => d.index - 100, fill: (d) => d.key === ALL ? "var(--theme-foreground-muted)" : d.index >= 100 ? "var(--theme-foreground-focus)" : "var(--theme-red)", insetTop: narrow ? 18 : 5, insetBottom: narrow ? 8 : 5}),
      narrow ? null : Plot.text(sectorNow, {y: "key", x: (d) => Math.max(0, d.index - 100), text: (d) => `${fChg(d.index)}${d.yearAgo ? `   past year ${d3.format("+.0%")(d.index / d.yearAgo - 1)}` : ""}`, textAnchor: "start", dx: 6, fontSize: 11, fill: "currentColor"}),
      Plot.ruleX([0])
    ]
  }); }) : empty()}
</div>

```js
const sectorPick = view(Inputs.select(sectorNow.map((d) => d.key).filter((k) => k !== ALL), {label: "Health job type", value: "Nursing", format: label}));
```

<div class="card">
  <h2>${label(sectorPick)} postings compared with all jobs</h2>
  <h3>United States, weekly. 100 is the level on February 1, 2020.</h3>
  ${(() => {
    const data = sectors.filter((d) => d.series === sectorPick || d.series === ALL);
    if (!data.length) return empty();
    return resize((width) => Plot.plot({
      width, height: 320, marginLeft: 40,
      x: {label: null}, y: {label: "Index (Feb 2020 = 100)", grid: true},
      color: {legend: true, domain: [label(sectorPick), "All jobs"], range: ["var(--theme-foreground-focus)", "var(--theme-foreground-faint)"]},
      marks: [
        Plot.ruleY([100], {stroke: "var(--theme-foreground-muted)", strokeDasharray: "4,3"}),
        Plot.lineY(data, {x: "date", y: "index", stroke: (d) => label(d.series), strokeWidth: 2}),
        Plot.tip(data, Plot.pointerX({x: "date", y: "index", title: (d) => `${label(d.series)}\n${fDate(d.date)}: ${d.index.toFixed(0)}`}))
      ]
    }));
  })()}
</div>

<div class="card">
  <h2>Virginia and its neighbors, all job postings</h2>
  <h3>Weekly since 2020, Virginia in blue. 100 is the level on February 1, 2020. Indeed does not publish health job types by state.</h3>
  ${states.length ? resize((width) => Plot.plot({
    width, height: 340, marginLeft: 40, marginRight: width < 640 ? 10 : 140,
    x: {label: null}, y: {label: "Index (Feb 2020 = 100)", grid: true},
    marks: [
      Plot.ruleY([100], {stroke: "var(--theme-foreground-muted)", strokeDasharray: "4,3"}),
      Plot.lineY(states.filter((d) => d.area !== "Virginia"), {x: "date", y: "index", z: "area", stroke: "var(--theme-foreground-faint)", strokeWidth: 1.2}),
      Plot.lineY(states.filter((d) => d.area === "Virginia"), {x: "date", y: "index", stroke: "var(--theme-foreground-focus)", strokeWidth: 2.5}),
      width < 640 ? null : Plot.text(stateLabels, {x: "date", y: "labelY", text: (d) => `${d.key} ${d.index.toFixed(0)}`, textAnchor: "start", dx: 6, fontSize: 11, fill: (d) => d.key === "Virginia" ? "var(--theme-foreground-focus)" : "var(--theme-foreground-muted)"}),
      Plot.tip(states, Plot.pointer({x: "date", y: "index", title: (d) => `${d.area}\n${fDate(d.date)}: ${d.index.toFixed(0)}`}))
    ]
  })) : empty()}
</div>

```js
const metroNow = latestOf(metros, (d) => d.area).sort((a, b) => b.index - a.index);
```

<div class="card">
  <h2>Virginia metro areas, all job postings</h2>
  <h3>Change since February 1, 2020, as of ${last ? fDate(last) : ""}. Metro areas that cross state lines include their out-of-state parts.</h3>
  ${metroNow.length ? resize((width) => { const narrow = width < 640; return Plot.plot({
    width, height: (narrow ? 46 : 28) * metroNow.length + 40,
    marginLeft: narrow ? 8 : 300, marginRight: 60, marginTop: narrow ? 20 : 10,
    x: {label: "Change since February 2020", tickFormat: (v) => `${v > 0 ? "+" : ""}${v}%`, grid: true, ticks: 5},
    y: {label: null, domain: metroNow.map((d) => d.key), axis: narrow ? null : "left"},
    marks: [
      narrow ? Plot.text(metroNow, {y: "key", text: (d) => `${d.key}: ${fChg(d.index)}`, frameAnchor: "left", textAnchor: "start", dy: -14, fontSize: 12, fill: "currentColor"}) : null,
      Plot.barX(metroNow, {y: "key", x: (d) => d.index - 100, fill: (d) => d.index >= 100 ? "var(--theme-foreground-focus)" : "var(--theme-red)", insetTop: narrow ? 16 : 4, insetBottom: narrow ? 8 : 4}),
      narrow ? null : Plot.text(metroNow, {y: "key", x: (d) => Math.max(0, d.index - 100), text: (d) => fChg(d.index), textAnchor: "start", dx: 6, fontSize: 11, fill: "currentColor"}),
      Plot.ruleX([0])
    ]
  }); }) : empty()}
</div>

Source: Indeed Hiring Lab Job Postings Index, used under a Creative Commons Attribution 4.0 license. Each reading is a seven-day average of seasonally adjusted postings on Indeed, set to 100 on February 1, 2020. It shows how postings have moved, not how many jobs are open, and only counts jobs advertised on Indeed. Job types are Indeed's own groupings of job titles.
