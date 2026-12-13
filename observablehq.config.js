export default {
  title: "Virginia Health Workforce",
  root: "src",
  theme: ["air", "near-midnight", "wide"],
  pages: [
    {name: "Shortage areas", path: "/shortages"},
    {name: "Future shortages", path: "/future-shortages"},
    {name: "Who the workforce is", path: "/workforce"},
    {name: "Jobs and pay", path: "/jobs-pay"},
    {name: "Careers and turnover", path: "/careers"},
    {name: "Health care employment", path: "/employment"},
    {name: "About the data", path: "/about"}
  ],
  toc: false,
  footer: "A personal project, not an official Virginia government product. Built from public data (HRSA, BLS, CMS, Census), refreshed nightly. Open source, no license cost. This product uses the Census Bureau Data API but is not endorsed or certified by the Census Bureau.",
  search: true
};
