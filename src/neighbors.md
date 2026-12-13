---
title: Virginia and its neighbors
style: style.css
---

```js
import {asOf, empty} from "./components/util.js";
const pay = FileAttachment("data/oews_states.csv").csv({typed: true});
const flows = FileAttachment("data/j2j_flows.csv").csv({typed: true});
const log = FileAttachment("data/refresh_log.json").json();
```

# How does Virginia compare with its neighbors?

```js
display(asOf(log, "oews_states"));
const f0 = d3.format(",.0f"), fUsd = d3.format("$,.0f"), fSigned = d3.format("+,.0f");
const VA = "Virginia";
const STATES = {1: "Alabama", 2: "Alaska", 4: "Arizona", 5: "Arkansas", 6: "California", 8: "Colorado", 9: "Connecticut", 10: "Delaware", 11: "District of Columbia", 12: "Florida", 13: "Georgia", 15: "Hawaii", 16: "Idaho", 17: "Illinois", 18: "Indiana", 19: "Iowa", 20: "Kansas", 21: "Kentucky", 22: "Louisiana", 23: "Maine", 24: "Maryland", 25: "Massachusetts", 26: "Michigan", 27: "Minnesota", 28: "Mississippi", 29: "Missouri", 30: "Montana", 31: "Nebraska", 32: "Nevada", 33: "New Hampshire", 34: "New Jersey", 35: "New Mexico", 36: "New York", 37: "North Carolina", 38: "North Dakota", 39: "Ohio", 40: "Oklahoma", 41: "Oregon", 42: "Pennsylvania", 44: "Rhode Island", 45: "South Carolina", 46: "South Dakota", 47: "Tennessee", 48: "Texas", 49: "Utah", 50: "Vermont", 51: "Virginia", 53: "Washington", 54: "West Virginia", 55: "Wisconsin", 56: "Wyoming"};
const NEIGHBOR_FIPS = [24, 11, 37, 47, 21, 54];
const payYear = pay[0]?.year;
const occupations = [...new Set(pay.map((d) => d.occupation))];
const ranks = occupations.map((occupation) => {
  const rows = pay.filter((d) => d.occupation === occupation && d.annual_median_wage != null).sort((a, b) => b.annual_median_wage - a.annual_median_wage);
  const va = rows.find((d) => d.state === VA), others = rows.filter((d) => d.state !== VA);
  return va && others.length ? {occupation, va: va.annual_median_wage, rank: rows.indexOf(va) + 1, of: rows.length,
    high: others[0], low: others.at(-1)} : null;
}).filter(Boolean).sort((a, b) => a.rank - b.rank || b.va - a.va);
const topHalf = ranks.filter((d) => d.rank <= Math.ceil(d.of / 2)).length;
// Job-to-job moves of health care workers (health care job to health care job, across state lines)
const hc = flows.filter((d) => d.from_industry === "Health care and social assistance" && d.from_fips !== d.to_fips)
  .map((d) => ({...d, t: d.year * 4 + d.quarter - 1}));
const lastT = d3.max(hc, (d) => d.t);
const qLabel = (t) => `Q${(t % 4) + 1} ${Math.floor(t / 4)}`;
const recent = hc.filter((d) => d.t > lastT - 4);
const ex = d3.rollups(recent, (v) => ({
  in: d3.sum(v.filter((d) => d.to_fips === 51), (d) => d.moves), out: d3.sum(v.filter((d) => d.from_fips === 51), (d) => d.moves)
}), (d) => d.to_fips === 51 ? d.from_fips : d.to_fips).map(([fips, v]) => ({fips, state: STATES[fips] ?? String(fips), ...v, net: v.in - v.out}));
const totIn = d3.sum(ex, (d) => d.in), totOut = d3.sum(ex, (d) => d.out);
```

