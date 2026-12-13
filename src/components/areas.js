import * as d3 from "npm:d3";

// Independent cities combined with the county around them, as the Bureau of Economic Analysis does.
// Mailing addresses in these places often use the city's name for county addresses and the other way round,
// so per-resident counts are only meaningful for the combined area.
export const COMBOS = [
  ["51003", "51540"], ["51005", "51580"], ["51015", "51790", "51820"], ["51031", "51680"], ["51035", "51640"],
  ["51053", "51570", "51730"], ["51059", "51600", "51610"], ["51069", "51840"], ["51081", "51595"], ["51089", "51690"],
  ["51095", "51830"], ["51121", "51750"], ["51143", "51590"], ["51149", "51670"], ["51153", "51683", "51685"],
  ["51161", "51775"], ["51163", "51530", "51678"], ["51165", "51660"], ["51175", "51620"], ["51177", "51630"],
  ["51191", "51520"], ["51195", "51720"], ["51199", "51735"]
];

const pad = (f) => String(f).padStart(5, "0");

// One row per area: {id, name, members, population}. Localities need fips, locality and population.
export function areasFrom(localities) {
  const byFips = new Map(localities.map((l) => [pad(l.fips), l]));
  const inCombo = new Set(COMBOS.flat());
  const areas = COMBOS.filter((c) => c.every((f) => byFips.has(f))).map((c) => {
    const [county, ...cities] = c.map((f) => byFips.get(f).locality);
    const names = cities.map((n) => n.replace(/ city$/, ""));
    const name = names.length === 1 ? `${county} and ${names[0]}` : `${county}, ${names.slice(0, -1).join(", ")} and ${names.at(-1)}`;
    return {id: c[0], name, members: c, population: d3.sum(c, (f) => byFips.get(f).population)};
  });
  for (const [f, l] of byFips) if (!inCombo.has(f)) areas.push({id: f, name: l.locality, members: [f], population: l.population});
  return areas;
}
