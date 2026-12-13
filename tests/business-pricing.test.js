"use strict";
const assert=require("node:assert/strict");
const {estimate}=require("../assets/business-pricing.js");
const cases=[
["tenant includes email auth",{users:1,tenant:true,email:true},495,0,1],
["startup plus one-page site",{users:1,tenant:true,web:"starter"},1194,0,2],
["startup plus five-page site",{users:1,tenant:true,web:"business"},2244,0,2],
["3 users, one migration, one additional new mailbox",{users:3,tenant:true,migrate:1},745,0,1],
["Office Care plus maintenance",{users:5,plan:"office",maintenance:true},0,423,2],
["over-limit Essentials becomes quote",{users:3,plan:"essentials"},0,0,1],
["vendor quote only",{users:5,aura:true,privacy:2},0,0,2],
["two onsite hours",{users:1,fix:"onsite",hours:2},318,0,1]
];
for(const [name,input,once,monthly,count] of cases){
 const r=estimate(input);assert.deepEqual([r.once,r.monthly,r.count],[once,monthly,count],name);
 console.log("PASS",name);
}
assert.equal(estimate({users:5,aura:true,privacy:2}).quote.length,2);
console.log("All pricing tests passed.");
