const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const vm = require("node:vm");

const context = {};
vm.runInNewContext(readFileSync(join(__dirname, "../../data/public/assets/spot-compare.js"), "utf8"), context);

test("comparison prioritizes spots with both ratings and retains map indices", () => {
  const spots = [
    {name: "Incomplete", sockeye_score: 99},
    {name: "First", sockeye_score: 50, boat_fishing_score: 10},
    {name: "Second", sockeye_score: 50, boat_fishing_score: 25},
    {name: "Zero", sockeye_score: 0, boat_fishing_score: 0, confidence: 0},
  ];
  const rows = context.comparisonRows(spots, "sockeye", "boat");
  assert.deepEqual(Array.from(rows, r => r.index), [2, 1, 3, 0]);
  assert.equal(rows[2].confidence, 0);
  assert.equal(rows[2].complete, true);
  assert.equal(rows[3].method, null);
  assert.equal(rows[3].confidence, null);
});

test("changing selections reads the corresponding scores without inventing a combined rating", () => {
  const spot = {score: 85, chinook_score: 0, boat_fishing_score: 40, bank_fishing_score: 10};
  const [overall] = context.comparisonRows([spot], "", "boat");
  const [salmon] = context.comparisonRows([spot], "chinook", "bank");
  const [unknown] = context.comparisonRows([spot], "coho", "bank");
  assert.deepEqual([overall.target, overall.method], [85, 40]);
  assert.deepEqual([salmon.target, salmon.method], [0, 10]);
  assert.equal(unknown.target, null);
  assert.equal(unknown.complete, false);
});
