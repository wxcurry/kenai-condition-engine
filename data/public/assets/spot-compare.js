"use strict";

const spotSpecies = [
  ["Sockeye", "sockeye"], ["Chinook", "chinook"], ["Coho", "coho"],
  ["Rainbow trout", "rainbow_trout"], ["Dolly Varden", "dolly_varden"],
];

function comparisonRows(locations, species, access) {
  const reading = value => Number.isFinite(value) ? value : null;
  const rows = locations.map((spot, index) => {
    const target = reading(species ? spot[species + "_score"] : spot.score);
    const method = reading(spot[access + "_fishing_score"]);
    return {name: spot.name, index, target, method, confidence: reading(spot.confidence),
      complete: target !== null && method !== null};
  });
  // Retain the original index for map selection after sorting.
  return rows.sort((a, b) => Number(b.complete) - Number(a.complete)
    || (b.target ?? -1) - (a.target ?? -1) || (b.method ?? -1) - (a.method ?? -1)
    || a.index - b.index);
}

function renderSpotComparison(container, locations, selectIndex) {
  container.replaceChildren();
  container.classList.add("spot-compare");
  if (!locations.length) return;
  const controls = node("div", "");
  controls.className = "compare-controls";
  function selector(title, choices) {
    const label = node("label", title), select = node("select", "");
    for (const [name, key] of choices) select.append(new Option(name, key));
    label.append(select);
    controls.append(label);
    return select;
  }
  const species = selector("Species", [["All species (overall rating)", ""], ...spotSpecies]);
  const access = selector("Fishing access", [["Bank", "bank"], ["Boat", "boat"]]);
  const results = node("details", ""), summary = node("summary", ""), body = node("div", "");
  results.append(summary, body);
  container.append(node("h3", "Compare spots"), controls, results);
  function update() {
    const rows = comparisonRows(locations, species.value, access.value);
    const count = rows.filter(row => row.complete).length;
    summary.textContent = `Compare ratings · ${count} of ${rows.length} spots have both ratings`;
    body.replaceChildren();
    const table = node("table", ""), caption = node("caption",
      "Ratings are out of 100. Spots with both ratings appear first, ordered by the first rating, then access. Select a spot to check its rules and conditions.");
    const head = node("thead", ""), heading = node("tr", "");
    const firstRating = species.value ? species.selectedOptions[0].text : "Overall";
    for (const title of ["Spot", firstRating, access.selectedOptions[0].text, "Confidence"]) {
      const cell = node("th", title);
      cell.scope = "col"; heading.append(cell);
    }
    head.append(heading);
    const entries = node("tbody", "");
    for (const row of rows) {
      const tr = node("tr", ""), name = node("th", ""), button = node("button", row.name);
      name.scope = "row";
      button.type = "button"; button.onclick = () => selectIndex(row.index);
      name.append(button); tr.append(name);
      for (const value of [row.target, row.method,
        row.confidence === null ? null : Math.round(100 * row.confidence) + "%"]) {
        tr.append(node("td", value ?? "Unavailable"));
      }
      entries.append(tr);
    }
    table.append(caption, head, entries);
    body.append(table);
  }
  species.onchange = access.onchange = () => { update(); results.open = true; };
  update();
}
