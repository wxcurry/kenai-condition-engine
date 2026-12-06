const {test} = require("node:test");
const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const {join} = require("node:path");
const vm = require("node:vm");

function element() {
  return {children: [], append(...items) { this.children.push(...items); },
    replaceChildren(...items) { this.children = items; }};
}
const context = {document: {getElementById: element, createElement: element},
  fetch: () => new Promise(() => {})};
vm.runInNewContext(readFileSync(join(__dirname, "../../data/public/assets/dashboard.js"), "utf8"), context);
function labels(node) {
  return [node.textContent, ...node.children.flatMap(labels)].filter(Boolean);
}

test("trip summary retains zero ratings and prioritizes the first limiting condition", () => {
  const panel = element();
  context.showTripSummary(panel, {score: 0, status: "poor", confidence: 0, bank_fishing_score: 12,
    limiting_factors: ["Cold water", "Strong wind"], weather: {short_forecast: "Cloudy"}});
  assert.deepEqual(labels(panel), ["Overall", "0/100 · poor", "Bank", "12/100", "Boat", "Unavailable",
    "Confidence", "0%", "Cold water", "Other limiting conditions", "Strong wind"]);
  context.showTripSummary(panel, {weather: {short_forecast: "Cloudy"}});
  assert.equal(labels(panel).at(-1), "Cloudy");
  assert.ok(!labels(panel).includes("Cold water"));
});
