---
title: Shortage areas
style: style.css
---

```js
import {DISCIPLINES, DISC_LABEL, RURAL, asOf} from "./components/util.js";
const summary = FileAttachment("data/hpsa_summary.csv").csv({typed: true});
const areas = FileAttachment("data/hpsa_areas.csv").csv({typed: true});
const log = FileAttachment("data/refresh_log.json").json();
```

# Where is Virginia short of clinicians?

```js
display(asOf(log, "hpsa"));
const byDisc = DISCIPLINES.map((discipline) => {
  const rows = summary.filter((d) => d.discipline === discipline);
  const need = d3.sum(rows, (d) => d.need);
  return {
    discipline,
    areas: d3.sum(rows, (d) => d.n),
    proposed: d3.sum(rows.filter((d) => d.status === "P"), (d) => d.n),
    need,
    pop: d3.sum(rows, (d) => d.pop),
    ruralShare: need ? d3.sum(rows.filter((d) => d.rural_status === "Rural"), (d) => d.need) / need : 0
  };
});
const top = d3.greatest(byDisc, (d) => d.need);
const f0 = d3.format(",.0f");
```

<p class="lede">The widest gap is in <b>${DISC_LABEL[top.discipline].toLowerCase()}</b>: Virginia needs about <b>${f0(top.need)}</b> more practitioners across <b>${top.areas}</b> federal shortage areas, and <b>${d3.format(".0%")(top.ruralShare)}</b> of that gap is in fully rural areas.</p>

<div class="grid grid-cols-3">
  ${byDisc.map((d) => html`<div class="card">
    <h2>${DISC_LABEL[d.discipline]}</h2>
    <div class="big">${f0(d.need)}</div>
    <div class="sub">practitioners needed to close the gap</div>
    <p class="sub">${d.areas} shortage areas, home to ${f0(d.pop)} people. ${d.proposed} proposed for withdrawal.</p>
  </div>`)}
</div>

<div class="card">
  <h2>How much of the gap is rural</h2>
  <h3>Practitioners needed, by HRSA's rural status for the area</h3>
  ${resize((width) => Plot.plot({
    width,
    height: 200,
    marginLeft: 110,
    x: {label: "Practitioners needed", grid: true},
    y: {label: null, domain: DISCIPLINES, tickFormat: (d) => DISC_LABEL[d]},
    color: {domain: RURAL, legend: true, tickFormat: (d) => d.replace("-R", "-r").replace("y R", "y r")},
    marks: [
      Plot.barX(summary, Plot.groupY({x: "sum"}, {x: "need", y: "discipline", fill: "rural_status", order: RURAL, tip: {format: {x: ".1f"}}})),
      Plot.ruleX([0])
    ]
  }))}
</div>

```js
const pick = view(Inputs.radio(DISCIPLINES, {label: "Discipline", value: "Primary Care", format: (d) => DISC_LABEL[d]}));
```

<div class="card">
  <h2>Areas with the biggest gap</h2>
  <h3>The HPSA score is HRSA's severity rating; higher means a more severe shortage</h3>

```js
const rows = areas.filter((d) => d.discipline === pick)
  .sort((a, b) => b.practitioners_needed - a.practitioners_needed).slice(0, 15);
display(Inputs.table(rows, {
  columns: ["name", "practitioners_needed", "fte_in_place", "score", "designation_pop", "rural_status", "status"],
  header: {name: "Shortage area", practitioners_needed: "Needed", fte_in_place: "In place", score: "Score", designation_pop: "People", rural_status: "Rural status", status: "Status"},
  format: {practitioners_needed: d3.format(",.1f"), fte_in_place: d3.format(",.1f"), designation_pop: f0, status: (s) => s === "P" ? "Proposed for withdrawal" : "Designated"},
  select: false, rows: 15
}));
```

</div>

<details>
<summary>What these numbers mean</summary>

- **Shortage area:** a Health Professional Shortage Area (HPSA) designated by HRSA: a county, group of census tracts or population group (names starting LI are low-income populations) with too few clinicians for the people it serves. Facility designations are left out.
- **Practitioners needed:** HRSA's count of full-time clinicians it would take to reach its target ratio of people to providers. Mental health is measured mainly by psychiatrists, so it understates the wider behavioral health gap.
- **People:** the population counted for the designation. One person can live in all three kinds of shortage area, so don't add the disciplines together.
- **Proposed for withdrawal:** flagged to lose designation at the next review, but still counted until withdrawn.

</details>
