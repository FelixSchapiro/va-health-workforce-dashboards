---
title: Health care employment
style: style.css
---

```js
import {asOf, empty} from "./components/util.js";
const qcew = FileAttachment("data/qcew.csv").csv({typed: true});
const ces = FileAttachment("data/ces.csv").csv({typed: true});
const log = FileAttachment("data/refresh_log.json").json();
```

# Is Virginia's health care employment growing?

```js
display(asOf(log, "ces"));
const fmtMonth = d3.utcFormat("%B %Y");
const series = (area, industry, adjustment) => ces
  .filter((d) => d.area === area && d.industry === industry && d.adjustment === adjustment && d.employment_thousands != null)
  .map((d) => ({...d, date: new Date(Date.UTC(d.year, d.month - 1, 1)), jobs: d.employment_thousands * 1000}))
  .sort((a, b) => a.date - b.date);
const yoy = (rows, label) => rows.map((d) => {
  const prior = rows.find((p) => p.year === d.year - 1 && p.month === d.month);
  return prior ? {...d, label, growth: d.jobs / prior.jobs - 1} : null;
}).filter(Boolean);
const vaHealth = series("Virginia", "Health care and social assistance", "Seasonally adjusted");
const vaAll = series("Virginia", "All industries", "Seasonally adjusted");
const usHealth = series("United States", "Health care and social assistance", "Seasonally adjusted");
const growth = [
  ...yoy(vaHealth, "Virginia health care and social assistance"),
  ...yoy(vaAll, "Virginia, all jobs"),
  ...yoy(usHealth, "US health care and social assistance")
].filter((d) => d.date >= new Date(Date.UTC(2022, 0, 1)));
const mLast = vaHealth.at(-1);
const mYearAgo = mLast && vaHealth.find((d) => d.year === mLast.year - 1 && d.month === mLast.month);
const allLast = vaAll.find((d) => mLast && +d.date === +mLast.date);
const allYearAgo = allLast && vaAll.find((d) => d.year === allLast.year - 1 && d.month === allLast.month);
const SECTOR_NAMES = ["Ambulatory health care", "Hospitals", "Nursing and residential care", "Social assistance"];
const added = SECTOR_NAMES.map((industry) => {
  const s = series("Virginia", industry, "Not seasonally adjusted");
  const last = s.at(-1), prior = last && s.find((d) => d.year === last.year - 1 && d.month === last.month);
  return last && prior ? {industry, change: last.jobs - prior.jobs, pct: last.jobs / prior.jobs - 1, date: last.date} : null;
}).filter(Boolean).sort((a, b) => b.change - a.change);
```

```js
display(mLast ? html`<p class="lede">Health care and social assistance employers had <b>${d3.format(",.0f")(mLast.jobs)}</b> jobs in Virginia in ${fmtMonth(mLast.date)}${mYearAgo ? html`, <b>${d3.format("+.1%")(mLast.jobs / mYearAgo.jobs - 1)}</b> from a year earlier` : ""}${allYearAgo ? html`, while jobs across the whole state changed <b>${d3.format("+.1%")(allLast.jobs / allYearAgo.jobs - 1)}</b>` : ""}.${mLast.preliminary ? " The latest month is preliminary and may be revised." : ""}</p>` : empty());
```

