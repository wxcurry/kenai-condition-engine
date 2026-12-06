"use strict";

const runTime = new Intl.DateTimeFormat("en-US",{timeZone:"America/Anchorage",year:"numeric",
  month:"short",day:"numeric",hour:"numeric",minute:"2-digit"});

const pointTime = new Intl.DateTimeFormat("en-US",{
  ...runTime.resolvedOptions(),second:"2-digit",timeZoneName:"short"
});

function ratingChange(current, previous) {
  if (!Number.isFinite(current) || !Number.isFinite(previous)) return "Rating change unavailable";
  const difference = current - previous;
  if (!difference) return "Fishing rating unchanged";
  return "Fishing rating " + (difference > 0 ? "up " : "down ") + Math.abs(difference) +
    (Math.abs(difference) === 1 ? " point" : " points");
}

function gaugeChange(current, previous) {
  if (!Number.isFinite(current?.stage_ft) || !Number.isFinite(previous?.stage_ft))
    return "Gauge change unavailable";
  if (!current.station || current.station !== previous.station)
    return "Gauge stations differ or are unidentified";
  // Older snapshots only recorded the newest time across all water parameters.
  const now = Date.parse(current.stage_observed_at), then = Date.parse(previous.stage_observed_at);
  if (!Number.isFinite(now) || !Number.isFinite(then)) return "Gauge observation times unavailable";
  if (now === then) return current.stage_ft === previous.stage_ft
    ? "No new gauge reading" : "Gauge value revised for the same observation";
  if (now < then) return "Gauge observation predates the previous run’s reading";
  const change = Number((current.stage_ft - previous.stage_ft).toFixed(6));
  if (!change) return "New gauge reading at the same level";
  return "Gauge level " + (change > 0 ? "up " : "down ") + Math.abs(change).toLocaleString(
    "en-US", {minimumFractionDigits:2, maximumFractionDigits:6}) + " ft";
}

function archivedGaugeTime(spot) {
  const observed = Date.parse(spot?.stage_observed_at);
  return Number.isFinite(observed) ? "Observed " + pointTime.format(observed)
    : "Observation time unavailable";
}

function recordedWeather(check) {
  const t = Date.parse(check?.checked_at);
  if (!Number.isFinite(t)) return "NWS point check not recorded.";
  const prefix = "NWS check " + pointTime.format(t) + ": ";
  if (check.verified !== true || !Array.isArray(check.notices))
    return prefix + (check.reason || "Result not verified.");
  return prefix + (check.notices.map(n => n.status === "active"
    ? "Active then: " + n.title + " · " + n.area
    : "Needs review: " + n.title + " · " + n.reason).join("; ") || "No active alerts returned.");
}

function pointChange(rows, values, i, water) {
  if (!i) return "No earlier run in this history.";
  const message = water ? gaugeChange(rows[i].spot, rows[i-1].spot)
    : ratingChange(values[i], values[i-1]);
  return message + " (compared with run " + i + ").";
}

function renderSpotObservations(panel, runs, location, report) {
  const water = location.water || {}, context = location.gauge_context;
  const station = water.nwis_site_id || water.monitoring_location_id || context?.station_id;
  const level = water.data_status === "current" && Number.isFinite(water.gage_height_ft)
    ? water.gage_height_ft.toFixed(2) + " ft" : "Unavailable";
  panel.replaceChildren(node("h4","Gauge height"), node("p",level + " · " +
    (context?.relationship || "Gauge relationship unavailable") + (station ? " (USGS " + station + ")" : "")));
  const observed = Date.parse(water.stage_observed_at);
  // Public saved reports may carry only a calendar date. It cannot establish elapsed hours.
  const exactRunTime = runs.at(-1)?.at || (/T/.test(report.generated_at) ? report.generated_at : null);
  const generated = Date.parse(exactRunTime);
  if (Number.isFinite(observed) && level !== "Unavailable") {
    const minutes = Math.floor((generated - observed) / 60000);
    const age = minutes < 60 ? minutes + " min" : minutes < 1440 ?
      Math.floor(minutes / 60) + " hr" : Math.floor(minutes / 1440) + " days";
    panel.append(node("p","Observed " + pointTime.format(observed) +
      (minutes >= 0 ? " · " + age + " before this run" : "")));
  } else {
    const stationTime = Date.parse(water.observed_at);
    panel.append(node("p","Gauge height observation time unavailable." +
      (Number.isFinite(stationTime) ? " Latest station observation across all water measurements was " +
        pointTime.format(stationTime) + "." : "")));
  }
  const current = runs.at(-1)?.spots?.[location.id], previous = runs.at(-2)?.spots?.[location.id];
  panel.append(node("h4","Since the previous run"), node("p",previous && current
    ? ratingChange(current.score, previous.score) + " · " + gaugeChange(current, previous) + "."
    : "No matching previous run is available for this spot."));
}

