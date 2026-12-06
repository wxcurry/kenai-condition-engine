const {test} = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const context = vm.createContext({node: (tag, text) => text});
vm.runInContext(fs.readFileSync(path.join(__dirname, "../../data/public/assets/spot-history.js"),"utf8"), context);
const previous = {station:"1", stage_ft:0, stage_observed_at:"2026-05-20T00:00:00Z"};
const compare = (overrides) => context.gaugeChange({...previous, ...overrides},previous);

test("compare gauge observations only when station and timestamp support the comparison", () => {
  assert.equal(compare({stage_observed_at:"2026-05-19T16:00:00-08:00"}), "No new gauge reading");
  assert.match(compare({stage_ft:1}), /revised/);
  assert.match(compare({stage_observed_at:"2026-05-21T00:00:00Z"}), /same level/);
  assert.match(compare({stage_ft:0.1,stage_observed_at:"2026-05-21T00:00:00Z"}), /up 0.10 ft/);
  assert.match(compare({stage_observed_at:"2026-05-19T00:00:00Z"}), /predates/);
  assert.match(compare({station:"2"}), /stations differ/);
  assert.match(compare({stage_observed_at:null}), /times unavailable/);
  assert.match(compare({stage_ft:null}), /change unavailable/);
});

test("show stage provenance, Alaska time, age at generation and separate rating change", () => {
  const panel = {replaceChildren(...items){this.items=items;}, append(...items){this.items.push(...items);}};
  const location = {id:"spot",water:{nwis_site_id:"1", data_status:"current", gage_height_ft:0,
    stage_observed_at:previous.stage_observed_at}, gauge_context:{relationship:"Upstream reference"}};
  const report = {generated_at:"05-20-2026"};
  const runs = [0,1].map(score => ({at:"2026-05-20T01:00:00Z",spots:{spot:{...previous,score}}}));
  context.renderSpotObservations(panel,runs,location,report);
  assert.match(panel.items.join(" "), /0.00 ft · Upstream reference \(USGS 1\)/);
  assert.match(panel.items.join(" "), /AKDT · 1 hr before this run/);
  assert.match(panel.items.join(" "), /rating up 1 point · No new gauge reading/);
  location.water.observed_at = location.water.stage_observed_at;
  delete location.water.stage_observed_at;
  context.renderSpotObservations(panel,[],location,report);
  assert.match(panel.items.join(" "), /Gauge height observation time unavailable/);
  assert.match(panel.items.join(" "), /No matching previous run/);
});
