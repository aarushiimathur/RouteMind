import {test} from "node:test";
import assert from "node:assert/strict";
import {parseReply,summarise} from "../src/lib/itinerary.ts";

test("preserves saved sections, exclusions and coordinates",()=>{
  const routeMind={route:"Bengaluru → Goa",stats:"513 km • 9h driving",days:[{index:1,
    path:[[12,77],[13,76]],sections:[{url:"https://www.google.com/maps/dir/?api=1",label:"Day 1"}],
    stops:[{name:"Fuel",selected:false,kind:"FUEL"}]}]};
  const plan=parseReply(JSON.stringify({routeMind})).itinerary;
  assert.deepEqual(plan,routeMind);
  assert.equal(summarise(plan).distanceKm,513);
});
test("renders older saved itineraries",()=>{
  const plan=parseReply("TRIP\nA → B\n40 km • 50 min\nDAY 1\nA → B\nLUNCH\nCafe\nARRIVAL\nB").itinerary;
  assert.equal(plan.days[0].stops[0].name,"Cafe");
  assert.equal(summarise(plan).destination,"B");
});
test("preserves ordinary replies",()=>assert.equal(parseReply("Where from?").text,"Where from?"));

test("preserves stop-specific dietary and washroom evidence on saved trips", () => {
  const stop = { name: "Cafe", kind: "LUNCH", dietary: "likely", washroom: "restricted" };
  const routeMind = { days: [{ index: 1, stops: [stop] }] };
  assert.deepEqual(parseReply(JSON.stringify({ routeMind })).itinerary.days[0].stops[0], stop);
});