<div class="grid grid-cols-2">
  <div class="card">
    <h2>Job growth from a year earlier</h2>
    <h3>Monthly, seasonally adjusted, public and private employers</h3>
    ${growth.length ? resize((width) => Plot.plot({
      width, height: 300, y: {grid: true, label: "Change from a year earlier", tickFormat: "+.0%"}, x: {label: null},
      color: {legend: true, domain: ["Virginia health care and social assistance", "Virginia, all jobs", "US health care and social assistance"], range: ["var(--theme-foreground-focus)", "var(--theme-foreground-faint)", "var(--theme-red)"]},
      marks: [
        Plot.ruleY([0], {stroke: "var(--theme-foreground-faintest)"}),
        Plot.line(growth, {x: "date", y: "growth", stroke: "label", strokeWidth: 2}),
        Plot.tip(growth, Plot.pointerX({x: "date", y: "growth", title: (d) => `${d.label}\n${fmtMonth(d.date)}: ${d3.format("+.1%")(d.growth)}${d.preliminary ? " (preliminary)" : ""}`}))
      ]
    })) : empty()}
  </div>
  <div class="card">
    <h2>Jobs added over the past year, by sector</h2>
    <h3>Virginia, ${added.length ? fmtMonth(added[0].date) : ""} versus a year earlier</h3>
    ${added.length ? resize((width) => { const narrow = width < 640; return Plot.plot({
      width, height: (narrow ? 50 : 40) * added.length + 40,
      marginLeft: narrow ? 8 : 200, marginRight: 70, marginTop: narrow ? 18 : 10,
      x: {label: "Jobs added", grid: true, tickFormat: "+,.0f", ticks: narrow ? 4 : undefined},
      y: {label: null, domain: added.map((d) => d.industry), axis: narrow ? null : "left"},
      marks: [
        narrow ? Plot.text(added, {y: "industry", text: "industry", frameAnchor: "left", textAnchor: "start", dy: -15, fontSize: 12, fill: "currentColor"}) : null,
        Plot.barX(added, {y: "industry", x: "change", fill: (d) => d.change < 0 ? "var(--theme-red)" : "var(--theme-foreground-focus)", insetTop: narrow ? 14 : 6, insetBottom: narrow ? 14 : 6}),
        Plot.text(added, {y: "industry", x: "change", text: (d) => `${d3.format("+,.0f")(d.change)} (${d3.format("+.1%")(d.pct)})`, textAnchor: (d) => d.change < 0 ? "end" : "start", dx: (d) => d.change < 0 ? -4 : 4, fontSize: 11, fill: "currentColor"}),
        Plot.ruleX([0])
      ]
    }); }) : empty()}
  </div>
</div>

Source: BLS Current Employment Statistics (state and national), monthly, about six weeks behind. Sector changes compare the same month a year apart without seasonal adjustment, since BLS adjusts only the state total.

## Quarterly detail for private employers

```js
display(asOf(log, "qcew"));
const rows = qcew.map((d) => ({...d, date: new Date(Date.UTC(d.year, (d.qtr - 1) * 3 + 2, 1))}));
const sectors = rows.filter((d) => ["621", "622", "623", "624"].includes(String(d.industry_code)));
const total = rows.filter((d) => String(d.industry_code) === "62");
const all = rows.filter((d) => String(d.industry_code) === "10");
const last = d3.greatest(total, (d) => d.date);
const yearAgo = last && total.find((d) => d.year === last.year - 1 && d.qtr === last.qtr);
const share = last && all.find((d) => +d.date === +last.date);
```

```js
display(last ? html`<p>Private health care and social assistance employed <b>${d3.format(",.0f")(last.employment)}</b> Virginians at the end of Q${last.qtr} ${last.year}${yearAgo ? html`, <b>${d3.format("+.1%")(last.employment / yearAgo.employment - 1)}</b> from a year earlier` : ""}${share ? html`, about <b>${d3.format(".0%")(last.employment / share.employment)}</b> of all jobs in the state` : ""}.</p>` : empty());
```

<div class="grid grid-cols-2">
  <div class="card">
    <h2>Jobs by sector</h2>
    <h3>Private employment, last month of each quarter</h3>
    ${sectors.length ? resize((width) => Plot.plot({
      width, height: 300, y: {grid: true, label: "Jobs", tickFormat: "~s"}, x: {label: null},
      color: {legend: true},
      marks: [Plot.line(sectors, {x: "date", y: "employment", stroke: "industry", tip: true}), Plot.dot(sectors, {x: "date", y: "employment", fill: "industry", r: 2})]
    })) : ""}
  </div>
  <div class="card">
    <h2>Average weekly wage by sector</h2>
    <h3>Private employers</h3>
    ${sectors.length ? resize((width) => Plot.plot({
      width, height: 300, y: {grid: true, label: "Weekly wage ($)"}, x: {label: null},
      color: {legend: true},
      marks: [Plot.line(sectors, {x: "date", y: "avg_weekly_wage", stroke: "industry", tip: true})]
    })) : ""}
  </div>
</div>

Source: BLS Quarterly Census of Employment and Wages (QCEW), Virginia statewide, about six months behind.
