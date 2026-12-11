export default {
  title: "Virginia Health Workforce",
  root: "src",
  theme: ["air", "near-midnight", "wide"],
  pages: [
    {name: "Shortage areas", path: "/shortages"},
    {name: "Jobs and pay", path: "/jobs-pay"},
    {name: "Health care employment", path: "/employment"},
    {name: "Nursing home staffing", path: "/nursing-homes"},
    {name: "About the data", path: "/about"}
  ],
  toc: false,
  footer: "Built from public data (HRSA, BLS, CMS, Census), refreshed nightly. Open source, no license cost. This product uses the Census Bureau Data API but is not endorsed or certified by the Census Bureau.",
  search: true
};
