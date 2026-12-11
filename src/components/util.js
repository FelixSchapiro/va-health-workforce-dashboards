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
