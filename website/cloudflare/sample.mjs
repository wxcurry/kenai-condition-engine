export function validateSample(record, expected) {
  const body = expected ? record.vacation : record.data
  const rows = expected ? body.windows : body.stations
  const version = expected ? body.schema_version : record.schema_version
  if (version !== "1.0.0" || body.mode !== "synthetic" || !/^[a-f0-9]{64}$/.test(record.release) ||
      rows.map(r=>r.station_id).join() !== "40,41") throw Error("Invalid test issue")
  if (expected) {
    if (record.release !== expected.release ||
        Object.entries(expected.dates).some(([k,v])=>JSON.stringify(v)!==JSON.stringify(body.request[k])) ||
        rows.some(r=>r.start!==expected.dates.start || r.end!==expected.dates.end || r.run_id!=="420"))
      throw Error("Mismatched test comparison")
  } else if (rows.some(r=>!Number.isSafeInteger(r.daily_count) || r.daily_count<0 ||
      !Number.isFinite(Date.parse(r.day)) || r.day>body.alaska_date) ||
      record.criteria.minimum_days !== 2 || record.criteria.minimum_count !== 100) {
    throw Error("Invalid sample")
  }
}
