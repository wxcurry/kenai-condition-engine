"use strict";
const el = id => document.getElementById(id);
const node = (tag, text) => Object.assign(document.createElement(tag), {textContent: text});
const ns = "http://www.w3.org/2000/svg";
function svg(tag, attrs) {
  const element = document.createElementNS(ns, tag);
  for (const [key, value] of Object.entries(attrs)) element.setAttribute(key, value);
  return element;
}
function bars(id, rows, unit = "", maximum = 100) {
  const panel = typeof id === "string" ? el(id) : id;
  panel.replaceChildren();
  if (!rows.length) panel.append(node("p", "No data in this run."));
  for (const [name, value] of rows) {
    const row = node("section", ""), label = node("div", "");
    row.className = "row";
    label.append(node("span", name), node("b", value == null ? "Unavailable" : value + unit));
    row.append(label);
    if (Number.isFinite(value)) {
      const track = node("span", ""), fill = node("span", "");
      track.className = "track"; fill.className = "fill";
      fill.style.width = Math.max(0, Math.min(100, 100 * value / maximum)) + "%";
      track.append(fill); row.append(track);
    }
    panel.append(row);
  }
}
// Keep navigation and the bundled river trace in zoom-9 Web Mercator coordinates.
function project(lon, lat) {
  const world = 256 * 2 ** 9;
  return [(lon + 180) / 360 * world,
    (1 - Math.asinh(Math.tan(lat * Math.PI / 180)) / Math.PI) / 2 * world];
}
let activeRunHistory = [];
let mapObserver;
function showTripSummary(panel, location) {
  const metrics = node("dl", "");
  metrics.className = "trip-metrics";
  const rating = value => Number.isFinite(value) ? value + "/100" : "Unavailable";
  for (const [label, value] of [
    ["Overall", rating(location.score) + (location.status ? " · " + location.status : "")],
    ["Bank", rating(location.bank_fishing_score)],
    ["Boat", rating(location.boat_fishing_score)],
    ["Confidence", Number.isFinite(location.confidence) ? Math.round(location.confidence * 100) + "%" : "Unavailable"],
  ]) {
    const item = node("div", "");
    item.append(node("dt", label), node("dd", value));
    metrics.append(item);
  }
  panel.replaceChildren(metrics);
  const factors = (location.limiting_factors || []).filter(Boolean);
  const condition = factors[0] || location.weather?.short_forecast || location.score_delta_reason;
  panel.append(node("p", condition || "No condition summary available for this spot."));
  if (factors.length > 1) {
    const more = node("details", "");
    more.append(node("summary", "Other limiting conditions"));
    for (const factor of factors.slice(1)) more.append(node("p", factor));
    panel.append(more);
  }
}
function drawMap(report) {
  const locations = report.locations;
  const map = el("map"), sites = el("sites"), detail = el("detail");
  mapObserver?.disconnect();
  map.replaceChildren(); sites.replaceChildren(); detail.hidden = !locations.length;
  const [homeX, homeY] = project(-150.55, 60.51);
  const tiles = svg("g", {}), markers = svg("g", {});
  map.append(tiles, svg("image", {href:"assets/kenai-river.svg", x:homeX-320, y:homeY-94,
    width:640, height:188, "pointer-events":"none"}), markers);
  const points = locations.map(location => {
    const pin = location.access_pin ?? location;
    return Number.isFinite(pin.lon) && Number.isFinite(pin.lat) ? project(pin.lon,pin.lat) : null;
  });
  let x = homeX, y = homeY, zoom = 1, scale = 1, selected = 0;
  const buttons = [], pins = [], tileCache = new Map();
  function paint() {
    const w = map.clientWidth, h = map.clientHeight;
    if (!w || !h) return;
    scale = Math.min(w/640,h/188)*zoom;
    const width = w/scale, height = h/scale;
    x = Math.max(homeX-320,Math.min(homeX+320,x));
    y = Math.max(homeY-94,Math.min(homeY+94,y));
    const left = x-width/2, top = y-height/2;
    map.setAttribute("viewBox", [left,top,width,height].join(" "));
    const level = Math.max(8,Math.min(14,9+Math.round(Math.log2(scale))));
    const size = 256 * 2 ** (9-level), visible = new Set();
    for (let i=Math.floor(left/size); i<Math.ceil((left+width)/size); i++) {
      for (let j=Math.floor(top/size); j<Math.ceil((top+height)/size); j++) {
        const key = [level,i,j].join("/");
        visible.add(key);
        if (tileCache.has(key)) continue;
        const tile = svg("image",{class:"tile",x:i*size,y:j*size,width:size,height:size,
          href:"https://tile.openstreetmap.org/"+key+".png"});
        tileCache.set(key,tile); tiles.append(tile);
      }
    }
    for (const [key,tile] of tileCache) if (!visible.has(key)) {
      tile.remove(); tileCache.delete(key);
    }
    const placed = [];
    pins.forEach((pin,i) => {
      if (!pin) return;
      const [px,py] = points[i];
      const sx=(px-left)*scale, sy=(py-top)*scale;
      let dx=0, dy=0;
      // Keep offscreen sites at their true coordinates. Visible sites fan out in
      // screen pixels, with a leader back to the geographic point when displaced.
      if (sx>=0 && sx<=w && sy>=0 && sy<=h) {
        search: for (let ring=0;ring<=Math.ceil(Math.hypot(w,h)/46);ring++) {
          const steps=Math.max(1,8*ring);
          for (let k=0;k<steps;k++) {
            const angle=2*Math.PI*k/steps;
            const u=sx+46*ring*Math.cos(angle), v=sy+46*ring*Math.sin(angle);
            if (u<22 || u>w-22 || v<65 || v>h-25) continue;
            if (placed.some(([a,b])=>Math.hypot(u-a,v-b)<45)) continue;
            dx=u-sx;dy=v-sy;break search;
          }
        }
        placed.push([sx+dx,sy+dy]);
      }
      pin.setAttribute("transform",`translate(${px} ${py}) scale(${1/scale})`);
      pin.firstChild.setAttribute("x2",dx);
      pin.firstChild.setAttribute("y2",dy);
      pin.lastChild.setAttribute("transform",`translate(${dx} ${dy})`);
    });
    el("closer").disabled = zoom >= 16;
    el("farther").disabled = zoom <= 1;
  }
  function showSpotCharts(location) {
    const panel = el("spot-charts");
    panel.hidden = false;
    el("spot-heading").textContent = "Ratings and history · " + location.name;
    showRunHistory(el("spot-history"),activeRunHistory,location);
    bars("spot-access", [["Bank", location.bank_fishing_score], ["Boat", location.boat_fishing_score]]);
    bars("spot-species", spotSpecies.map(([name,key]) => [name,location[key+"_score"]]));
  }
  el("spot-charts").hidden = true;
  function select(i,center=false) {
    selected = i;
    buttons.forEach((b,j) => b.setAttribute("aria-pressed",String(i===j)));
    pins.forEach((p,j) => p?.querySelector(".dot").setAttribute("fill",i===j?"#a24e1b":"#194e49"));
    if (pins[i]) markers.append(pins[i]);
    if (center && points[i]) { [x,y]=points[i]; zoom=Math.max(4,zoom); paint(); }
    const l = locations[i];
    el("trip-heading").textContent = l.name;
    const waters = report.spot_rules?.spots?.find(spot => spot.location_id === l.id)?.waters || [];
    const ruleCue = waters.length > 1 ? "Rules vary across the waters at this spot." :
      waters.length ? waters[0].water : "Water-specific rules unavailable.";
    el("trip-rule-cue").replaceChildren(node("span", ruleCue + " "),
      Object.assign(node("a", "Check rules and hazards"), {href:"#spot-rules"}));
    showTripSummary(el("trip-summary"), l);
    el("trip-rule-cue").append(node("span", " · " + recordedWeather(l.nws_check)));
    renderSpotRules(el("spot-rules"), l, report);
    renderSpotObservations(el("spot-observations"), activeRunHistory, l, report);
    if (center) {
      showSpotCharts(l);
      // Keep the selected marker and the beginning of its charts together on small screens.
      const rect = map.getBoundingClientRect();
      window.scrollBy(0,rect.top + rect.height/2 - Math.min(100,innerHeight/6));
    }
  }
  renderSpotComparison(el("spot-compare"), locations, i => {
    select(i, true);
    el("trip-heading").focus();
  });
  locations.forEach((l,i) => {
    const b = node("button",(i+1)+" · "+l.name.split(" / ")[0]);
    buttons.push(b); sites.append(b); b.onclick=()=>select(i,true);
    if (!points[i]) return;
    const pin=svg("g",{cursor:"pointer","aria-label":l.name});
    const head=svg("g",{}), label=svg("text",{y:5,"text-anchor":"middle",fill:"white","font-size":14});
    label.textContent=i+1;
    head.append(svg("circle",{r:22,fill:"transparent"}),svg("circle",{class:"dot",r:14,
      stroke:"white","stroke-width":2}),label);
    pin.append(svg("line",{x1:0,y1:0,x2:0,y2:0,stroke:"#194e49","stroke-width":1,"pointer-events":"none"}),head);
    pins[i]=pin; markers.append(pin);
    pin.onclick=()=>{if (!dragged) select(i,true);};
  });
  let dragged=false, drag=null;
  map.onpointerdown=e=>{
    if (!e.isPrimary || e.button!==0) return;
    dragged=false; drag={id:e.pointerId,px:e.clientX,py:e.clientY,x,y};
  };
  map.onpointermove=e=>{
    if (!drag || drag.id!==e.pointerId) return;
    const dx=e.clientX-drag.px, dy=e.clientY-drag.py;
    if (!dragged && Math.hypot(dx,dy)<5) return;
    dragged=true; map.setPointerCapture(e.pointerId);
    x=drag.x-dx/scale; y=drag.y-dy/scale; paint();
  };
  map.onpointerup=map.onpointercancel=()=>{ drag=null; };
  map.onpointerleave=()=>{if (!dragged) drag=null;};
  el("closer").onclick=()=>{if (zoom===1 && points[selected]) [x,y]=points[selected]; zoom=Math.min(16,zoom*2);paint();};
  el("farther").onclick=()=>{zoom=Math.max(1,zoom/2);if(zoom===1){x=homeX;y=homeY;}paint();};
  el("fit").onclick=()=>{el("spot-charts").hidden=true;zoom=1;x=homeX;y=homeY;paint();};
  mapObserver=new ResizeObserver(paint);mapObserver.observe(map);
  if (locations.length) select(0); else sites.textContent="No access points in this run.";
  paint();
}
function render(r, saved) {
  if (r.schema_version !== "1.0.0" || !Array.isArray(r.locations) ||
      !Array.isArray(r.source_health)) throw Error("Unsupported report");
  el("results").hidden = true;
  const expires = Date.parse(r.expires_at);
  el("date").textContent = `${saved ? "Saved" : "Latest"} run · ${r.report_date} · ${r.report_status}` +
    (expires <= Date.now() ? " · Snapshot expired" : "");
  const advisory = el("advisory");
  advisory.replaceChildren(node("strong","Restrictions & hazards · "));
  const notices = r.priority_notices?.map(n => n.label + " — " + n.title)
    ?? [...(r.emergency_orders || []), ...(r.alerts || [])].map(n => n.title);
  advisory.append(node("span", notices.join(" • ") || "No priority notices listed."));
  advisory.append(" Verify current ", Object.assign(node("a","ADF&G orders"),
    {href:"https://www.adfg.alaska.gov/sf/EONR/"}), " and ",
    Object.assign(node("a","weather alerts"),{href:"https://alerts.weather.gov/"}), ".");
  let quick = el("river-quick-look");
  if (!quick) {
    quick = node("section", "");
    quick.id = "river-quick-look";
    advisory.after(quick);
  }
  renderRiverQuickLook(quick, r, expires);
  drawMap(r);
  bars("scores",r.locations.map(l => [l.name,l.score]));
  bars("confidence",r.locations.map(l => [l.name,l.confidence == null ? null : Math.round(100*l.confidence)]),"%");
  bars("species",(r.species_scores || []).map(s => [s.species,s.score]));
  const counts = new Map();
  for (const s of r.source_health) {
    const key = s.freshness_status || "unknown";
    counts.set(key,(counts.get(key) || 0)+1);
  }
  bars("sources",[...counts].map(([key,n]) =>
    [`${key} · ${n} of ${r.source_health.length}`,Math.round(100*n/r.source_health.length)]),"%");
  const passage = el("passage");
  passage.replaceChildren();
  for (const run of r.run_comparisons || []) {
    const chart = node("div", "");
    passage.append(node("strong", [run.run, run.station_id, run.observed_on].filter(Boolean).join(" · ")), chart);
    bars(chart, [["Daily count", run.daily_count], ["Historical median", run.historical_median]],
      "", Math.max(1, run.daily_count || 0, run.historical_median || 0));
  }
  if (!passage.children.length) passage.textContent = "No passage comparison available for this run.";
  el("results").hidden = false;
}
function renderRiverQuickLook(panel, report, expires) {
  const pending = report.spot_rules?.unresolved_orders;
  const items = node("dl", "");
  items.className = "river-metrics";
  for (const [label, value] of [
    ["Report freshness", !Number.isFinite(expires) ? "Unknown" :
      expires <= Date.now() ? "Expired" : "Within report window"],
    ["Notices needing review", Array.isArray(pending) ? String(pending.length) : "Unknown"],
    ["River rating", Number.isFinite(report.overall_score) ?
      report.overall_score + "/100" + (report.overall_status ? " · " + report.overall_status : "") : "Unavailable"],
  ]) {
    const group = node("div", "");
    group.append(node("dt", label), node("dd", value));
    items.append(group);
  }
  panel.replaceChildren(node("h2", "River quick look"), items);
}
let request = 0;
async function load(file) {
  const current = ++request;
  try {
    let report;
    if (file) report = JSON.parse(await file.text());
    else {
      const response = await fetch("v1/latest.json",{cache:"no-cache"});
      if (!response.ok) throw Error("Report unavailable");
      report = await response.json();
    }
    let history = [];
    if (!file) {
      try {
        const response = await fetch("v1/run-history.json",{cache:"no-cache"});
        if (response.ok) {
          const archived = await response.json();
          const index = archived.findIndex(row => row.expires_at === report.expires_at);
          if (index >= 0) history = archived.slice(0,index+1);
        }
      } catch { /* A missing archive must not hide the current report. */ }
    }
    if (current === request) {
      activeRunHistory = history;
      render(report, Boolean(file));
    }
  } catch {
    if (current !== request) return;
    el("results").hidden = true;
    el("date").textContent = "Could not read this report. Open a saved engine JSON file or reload to retry.";
  }
}
el("file").onchange = event => { if (event.target.files[0]) load(event.target.files[0]); };
load();
