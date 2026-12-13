export default {
  title: "Virginia Health Workforce",
  root: "src",
  theme: ["air", "near-midnight", "wide"],
  pages: [
    {name: "Profession profiles", path: "/professions"},
    {name: "Shortage areas", path: "/shortages"},
    {name: "Future shortages", path: "/future-shortages"},
    {name: "Providers by county", path: "/providers"},
    {name: "Training pipeline", path: "/pipeline"},
    {name: "Who the workforce is", path: "/workforce"},
    {name: "Jobs and pay", path: "/jobs-pay"},
    {name: "Virginia and its neighbors", path: "/neighbors"},
    {name: "Careers and turnover", path: "/careers"},
    {name: "Health care employment", path: "/employment"},
    {name: "Job postings", path: "/postings"},
    {name: "About the data", path: "/about"}
  ],
  toc: false,
  footer: "A personal project, not an official Virginia government product. Built from public data (HRSA, BLS, CMS, Census, NCES, Indeed Hiring Lab), refreshed nightly. Open source, no license cost. This product uses the Census Bureau Data API but is not endorsed or certified by the Census Bureau.",
  search: true
};
