---
title: Training pipeline
style: style.css
---

```js
import {asOf, empty} from "./components/util.js";
const raw = FileAttachment("data/ipeds_completions.csv").csv().then((rows) => rows.map((d) => ({...d, year: +d.year, unitid: +d.unitid, graduates: +d.graduates})));
const log = FileAttachment("data/refresh_log.json").json();
```

# How many health workers is Virginia training?

```js
display(asOf(log, "ipeds"));
const f0 = d3.format(",.0f"), fChg = d3.format("+.0%");
const years = [...new Set(raw.map((d) => d.school_year))].sort();
const first = years[0], latest = years.at(-1);
const LEVELS = ["Certificate", "Associate degree", "Bachelor's degree", "Master's degree", "Graduate certificate", "Doctorate"];
const byGroup = d3.rollups(raw, (v) => ({
  now: d3.sum(v.filter((d) => d.school_year === latest), (d) => d.graduates),
  then: d3.sum(v.filter((d) => d.school_year === first), (d) => d.graduates)
}), (d) => d.program_group).map(([group, v]) => ({group, ...v, change: v.then ? v.now / v.then - 1 : null}))
  .filter((d) => d.now > 0).sort((a, b) => b.now - a.now);
const totalNow = d3.sum(byGroup, (d) => d.now), totalThen = d3.sum(byGroup, (d) => d.then);
const rn = byGroup.find((d) => d.group === "Registered nursing");
const fastest = byGroup.filter((d) => d.then >= 200 && d.change != null).sort((a, b) => b.change - a.change);
```

```js
display(totalNow ? html`<p class="lede">Virginia colleges, universities and training schools awarded <b>${f0(totalNow)}</b> health credentials in ${latest}, ${totalThen ? html`${fChg(totalNow / totalThen - 1)} from ${first}` : ""}. ${rn ? html`Registered nursing was the largest field, with <b>${f0(rn.now)}</b> graduates (${fChg(rn.change)}). ` : ""}${fastest.length ? html`${fastest[0].group} grew fastest (${fChg(fastest[0].change)})${fastest.at(-1).change < 0 ? html`, while ${fastest.at(-1).group.toLowerCase()} fell most (${fChg(fastest.at(-1).change)})` : ""}.` : ""}</p>` : empty());
```

<div class="card">
  <h2>Graduates by program, ${latest ?? ""}</h2>
  <h3>Health credentials awarded by Virginia schools. The figure after each bar is the change since ${first ?? ""}.</h3>
  ${byGroup.length ? resize((width) => { const narrow = width < 640; return Plot.plot({
    width, height: (narrow ? 48 : 30) * byGroup.length + 40,
    marginLeft: narrow ? 8 : 290, marginRight: narrow ? 16 : 120, marginTop: narrow ? 20 : 10,
    x: {label: "Graduates", grid: true, ticks: 5},
    y: {label: null, domain: byGroup.map((d) => d.group), axis: narrow ? null : "left"},
    marks: [
      narrow ? Plot.text(byGroup, {y: "group", text: (d) => `${d.group}: ${f0(d.now)}${d.change != null ? ` (${fChg(d.change)})` : ""}`, frameAnchor: "left", textAnchor: "start", dy: -16, fontSize: 12, fill: "currentColor"}) : null,
      Plot.barX(byGroup, {y: "group", x: "now", fill: (d) => d.change == null || d.change >= 0 ? "var(--theme-foreground-focus)" : "var(--theme-red)", fillOpacity: 0.85, insetTop: narrow ? 18 : 4, insetBottom: narrow ? 8 : 4}),
      narrow ? null : Plot.text(byGroup, {y: "group", x: "now", text: (d) => `${f0(d.now)}   ${d.change != null ? fChg(d.change) : ""}`, textAnchor: "start", dx: 6, fontSize: 11, fill: "currentColor"}),
      Plot.ruleX([0])
    ]
  }); }) : empty()}
  <div class="sub">Blue grew since ${first ?? ""}; red shrank.</div>
</div>

```js
const pick = view(Inputs.select(byGroup.map((d) => d.group), {label: "Program", value: "Registered nursing"}));
```

```js
const sel = raw.filter((d) => d.program_group === pick);
const trend = d3.rollups(sel, (v) => d3.sum(v, (d) => d.graduates), (d) => d.school_year, (d) => d.award_level)
  .flatMap(([school_year, lv]) => lv.map(([award_level, graduates]) => ({school_year, award_level, graduates})));
const schools = d3.rollups(sel.filter((d) => d.school_year === latest), (v) => ({
  graduates: d3.sum(v, (d) => d.graduates), city: v[0].city, control: v[0].control,
  levels: LEVELS.filter((l) => v.some((d) => d.award_level === l)).join(", ")
}), (d) => d.institution).map(([institution, v]) => ({institution, ...v})).sort((a, b) => b.graduates - a.graduates);
const levelsUsed = LEVELS.filter((l) => trend.some((d) => d.award_level === l));
```

<div class="card">
  <h2>${pick}: graduates each year by credential</h2>
  <h3>School years ${first ?? ""} to ${latest ?? ""}</h3>
  ${trend.length ? resize((width) => Plot.plot({
    width, height: 300, marginLeft: 50,
    x: {label: null, domain: years}, y: {label: "Graduates", grid: true},
    color: {legend: true, domain: levelsUsed, scheme: "blues"},
    marks: [
      Plot.barY(trend, {x: "school_year", y: "graduates", fill: "award_level", order: levelsUsed, tip: true, title: (d) => `${d.school_year}\n${d.award_level}: ${f0(d.graduates)}`}),
      Plot.text(d3.rollups(trend, (v) => d3.sum(v, (d) => d.graduates), (d) => d.school_year).map(([school_year, total]) => ({school_year, total})), {x: "school_year", y: "total", text: (d) => f0(d.total), dy: -8, fontSize: 11, fill: "currentColor"}),
      Plot.ruleY([0])
    ]
  })) : empty()}
</div>

<div class="card">
  <h2>${pick}: schools, ${latest ?? ""}</h2>
  <h3>${schools.length} Virginia schools awarded ${f0(d3.sum(schools, (d) => d.graduates))} credentials</h3>
  ${schools.length ? Inputs.table(schools, {
    columns: ["institution", "graduates", "levels", "city", "control"],
    header: {institution: "School", graduates: "Graduates", levels: "Credentials", city: "City", control: "Type"},
    format: {graduates: f0}, align: {graduates: "right"},
    layout: "auto", rows: Math.min(schools.length, 15) + 1, select: false
  }) : empty()}
</div>

Source: National Center for Education Statistics, Integrated Postsecondary Education Data System (IPEDS) completions survey, for schools located in Virginia that take part in federal student aid. Counts are each graduate's first major in a health profession (classification codes beginning 51), grouped into plain-language programs; pre-health preparatory and veterinary programs are left out. Schools report all their graduates, including students in online programs who may live outside Virginia, and a graduate is not necessarily licensed or working in the state. Training programs at schools outside federal student aid, such as some hospital-based programs, are not included.