```js
const rnRank = ranks.find((d) => d.occupation === "Registered nurses");
display(ranks.length ? html`<p class="lede">${rnRank ? html`Virginia's registered nurses earn a median <b>${fUsd(rnRank.va)}</b>, number ${rnRank.rank} of ${rnRank.of} among Virginia, its five neighbor states and DC. ` : ""}Across ${ranks.length} health occupations, Virginia pays in the top half of the region for <b>${topHalf}</b>. ${lastT ? html`In the four quarters to ${qLabel(lastT)}, <b>${f0(totIn)}</b> health care workers moved into Virginia health care jobs from other states and <b>${f0(totOut)}</b> moved the other way, a net ${totIn >= totOut ? "gain" : "loss"} of ${f0(Math.abs(totIn - totOut))}.` : ""}</p>` : empty());
```

```js
const occ = view(Inputs.select(occupations, {label: "Occupation", value: "Registered nurses"}));
```

```js
const rows = pay.filter((d) => d.occupation === occ);
const byPay = rows.filter((d) => d.annual_median_wage != null).sort((a, b) => b.annual_median_wage - a.annual_median_wage);
const byStaff = rows.filter((d) => d.per_1000_jobs != null).sort((a, b) => b.per_1000_jobs - a.per_1000_jobs);
const stateBars = (data, x, fmt, label) => resize((width) => { const narrow = width < 640; return Plot.plot({
  width, height: (narrow ? 44 : 30) * data.length + 40,
  marginLeft: narrow ? 8 : 170, marginRight: 80, marginTop: narrow ? 20 : 10,
  x: {label, grid: true, ticks: 4, tickFormat: x === "annual_median_wage" ? "$~s" : null},
  y: {label: null, domain: data.map((d) => d.state), axis: narrow ? null : "left"},
  marks: [
    narrow ? Plot.text(data, {y: "state", text: "state", frameAnchor: "left", textAnchor: "start", dy: -14, fontSize: 12, fill: "currentColor"}) : null,
    Plot.barX(data, {y: "state", x, fill: (d) => d.state === VA ? "var(--theme-foreground-focus)" : "var(--theme-foreground-faint)", insetTop: narrow ? 16 : 4, insetBottom: narrow ? 8 : 4}),
    Plot.text(data, {y: "state", x, text: (d) => fmt(d[x]), textAnchor: "start", dx: 6, dy: narrow ? 3 : 0, fontSize: 11, fill: "currentColor"}),
    Plot.ruleX([0])
  ]
}); });
```

<div class="grid grid-cols-2">
  <div class="card">
    <h2>Median pay: ${occ.toLowerCase()}</h2>
    <h3>Yearly median wage, May ${payYear ?? ""}. Virginia in blue.</h3>
    ${byPay.length ? stateBars(byPay, "annual_median_wage", fUsd, "Median yearly pay") : empty("BLS publishes no pay figures for this occupation in these states.")}
  </div>
  <div class="card">
    <h2>Staffing: ${occ.toLowerCase()}</h2>
    <h3>Workers per 1,000 jobs of all kinds, May ${payYear ?? ""}</h3>
    ${byStaff.length ? stateBars(byStaff, "per_1000_jobs", (v) => v.toFixed(1), "Per 1,000 jobs") : empty("BLS publishes no staffing figures for this occupation in these states.")}
  </div>
</div>

<div class="card">
  <h2>Where Virginia ranks on pay</h2>
  <h3>Median yearly pay, May ${payYear ?? ""}. Rank 1 is the highest-paying of Virginia, its five neighbor states and DC.</h3>
  ${ranks.length ? Inputs.table(ranks.map((d) => ({...d, rankText: `${d.rank} of ${d.of}`, highText: `${d.high.state} ${fUsd(d.high.annual_median_wage)}`, lowText: `${d.low.state} ${fUsd(d.low.annual_median_wage)}`})), {
    columns: ["occupation", "va", "rankText", "highText", "lowText"],
    header: {occupation: "Occupation", va: "Virginia", rankText: "Virginia's rank", highText: "Highest elsewhere", lowText: "Lowest elsewhere"},
    format: {va: fUsd}, align: {va: "right", rankText: "right"},
    layout: "auto", rows: ranks.length + 1, select: false
  }) : empty()}
