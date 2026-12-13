(function(){
"use strict";
const el=id=>document.getElementById(id==="email"?"package-email-security":id);
const root=el("package-builder");
if(!root||!window.SuncoastPricing)return;
const ids=["users","msStatus","tenant","email","migrate","aura","auraUsers","privacy","management","managementCovered","web","maintenance","plan","fix","hours"];
const money=n=>new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"}).format(n);
function calc(){
 const users=Math.max(1,Math.min(50,Math.floor(Number(el("users").value)||1)));
 ["migrate","privacy","auraUsers"].forEach(id=>{el(id).max=users;if(Number(el(id).value)>users)el(id).value=users});
 el("auraUsers").disabled=!el("aura").checked;
 const status=el("msStatus").value;
 el("tenant").disabled=status!=="new";
 el("tenant").checked=status==="new";
 el("management").disabled=status==="other";
 el("managementCovered").disabled=status==="other"||!el("management").checked;
 el("migrate").disabled=status==="other";
 if(status==="other"){el("management").checked=false;el("managementCovered").checked=false;el("migrate").value=0;}
 el("email").disabled=el("tenant").checked;
 if(el("tenant").checked)el("email").checked=false;
 el("plan").querySelector('[value="essentials"]').disabled=users>2;
 el("plan").querySelector('[value="office"]').disabled=users>5;
 if((users>2&&el("plan").value==="essentials")||(users>5&&el("plan").value==="office"))el("plan").value="custom";
 if(!el("management").checked)el("managementCovered").checked=false;
 const s=Object.fromEntries(ids.map(id=>[id,el(id).type==="checkbox"?el(id).checked:el(id).value]));
 const result=window.SuncoastPricing.estimate(s);
 el("estimate-totals").textContent="Known one-time: "+money(result.once)+" · Known monthly: "+money(result.monthly)+" · Known annual: "+money(result.annual)+" · Known first year: "+money(result.once+12*result.monthly+result.annual);
 el("estimate-lines").textContent=result.lines.map(l=>l.label+" — "+money(l.amount)+(l.billing==="monthly"?"/month":l.billing==="annual"?"/year":"")).concat(result.quote.map(q=>q+" — quote required")).join("\n");
 el("estimate-status").textContent=result.count+" distinct service types selected. "+(result.count<2?"Select at least two, or contact us for a single service.":"Ready to request a consultation.");
 el("package-request").disabled=result.count<2;
 return result;
}
root.addEventListener("input",calc);root.addEventListener("change",calc);
el("package-request").addEventListener("click",()=>{
 const result=calc();if(result.count<2)return;
 const form=document.getElementById("leadForm");
 const help=form&&form.elements.namedItem("help");
 if(!help)return;
 const existing=help.value.split("\n\n--- Package estimate ---")[0];
 help.value=existing+"\n\n--- Package estimate ---\nUsers: "+el("users").value+"\nMicrosoft 365: "+el("msStatus").value+"\n"+el("estimate-lines").textContent+"\n"+el("estimate-totals").textContent+"\nSubject to scope, licensing and vendor review.";
 help.scrollIntoView({block:"center"});help.focus({preventScroll:true});
});
const params=new URLSearchParams(location.search);
const allowed={email:"email",aura:"aura",management:"management"};
if(params.get("tenant")==="1")el("msStatus").value="new";
for(const key of Object.keys(allowed))if(params.get(key)==="1")el(allowed[key]).checked=true;
if(["starter","business"].includes(params.get("web")))el("web").value=params.get("web");
if(params.get("privacy")==="1")el("privacy").value=1;
calc();
})();