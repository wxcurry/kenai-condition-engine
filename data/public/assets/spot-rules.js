"use strict";

function renderSpotRules(container, location, report) {
  const rules = report.spot_rules;
  const waters = rules?.spots?.find(spot => spot.location_id === location.id)?.waters || [];
  const ordersUrl = "https://www.adfg.alaska.gov/sf/EONR/";
  const weatherUrl = "https://alerts.weather.gov/";
  const stateHosts = ["www.adfg.alaska.gov", "adfg.alaska.gov", "aws.state.ak.us"];
  const weatherHosts = ["weather.gov", "www.weather.gov", "api.weather.gov", "alerts.weather.gov"];

  // Saved reports are user-supplied. Only known agency hosts can back an official link.
  function source(parent, title, raw, hosts = stateHosts) {
    let url;
    try { url = new URL(raw); } catch { return; }
    if (url.protocol !== "https:" || url.username || url.password || url.port ||
        !hosts.includes(url.hostname)) return;
    parent.append(" ", Object.assign(node("a", title), {href:url.href}));
  }
  function disclosure(title) {
    const section = node("details", "");
    section.append(node("summary", title));
    return section;
  }
  function order(parent, item) {
    const kind = item.notice_kind === "press_release" ? "Press release" :
      item.notice_kind === "emergency_order" ? "Emergency order" : "Order";
    const entry = node("p", "");
    entry.append(node("strong", kind + " · " + item.title));
    if (item.summary) entry.append(" " + item.summary);
    if (item.effective_date || item.expires_date)
      entry.append(" (" + (item.effective_date || "Start unknown") + " through " +
        (item.expires_date || "end unknown") + ").");
    source(entry, "Read the ADF&G notice", item.source_url);
    parent.append(entry);
  }
  const answer = value => value === "no" ? "No" : "Not verified";
  const checkTime = value => Number.isFinite(Date.parse(value)) ? new Date(value).toLocaleString(
    "en-US", {timeZone:"America/Anchorage", timeZoneName:"short"}) : "not recorded";

  container.replaceChildren(node("h4", "Rules and hazards for this spot"));
  const intro = node("p", "Current rules are not fully verified. Check posted boundaries and the official map.");
  source(intro, "Check ADF&G orders", ordersUrl);
  container.append(intro);
  if (!waters.length) container.append(node("p", "No water-specific rules in this report."));
  if (waters.length > 1) container.append(node("strong",
    "This access point touches multiple regulated waters. Choose the water you will fish."));

  for (const water of waters) {
    const section = node("section", "");
    section.className = "water-rule";
    section.append(node("h5", water.water), node("p",
      "Target kings: " + answer(water.king_target) + ". Keep kings: " + answer(water.king_keep) + "."));
    const baseline = node("p", water.baseline_excerpt || "Printed rules unavailable for this water.");
    source(baseline, "Official rules and map", water.rulebook_url);
    section.append(baseline);
    for (const item of water.matched_orders || []) order(section, item);
    const detail = disclosure("Verification and king salmon guidance");
    detail.append(node("p", "Regional order check " +
      (water.orders_check_status || "not_checked").replaceAll("_", " ") +
      ". Last successful check " + checkTime(water.orders_last_checked_at) + "."));
    for (const [note, links] of [[water.king_decision_note, water.king_decision_sources],
      [water.king_salmon_guidance, water.king_salmon_sources], [water.order_review_note, water.order_review_sources]]) {
      if (!note) continue;
      const evidence = node("p", note);
      for (const url of links || []) {
        // The legislation mirror is cited by the report but is not an agency source.
        if (typeof url === "string" && url.startsWith("https://www.law.cornell.edu/"))
          source(evidence, "Season code (Cornell LII)", url, ["www.law.cornell.edu"]);
        else source(evidence, "Source " + ((links || []).indexOf(url) + 1), url);
      }
      detail.append(evidence);
    }
    section.append(detail);
    container.append(section);
  }
  for (const [label, items] of [["Regional notices with unverified water coverage", rules?.unresolved_orders],
    ["Reviewed regional notices", rules?.reviewed_regional_notices]]) {
    if (!items?.length) continue;
    const section = disclosure(label + " (" + items.length + ")");
    for (const item of items) order(section, item);
    container.append(section);
  }
  const hazards = report.priority_notices?.filter(n => n.label === "Weather hazard") ??
    (report.alerts || []).filter(n => (n.weather_hazard ||
      (/nws/i.test(n.source) && ["warning","watch"].includes(n.severity))) &&
      !(Date.parse(n.expires) <= Date.parse(report.generated_at)))
      .map(n => ({...n, official_url:n.notice_url, details:n.summary}));
  container.append(node("h5", "Regional weather hazards"));
  for (const hazard of hazards) {
    const entry = node("p", "");
    entry.append(node("strong", hazard.title), " · " +
      (hazard.area || "Area unspecified") + ". Coverage at this spot is unverified.");
    if (hazard.details) entry.append(" " + hazard.details);
    source(entry, "Read the weather notice", hazard.official_url, weatherHosts);
    container.append(entry);
  }
  const forecast = node("p", hazards.length ? "" : "No weather hazard listed in this snapshot.");
  source(forecast, "Check current NWS alerts", weatherUrl, weatherHosts);
  container.append(forecast);
}
