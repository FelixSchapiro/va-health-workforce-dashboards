import {html} from "npm:htl";

export const DISCIPLINES = ["Primary Care", "Mental Health", "Dental Health"];
export const DISC_LABEL = {"Primary Care": "Primary care", "Mental Health": "Mental health", "Dental Health": "Dental care"};
export const RURAL = ["Rural", "Partially Rural", "Non-Rural"];

export function asOf(log, key) {
  const e = log?.[key];
  if (!e?.last_success) return html`<p class="asof">No data yet. It arrives with the first nightly refresh.</p>`;
  const when = new Date(e.last_success).toLocaleDateString("en-US", {month: "long", day: "numeric", year: "numeric"});
  const warn = e.error ? html` <span class="warn">The last refresh failed, so this is the most recent good copy.</span>` : "";
  return html`<p class="asof">Data as of ${when}.${warn}</p>`;
}

export function empty(msg = "This data arrives with the first nightly refresh.") {
  return html`<div class="card empty">${msg}</div>`;
}

// Occupation groups used by the pay and turnover views.
export const GROUPS = {
  "29-1141": "Nursing", "29-2061": "Nursing", "31-1131": "Nursing", "31-1120": "Direct care and support",
  "29-1171": "Physicians and advanced practice", "29-1071": "Physicians and advanced practice",
  "29-1215": "Physicians and advanced practice", "29-1223": "Behavioral health",
  "19-3033": "Behavioral health", "21-1018": "Behavioral health", "21-1022": "Behavioral health",
  "29-1021": "Dental", "29-1292": "Dental", "31-9091": "Dental",
  "29-1051": "Pharmacy", "29-2052": "Pharmacy", "29-1123": "Therapy and emergency care",
  "29-1126": "Therapy and emergency care", "29-2042": "Therapy and emergency care",
  "31-9092": "Direct care and support"
};
export const GROUP_LIST = ["All groups", ...new Set(Object.values(GROUPS))];
export const AGES = ["14-18", "19-21", "22-24", "25-34", "35-44", "45-54", "55-64", "65+"];
