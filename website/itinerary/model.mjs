// Adapted from Dobidop/easyItinerary storage.js and itinerary.js. See LICENSE.txt.
export const key = 'kenai-scout.easyItinerary.v1'
export function getActiveTrip() {
  const data = JSON.parse(localStorage.getItem(key))
  return data?.trips.find(t => t.id === data.activeTripId)
}

export function saveTrip(trip) {
  localStorage.setItem(key, JSON.stringify({trips:[trip], activeTripId:trip.id}))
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
export function sortActivitiesByTime(activities) {
    activities.sort((a, b) => {
        // Activities with start time come first, sorted by time
        // Activities without start time keep their relative order at the end
        if (a.startTime && b.startTime) return a.startTime.localeCompare(b.startTime);
        if (a.startTime && !b.startTime) return -1;
        if (!a.startTime && b.startTime) return 1;
        return 0;
    });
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