</div>

```js
const shown = ex.filter((d) => NEIGHBOR_FIPS.includes(d.fips) || d.in + d.out >= 500).sort((a, b) => (b.in + b.out) - (a.in + a.out)).slice(0, 12);
const diverging = shown.flatMap((d) => [{state: d.state, dir: "Moved to Virginia", v: d.in}, {state: d.state, dir: "Moved from Virginia", v: -d.out}]);
```

<div class="card">
  <h2>Health care workers moving between Virginia and other states</h2>
  <h3>Moves from a health care job in one state to a health care job in another, ${lastT ? `${qLabel(lastT - 3)} to ${qLabel(lastT)}` : ""}. States with the most moves either way.</h3>
  ${shown.length ? resize((width) => { const narrow = width < 640; return Plot.plot({
    width, height: (narrow ? 46 : 30) * shown.length + 60,
    marginLeft: narrow ? 8 : 170, marginRight: narrow ? 8 : 90, marginTop: narrow ? 24 : 10,
    x: {label: "← Moved from Virginia · Moved to Virginia →", tickFormat: (v) => f0(Math.abs(v)), grid: true, ticks: 5},
    y: {label: null, domain: shown.map((d) => d.state), axis: narrow ? null : "left"},
    color: {legend: true, domain: ["Moved to Virginia", "Moved from Virginia"], range: ["var(--theme-foreground-focus)", "var(--theme-red)"]},
    marks: [
      narrow ? Plot.text(shown, {y: "state", text: (d) => `${d.state}: net ${fSigned(d.net)}`, frameAnchor: "left", textAnchor: "start", dy: -15, fontSize: 12, fill: "currentColor"}) : null,
      Plot.barX(diverging, {y: "state", x: "v", fill: "dir", insetTop: narrow ? 16 : 4, insetBottom: narrow ? 8 : 4, tip: true, title: (d) => `${d.state}\n${d.dir}: ${f0(Math.abs(d.v))}`}),
      narrow ? null : Plot.text(shown, {y: "state", frameAnchor: "right", text: (d) => `net ${fSigned(d.net)}`, textAnchor: "end", dx: 85, fontSize: 11, fill: (d) => d.net >= 0 ? "currentColor" : "var(--theme-red)"}),
      Plot.ruleX([0])
    ]
  }); }) : empty()}
</div>

```js
const quarterly = d3.rollups(hc, (v) => d3.sum(v.filter((d) => d.to_fips === 51), (d) => d.moves) - d3.sum(v.filter((d) => d.from_fips === 51), (d) => d.moves), (d) => d.t)
  .map(([t, net]) => ({t, net, label: qLabel(t), date: new Date(Date.UTC(Math.floor(t / 4), (t % 4) * 3, 1))})).sort((a, b) => a.t - b.t);
```

<div class="card">
  <h2>Net moves each quarter</h2>
  <h3>Health care workers moving into Virginia minus those moving out, all states</h3>
  ${quarterly.length ? resize((width) => Plot.plot({
    width, height: 260, marginLeft: 50,
    x: {label: null, type: "band", tickFormat: (d) => d.getUTCMonth() === 0 ? d.getUTCFullYear() : "", padding: 0.15},
    y: {label: "Net moves", grid: true, tickFormat: "+,.0f"},
    marks: [
      Plot.barY(quarterly, {x: "date", y: "net", fill: (d) => d.net >= 0 ? "var(--theme-foreground-focus)" : "var(--theme-red)", tip: true, title: (d) => `${d.label}: ${fSigned(d.net)}`}),
      Plot.ruleY([0])
    ]
  })) : empty()}
</div>

Sources: pay and staffing come from the Bureau of Labor Statistics Occupational Employment and Wage Statistics for each state. Moves come from the Census Bureau Job-to-Job Flows, which follow workers through state unemployment insurance records; a move counts when someone leaves a health care and social assistance employer in one state and starts with one in another, either right away or after a short break. Federal civilian and military jobs and self-employment are not covered, and the latest quarters are revised as more records come in.
