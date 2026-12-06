const {test} = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const script = fs.readFileSync(path.join(__dirname, "../../data/public/assets/spot-rules.js"), "utf8");

function node(tag, value = "") {
  return {tag, children:[value], append(...values) { this.children.push(...values); },
    replaceChildren(...values) { this.children = values; }};
}
function flatten(tree) {
  return typeof tree === "string" ? [tree] : [tree, ...tree.children.flatMap(flatten)];
}
function render(report) {
  const container = node("section");
  vm.runInNewContext(script + '\nrenderSpotRules(container, {id:"selected"}, report);',
    {node, URL, report, container});
  return flatten(container);
}
test("keeps matched waters, other spots and unverified regional coverage distinct", () => {
  const report = {spot_rules:{spots:[
    {location_id:"other", waters:[{water:"Other reach"}]},
    {location_id:"selected", waters:[{water:"Mainstem", matched_orders:[{title:"Main closure"}]},
      {water:"Tributary", rulebook_url:"javascript:alert(1)"}]}],
    unresolved_orders:[{title:"Regional review"}]},
    priority_notices:[{label:"Weather hazard", title:"High wind", area:"Western Kenai",
      official_url:"https://example.com/"}]};
  const output = render(report), text = output.filter(x => typeof x === "string").join(" ");
  assert.match(text, /multiple regulated waters/);
  assert.match(text, /Mainstem.*Main closure.*Tributary.*Regional notices with unverified water coverage.*Regional review/);
  assert.doesNotMatch(text, /Other reach/);
  assert.match(text, /Western Kenai.*Coverage at this spot is unverified/);
  assert.deepEqual(output.filter(x => x.href).map(x => x.href),
    ["https://www.adfg.alaska.gov/sf/EONR/", "https://alerts.weather.gov/"]);
});
test("missing or legacy data never supplies a positive clearance", () => {
  const output = render({generated_at:"2026-12-06T09:00:00Z", alerts:[
    {source:"NWS", severity:"watch", title:"Expired", expires:"2026-12-05T08:00:00Z"},
    {source:"NWS", severity:"warning", title:"Active", notice_url:"https://api.weather.gov/alerts/1"}]});
  const text = output.filter(x => typeof x === "string").join(" ");
  assert.match(text, /No water-specific rules/);
  assert.match(text, /Active.*Area unspecified/);
  assert.doesNotMatch(text, /Expired/);
  assert.ok(output.some(x => x.href === "https://api.weather.gov/alerts/1"));
});
