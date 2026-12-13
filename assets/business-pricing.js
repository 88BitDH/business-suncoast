/* Owner-approved customer starting rates; vendor enrollment subject to eligibility and terms. */
(function(root){
"use strict";
const catalog={
  "version": "2026-12-13-review3",
  "rates": {
    "email": 349,
    "tenant": 495,
    "mailbox": 75,
    "migration": 175,
    "starter": 699,
    "business": 1749,
    "maintenance": 74,
    "remote": 125,
    "onsite": 159,
    "essentials": 149,
    "office": 349,
    "managedPerUser": 99,
    "managedMinimum": 500
  },
  "vendorServices": {
    "aura": 15,
    "deleteme": 180,
    "m365Management": 15,
    "m365Minimum": 49
  },
  "limits": {
    "essentialsUsers": 2,
    "officeUsers": 5
  },
  "startup": {
    "secure": 495,
    "launch": 1194,
    "complete": 2244
  }
};
function estimate(s){
 const r=catalog.rates;
 const n=(v,max=50)=>Math.max(0,Math.min(max,Math.floor(Number(v)||0)));
 const users=Math.max(1,n(s.users));
 const migrate=n(s.migrate,users);
 const tenant=!!s.tenant;
 const additionalNew=tenant?Math.max(0,users-1-Math.min(migrate,users-1)):0;
 const lines=[];const quote=[];const groups=new Set();
 const add=(label,amount,billing,group)=>{lines.push({label,amount,billing});groups.add(group)};
 if(tenant)add("Tenant, domain and first mailbox with email authentication",r.tenant,"once","email");
 else if(s.email)add("Email authentication for one domain",r.email,"once","cyber");
 if(additionalNew)add("Additional new mailboxes × "+additionalNew,additionalNew*r.mailbox,"once","email");
 if(migrate)add("Mailbox migrations × "+migrate,migrate*r.migration,"once","email");
 if(s.web==="starter"||s.web==="business")add(s.web==="starter"?"One-page website":"Five-page website",r[s.web],"once","branding");
 if(s.maintenance)add("Website maintenance",r.maintenance,"monthly","maintenance");
 const auraUsers=s.aura?Math.min(users,Math.max(1,n(s.auraUsers===undefined?users:s.auraUsers,users))):0;
 if(auraUsers)add("Aura protection (starting rate) × "+auraUsers+" users",auraUsers*catalog.vendorServices.aura,"monthly","aura");
 const privacy=n(s.privacy,users);
 if(privacy)add("DeleteMe Gold × "+privacy+" people",privacy*catalog.vendorServices.deleteme,"annual","privacy");
 if(s.management&&s.msStatus!=="other"){if(s.managementCovered){/* already covered; no additional fee */}else if(s.plan&&s.plan!=="none"){quote.push("Microsoft 365 administration: reconcile with selected IT plan before pricing");groups.add("management")}else add("Microsoft 365 administration × "+users+" users (minimum $49)",Math.max(catalog.vendorServices.m365Minimum,users*catalog.vendorServices.m365Management),"monthly","management")}
 if(s.plan==="essentials"&&users<=2)add("Business Essentials",r.essentials,"monthly","managed");
 else if(s.plan==="office"&&users<=5)add("Office Care",r.office,"monthly","managed");
 else if(s.plan&&s.plan!=="none"){quote.push("Managed IT — scope and pricing review");groups.add("managed")}
 if(s.fix==="remote"||s.fix==="onsite")add("On-demand "+s.fix+" assistance × "+Math.max(1,n(s.hours,24))+" hour(s)",r[s.fix]*Math.max(1,n(s.hours,24)),"once","fix");
 return {lines,quote,count:groups.size,once:lines.filter(x=>x.billing==="once").reduce((a,x)=>a+x.amount,0),monthly:lines.filter(x=>x.billing==="monthly").reduce((a,x)=>a+x.amount,0),annual:lines.filter(x=>x.billing==="annual").reduce((a,x)=>a+x.amount,0)};
}
root.SuncoastPricing={catalog,estimate};
if(typeof module!=="undefined")module.exports=root.SuncoastPricing;
})(typeof window!=="undefined"?window:globalThis);
