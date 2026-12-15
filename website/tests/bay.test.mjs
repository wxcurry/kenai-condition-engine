import test from "node:test"
import assert from "node:assert/strict"
import {assess,bayText} from "../src/bay.mjs"

const trip = {
  trip:"Kachemak Bay water taxi",outbound:"Booked",operator:"Test outbound",dock:"Dock",
  ready:"2027-07-10T08:30",depart:"2027-07-10T09:00",lead:"30",landing:"Beach",
  ashore:"2027-07-10T10:00",route:"Saddle Trail",variant:"Test junction",path:true,
  start:"2027-07-10T13:00",duration:"60",buffer:"15",inbound:"Booked",carrier:"Test return",
  pickup:"Cove",opens:"2027-07-10T14:45",closes:"2027-07-10T15:00",advance:"30",
  returnDock:"Dock B",home:"2027-07-10T16:00",deadline:"2027-07-10T16:00",instructions:"Operator fallback",
  backup:"Offline instructions",service:true,conditions:true
}

test("each boundary uses the conservative end of its own window",()=>{
  assert.ok(assess(trip).fits)
  assert.equal(assess({...trip,advance:"0",buffer:"16"}).fits,false)
  for (const edit of [{lead:"31"},{buffer:"16"},{advance:"31"},{duration:"61"},
    {deadline:"2027-07-10T15:59"},{opens:"2027-07-10T14:44"},{closes:trip.home},
    {ashore:trip.depart},{ready:"2027-03-14T02:15"},{lead:""},{duration:"-1"}])
    assert.equal(assess({...trip,...edit}).fits,false,JSON.stringify(edit))
})

test("no substitute boat, signal, tram or disputed trail is assumed",()=>{
  for (const key of ["outbound","inbound"])
    for (const status of ["Canceled","Delayed","Unconfirmed",""])
      assert.equal(assess({...trip,[key]:status}).fits,false)
  for (const edit of [{route:"Emerald Lake Loop"},{route:"Other or disputed"},{tram:true},
    {path:false},{pickup:" "},{returnDock:""},{instructions:""},{backup:""},{conditions:false},
    {route:"Landing only"},{route:"Seldovia town transfer"},{trip:"Seldovia ferry"}])
    assert.equal(assess({...trip,...edit}).fits,false)
})

test("Seldovia overnight requires lodging, retains dates, contacts and fallback",()=>{
  const overnight = {...trip,trip:"Seldovia ferry",route:"Seldovia town transfer",
    start:"2027-07-12T13:00",opens:"2027-07-12T14:45",closes:"2027-07-12T15:00",
    home:"2027-07-12T16:00",deadline:"2027-07-12T16:00"}
  assert.ok(!assess(overnight).fits)
  const full = {...overnight,stay:true,overnight:"Test lodging"}
  assert.ok(assess(full).fits)
  const copy = bayText(full)
  for (const value of [full.ashore,full.opens,full.closes,full.carrier,full.returnDock,full.instructions,full.backup])
    assert.ok(copy.includes(value))
  assert.match(bayText({...full,inbound:"Canceled"}),/^Hold/)
})
