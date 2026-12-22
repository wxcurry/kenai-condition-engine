// Adapted from Dobidop/easyItinerary storage.js and itinerary.js. See LICENSE.txt.
const legacyKey = "kenai-scout.easyItinerary.v1"
export const key = "kenai-scout.easyItinerary.v2"

// Read the original single-trip save until the first successful library write.
// Never edit it: a failed migration or an old tab must not destroy a library.
export function readLibrary(storage = localStorage) {
  const raw = storage.getItem(key) ?? storage.getItem(legacyKey)
  if (raw === null) return {trips:[],activeTripId:null}
  const data = JSON.parse(raw)
  if (!Array.isArray(data?.trips) || data.trips.some(t => !t?.id || !t.days?.length) ||
      new Set(data.trips.map(t => t.id)).size !== data.trips.length) {
    throw Error("Could not read saved trips")
  }
  return data
}

export function activeTrip(data) {
  return data.trips.find(t => !t.archived && t.id === data.activeTripId)
}

export function copyTrip(trip, name) {
  return {...structuredClone(trip),id:crypto.randomUUID(),name,archived:false}
}

export function saveTrip(trip, previous, storage = localStorage) {
  const data = readLibrary(storage)
  const index = data.trips.findIndex(t => t.id === trip.id)
  const existing = data.trips[index]
  // If another tab edited or archived this trip, keep both versions.
  const conflict = JSON.stringify(existing) !== JSON.stringify(previous)
  const saved = conflict ? copyTrip(trip,trip.name.slice(0,51)+" (tab copy)") : trip
  if (conflict || index < 0) data.trips.push(saved)
  else data.trips[index] = saved
  data.activeTripId = saved.id
  storage.setItem(key,JSON.stringify(data))
  return {saved,conflict}
}

export function manageTrip(id,action,storage = localStorage) {
  const data = readLibrary(storage)
  const target = data.trips.find(t => t.id === id)
  if (!target) throw Error("Missing trip")
  if (action === "archive") {
    target.archived = true
    if (data.activeTripId === id) data.activeTripId = data.trips.find(t=>!t.archived)?.id ?? null
  } else if (action === "restore") {
    target.archived = false
    if (!activeTrip(data)) data.activeTripId = id
  } else if (action === "open" && !target.archived) {
    data.activeTripId = id
  } else throw Error("Invalid trip action")
  storage.setItem(key,JSON.stringify(data))
  return data
}

export function generateDaysFromDates(trip) {
  const count = (Date.parse(trip.endDate) - Date.parse(trip.startDate)) / 86400000 + 1
  if (!(count >= 1 && count <= 31)) throw Error("Choose between 1 and 31 days.")
  const byDate = new Map(trip.days.map(day => [day.date, day]))
  return Array.from({length:count}, (_, i) => {
    const date = new Date(Date.parse(trip.startDate) + i * 86400000).toISOString().slice(0,10)
    return byDate.get(date) ?? {date, activities:[]}
  })
}
const isOuting = stop => !String(stop.id).startsWith("wayside-")
export function sortActivitiesByTime(activities) {
    // Roadside breaks have an explicit route position, even between timed outings.
    const movable = activities.filter(isOuting)
    movable.sort((a, b) => {
        // Activities with start time come first, sorted by time
        // Activities without start time keep their relative order at the end
        if (a.startTime && b.startTime) return a.startTime.localeCompare(b.startTime);
        if (a.startTime && !b.startTime) return -1;
        if (!a.startTime && b.startTime) return 1;
        return 0;
    })
    let next = 0
    activities.forEach((stop,i) => {
      if (isOuting(stop)) activities[i] = movable[next++]
    })
}

// A row represents a time slot. Carry the notes with the outing.
export function moveStop(days,from,index,to,slot) {
  const source = days[from].activities
  const target = days[to].activities
  const times = target.map(stop => stop.startTime)
  const [stop] = source.splice(index,1)
  if (from === to) {
    target.splice(slot,0,stop)
    target.forEach((s,i) => { s.startTime = times[i] })
  } else {
    target.push(stop)
    sortActivitiesByTime(target)
  }
}
