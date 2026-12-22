import {streets} from "./access.mjs"
import {land,edges,hubs} from "./region.mjs"
import {areas} from "./fishing-data.mjs"
import {duration} from "./route.mjs"

const map = document.querySelector("#tripMap")
const svg = document.querySelector("#terrain")
const pins = document.querySelector("#pins")
const legs = document.querySelector("#legs")
const path = points => "M"+points.join("L")
function draw(d,kind) {
  const shape = document.createElementNS(svg.namespaceURI,"path")
  shape.setAttribute("d",d)
  shape.setAttribute("class",kind)
  svg.append(shape)
}
draw(land.map(points => path(points)+"Z").join(""),"land")
draw(edges.map(edge => path(edge[3])).join(""),"road")
draw(streets.map(path).join(""),"street")

let x,y,scale,locations,pan
function paint() {
  svg.classList.toggle("local",scale>6)
  for (const marker of svg.querySelectorAll("circle")) marker.setAttribute("r",6/scale)
  const w = map.clientWidth/scale
  const h = map.clientHeight/scale
  svg.setAttribute("viewBox",[x-w/2,y-h/2,w,h].join(" "))
  // Keep the first pin in each cluster at its real location. Zoom to separate stops.
  const visible = []
  for (const pin of pins.children) {
    const [a,b] = pin.point
    const group = visible.find(p => Math.hypot(a-p.point[0],b-p.point[1])*scale < 33)
    pin.hidden = !!group
    if (group) {
      group.textContent = group.number+"+"
      group.title += " / "+pin.name
      group.setAttribute("aria-label","Zoom to "+group.title)
      group.onclick = () => {
        x = group.point[0]
        y = group.point[1]
        scale = Math.max(scale*1.5,40/Math.hypot(a-x,b-y))
        paint()
      }
      continue
    }
    visible.push(pin)
    pin.textContent = pin.number
    pin.title = pin.name
    pin.setAttribute("aria-label",pin.name)
    pin.onclick = pin.selectDay
    pin.style.left = (50+100*(a-x)/w)+"%"
    pin.style.top = (50+100*(b-y)/h)+"%"
  }
}
function fit() {
  const points = locations.length > 1 ? locations : Object.values(hubs)
  const bounds = i => [points.reduce((v,p)=>Math.min(v,p[i]),Infinity),points.reduce((v,p)=>Math.max(v,p[i]),-Infinity)]
  const [left,right] = bounds(0)
  const [top,bottom] = bounds(1)
  x = (left+right)/2
  y = (top+bottom)/2
  scale = Math.min(500,(map.clientWidth-100)/(right-left || 1),(map.clientHeight-72)/(bottom-top || 1))
  paint()
}
new ResizeObserver(() => { if (map.clientWidth) fit() }).observe(map)
document.querySelectorAll("#zoom button").forEach((button,i) => {
  button.onclick = () => {
    if (i === 2) return fit()
    scale = Math.min(3000,Math.max(.1,scale*(i ? .67 : 1.5)))
    paint()
  }
})
svg.onpointerdown = e => {
  svg.setPointerCapture(e.pointerId)
  pan = [e.clientX,e.clientY,x,y]
}
svg.onpointermove = e => {
  if (!pan || !svg.hasPointerCapture(e.pointerId)) return
  x = pan[2]+(pan[0]-e.clientX)/scale
  y = pan[3]+(pan[1]-e.clientY)/scale
  paint()
}
svg.onlostpointercapture = () => { pan = null }

const all = document.querySelector("#allDays")
export function updateMap(plans,current,select) {
  all.onchange = () => updateMap(plans,current,select)
  const stops = plans.flatMap((plan,index) => all.checked || current === index ?
    plan.route.filter((s,i) => !(all.checked && index && !i && plan.departure)).map(s => ({...s,index})) : [])
  if (!all.checked && stops[0]?.from) {
    stops.unshift({site:stops[0].from,index:plans.slice(0,current).findLastIndex(p => p.route.length)})
  }
  locations = []
  svg.querySelectorAll(".drive,.park-layer,.water-layer").forEach(line => line.remove())
  const waters = new Set(stops.map(s=>s.water).filter(Boolean))
  document.querySelector("#waterLegend").hidden = !waters.size
  const boundaries = document.querySelector("#showAreas")
  boundaries.onchange = () => updateMap(plans,current,select)
  if (boundaries.checked) {
    const units = new Set([...waters].flatMap(w=>w.units))
    for (const key of units) draw(areas[key].lines.map(path).join(""),"water-layer fish-area")
  }
  const features = new Set(stops.map(s=>s.park).filter(Boolean))
  document.querySelector("#parkLegend").hidden = !features.size
  for (const {lines,category} of features) {
    for (const line of lines) locations.push(...line)
    if (category==="Cabin") {
      const marker = document.createElementNS(svg.namespaceURI,"circle")
      marker.setAttribute("class","park-layer park-cabin")
      marker.setAttribute("cx",lines[0][0][0])
      marker.setAttribute("cy",lines[0][0][1])
      svg.append(marker)
    } else {
      draw(lines.map(path).join(""),category==="Park" ? "park-layer" : "park-layer park-line")
    }
  }
  pins.replaceChildren()
  legs.replaceChildren()
  const numbers = new Map()
  let miles = 0
  for (const {site,index,leg,park,water} of stops) {
    if (leg?.points.length) {
      draw(path(leg.points),"drive")
      locations.push(...leg.points)
      miles += leg.miles
    }
    if (site && !numbers.has(site.node)) {
      const pin = document.createElement("button")
      numbers.set(site.node,numbers.size+1)
      pin.point = site.point
      locations.push(site.point)
      pin.number = numbers.size
      pin.name = site.name
      pin.classList.toggle("active",index === current)
      pin.selectDay = () => select(index)
      pins.append(pin)
    }
    const button = document.createElement("button")
    const access = site ? numbers.get(site.node)+" · "+site.name : "Access unknown"
    const feature = park || water
    button.textContent = feature ? feature.name+" · "+access : access
    button.classList.toggle("active",index === current)
    button.onclick = () => select(index)
    if (feature && leg?.miles===0) legs.append(" → Same road access → ")
    else if (leg !== undefined) legs.append(leg ? " → "+leg.miles.toFixed(1)+" mi · "+duration(leg.minutes)+" → " : " · Drive unknown · ")
    legs.append(button)
  }
  for (const water of waters) {
    for (const line of water.lines) locations.push(...line)
    draw(water.lines.map(path).join(""),"water-layer "+water.category.toLowerCase())
    if (water.contours) draw(water.contours.map(path).join(""),"water-layer contours")
    for (const station of [...(water.gauges || []),...(water.counters || [])]) {
      if (!station.point) continue
      const dot = document.createElementNS(svg.namespaceURI,"circle")
      const title = document.createElementNS(svg.namespaceURI,"title")
      title.textContent = station.id+" · "+(station.name || station.species)
      dot.append(title)
      dot.setAttribute("class","water-layer "+(station.species ? "counter" : "gauge"))
      dot.setAttribute("cx",station.point[0])
      dot.setAttribute("cy",station.point[1])
      svg.append(dot)
      locations.push(station.point)
    }
  }
  document.querySelector("#miles").textContent = miles ? "≈ "+miles.toFixed(1)+" mi mapped" : "Area overview"
  fit()
}