function trendGraph(rows, water) {
  const title = water ? "Water level" : "Fishing rating";
  const unit = water ? "ft" : "/100";
  const figure = node("figure","");
  const heading = node("figcaption",title);
  const values = rows.map(({spot}) => water ? spot?.stage_ft : spot?.score);
  const valid = values.filter(Number.isFinite);
  figure.append(heading);
  if (!valid.length) {
    figure.append(node("p","No readings in these runs."));
    return figure;
  }
  const format = value => water ? value.toFixed(2) : String(value);
  const last = values.at(-1);
  heading.append(node("strong",Number.isFinite(last) ? format(last)+" "+unit : "Latest unavailable"));
  // Leave headroom for a flat gauge series and keep rating axes comparable across spots.
  const low = water ? Math.floor((Math.min(...valid)-0.005)*10)/10 : 0;
  const high = water ? Math.ceil((Math.max(...valid)+0.005)*10)/10 : 100;
  const graph = svg("svg",{viewBox:"0 0 340 120",role:"group","aria-label":
    title+" by engine run, oldest to newest. Exact readings in the table below."});
  function label(x,y,text,anchor) {
    const t=svg("text",{x,y,"text-anchor":anchor}); t.textContent=text; graph.append(t);
  }
  const y = v => 12 + 78*(high-v)/(high-low);
  for (const v of [high,(low+high)/2,low]) {
    graph.append(svg("line",{x1:46,x2:324,y1:y(v),y2:y(v),class:"trend-grid"}));
    label(39,y(v)+4,format(v),"end");
  }
  const readout=node("p","Tap a point for its run details.");
  readout.className="trend-readout";
  readout.setAttribute("role","status");
  const controls=svg("g",{});
  let prev;
  rows.forEach(({spot,at},i) => {
    const x = rows.length===1 ? 185 : 48+274*i/(rows.length-1);
    label(x,110,String(i+1),"middle");
    const v=values[i];
    if (!Number.isFinite(v)) { prev=null; return; }
    if (prev && (!water || (spot.station && prev.station===spot.station))) {
      graph.append(svg("line",{x1:prev.x,y1:prev.y,x2:x,y2:y(v),class:"trend-line"}));
    }
    const dot=svg("circle",{cx:x,cy:y(v),r:3.8});
    const tip=svg("title",{}); tip.textContent=runTime.format(new Date(at))+" · "+format(v)+" "+unit;
    const control=svg("g",{role:"button",tabindex:"0","aria-pressed":"false",
      "aria-label":"Run "+(i+1)+", "+title+", "+v+" "+unit,class:"trend-point"});
    // Make the run's column tappable, including dots at the edges of the plot.
    control.append(tip,svg("rect",{x:x-21,y:0,width:42,height:118,fill:"transparent"}),dot);
    function inspect() {
      for (const other of controls.children) other.setAttribute("aria-pressed",String(other===control));
      const reading = water ? v.toLocaleString("en-US",{minimumFractionDigits:2,maximumFractionDigits:20})+" ft" : v+"/100";
      readout.replaceChildren(node("strong","Run "+(i+1)+" · "+pointTime.format(new Date(at))),
        node("span",title+" "+reading+" · "+(water ? archivedGaugeTime(spot)+" · " : "")+
          pointChange(rows,values,i,water)));
    }
    control.onclick=inspect;
    control.onkeydown=e=>{
      if (e.key==="Enter" || e.key===" ") {e.preventDefault();inspect();}
    };
    controls.append(control);
    prev={x,y:y(v),station:spot.station};
  });
  figure.className=water?"trend-water":"trend-rating";
  graph.append(controls);
  figure.append(graph,readout);
  return figure;
}

function showRunHistory(panel, runs, location) {
  panel.replaceChildren(node("h4","Recent runs at this spot"));
  if (!runs.length) {
    panel.append(node("p","No matching run history is available for this report."));
    return;
  }
  const rows = runs.map(run => ({at:run.at, spot:run.spots[location.id]}));
  const graphs=node("div",""); graphs.className="trend-graphs";
  graphs.append(trendGraph(rows,true),trendGraph(rows,false));
  panel.append(graphs,node("p","Run numbers go from oldest to newest. Spacing shows run order, regardless of elapsed time."));
  const table = node("table","");
  table.append(node("caption","Newest first · Alaska time · fishing ratings out of 100"));
  const heading = table.createTHead().insertRow();
  for (const title of ["Engine run","Gauge level","Fishing conditions","Weather at spot pin"]) heading.append(node("th",title));
  const body = table.createTBody();
  let runNumber = rows.length;
  for (const {at,spot} of [...rows].reverse()) {
    const row = body.insertRow();
    row.insertCell().textContent= (runNumber--) + " · " + runTime.format(new Date(at));
    const stage = row.insertCell();
    stage.textContent=Number.isFinite(spot?.stage_ft) ? spot.stage_ft.toFixed(2)+" ft" : "Unavailable";
    if (spot?.station) stage.append(node("small","Gauge "+spot.station));
    if (Number.isFinite(spot?.stage_ft)) stage.append(node("small",archivedGaugeTime(spot)));
    row.insertCell().textContent=Number.isFinite(spot?.score) ? spot.score+" · "+spot.status : "Unavailable";
    row.insertCell().textContent=recordedWeather(spot?.nws_check);
  }
  panel.append(table,node("p","Gauge height is measured at the assigned station. It does not measure depth at the access point."));
}
