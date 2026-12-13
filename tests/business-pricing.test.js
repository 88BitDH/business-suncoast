"use strict";
const assert=require("node:assert/strict");
const {estimate}=require("../assets/business-pricing.js");
const cases=[
  [
    "tenant no double charge",
    {
      "users": 1,
      "tenant": true,
      "email": true
    },
    495,
    0,
    0,
    1
  ],
  [
    "launch",
    {
      "users": 1,
      "tenant": true,
      "web": "starter"
    },
    1194,
    0,
    0,
    2
  ],
  [
    "complete launch",
    {
      "users": 1,
      "tenant": true,
      "web": "business"
    },
    2244,
    0,
    0,
    2
  ],
  [
    "three users, one migration",
    {
      "users": 3,
      "tenant": true,
      "migrate": 1
    },
    745,
    0,
    0,
    1
  ],
  [
    "office and maintenance",
    {
      "users": 5,
      "plan": "office",
      "maintenance": true
    },
    0,
    423,
    0,
    2
  ],
  [
    "plan user limit",
    {
      "users": 3,
      "plan": "essentials"
    },
    0,
    0,
    0,
    1
  ],
  [
    "five Aura, two DeleteMe",
    {
      "users": 5,
      "aura": true,
      "privacy": 2
    },
    0,
    75,
    360,
    2
  ],
  [
    "selected Aura seats",
    {
      "users": 5,
      "aura": true,
      "auraUsers": 2,
      "privacy": 1
    },
    0,
    30,
    180,
    2
  ],
  [
    "seat cap",
    {
      "users": 2,
      "aura": true,
      "auraUsers": 9,
      "privacy": 9
    },
    0,
    30,
    360,
    2
  ],
  [
    "two onsite hours",
    {
      "users": 1,
      "fix": "onsite",
      "hours": 2
    },
    318,
    0,
    0,
    1
  ],
  [
    "M365 standalone plus Aura",
    {
      "users": 5,
      "management": true,
      "msStatus": "existing",
      "aura": true
    },
    0,
    150,
    0,
    2
  ],
  [
    "non-M365 no management",
    {
      "users": 5,
      "management": true,
      "msStatus": "other"
    },
    0,
    0,
    0,
    0
  ],
  [
    "combined startup",
    {
      "users": 3,
      "tenant": true,
      "web": "starter",
      "aura": true,
      "auraUsers": 3,
      "privacy": 1,
      "maintenance": true
    },
    1344,
    119,
    180,
    5
  ],
  [
    "one seat minimum",
    {
      "users": 1,
      "management": true
    },
    0,
    49,
    0,
    1
  ],
  [
    "three seats minimum",
    {
      "users": 3,
      "management": true
    },
    0,
    49,
    0,
    1
  ],
  [
    "existing coverage",
    {
      "users": 5,
      "management": true,
      "managementCovered": true
    },
    0,
    0,
    0,
    0
  ],
  [
    "plan overlap deferred",
    {
      "users": 5,
      "management": true,
      "plan": "office"
    },
    0,
    349,
    0,
    2
  ],
  [
    "new tenant plus management",
    {
      "users": 1,
      "tenant": true,
      "management": true
    },
    495,
    49,
    0,
    2
  ]
];
for(const [name,input,once,monthly,annual,count] of cases){const r=estimate(input);assert.deepEqual([r.once,r.monthly,r.annual,r.count],[once,monthly,annual,count],name);console.log("PASS",name);}
assert.equal(estimate({users:5,management:true,plan:"office"}).quote.length,1);
console.log("All pricing tests passed.");
