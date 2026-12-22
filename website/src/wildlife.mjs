import {element} from "./pilot.mjs"
import {localDay} from "./day-plan.mjs"

const seasons = ["Winter","Spring","Summer","Fall"]
const sources = {
  GBIF:["eBird via GBIF · CC BY 4.0","https://doi.org/10.15468/aomfnb"],
  iNaturalist:["iNaturalist · CC0","https://www.inaturalist.org/"],
  OBIS:["Happywhale via OBIS · CC0","https://doi.org/10.82144/4991ec34"]
}

export function tripSeason(date) {
  return seasons[Math.floor(Number(date.slice(5,7))/3)%4]
}

export function historyMatches(rows,items,{season,topic,area},today) {
  const visible = new Map(items.filter(i=>i.category==="Wildlife" && i.level==="Verified" &&
    i.checked<=today && today<i.review_by).map(i=>[i.id,i]))
  const results = []
  for (const group of rows) {
    if (!(today<group.review_by) || area && area!==group.area) continue
    const outings = group.activities.map(id=>visible.get(id)).filter(Boolean)
    const species = group.species.filter(s=>(!season || s.seasons.includes(season)) &&
      (!topic || topic===(s.provider==="OBIS" ? "Marine life" : "Birds")))
    if (species.length && outings.length) results.push({area:group.area,outings,species})
  }
  return results
}

export function drawHistory(container,rows,items,filters,add) {
  const groups = historyMatches(rows,items,filters,localDay(Date.now()))
  container.replaceChildren()
  if (!groups.length) {
    container.append(element("p","No reviewed regional records match. Try another season or interest."))
    return
  }
  for (const {area,species,outings} of groups) {
    const box = element("article")
    box.append(element("h3",area))
    for (const record of species) {
      const line = element("p")
      line.append(element("strong",record.name)," · "+record.seasons.join(" / "))
      box.append(line)
    }
    for (const provider of new Set(species.map(s=>s.provider))) {
      const [name,href] = sources[provider]
      const link = element("a",name+" ↗")
      Object.assign(link,{href,target:"_blank",rel:"noopener noreferrer"})
      box.append(link)
    }
    box.append(element("small","Related activities in the region"))
    for (const outing of outings) {
      const action = element(add ? "button" : "a",outing.name+" · "+outing.hub+(add ? " ＋" : " →"))
      if (add) {
        action.type = "button"
        action.onclick = ()=>add(outing.id)
      } else action.href = "./itinerary.html#activity="+encodeURIComponent(outing.id)
      box.append(action)
    }
    container.append(box)
  }
}
