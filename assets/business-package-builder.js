(function(){
"use strict";
const el=id=>document.getElementById(id);
const root=el("package-builder");
if(!root||!window.SuncoastPricing)return;
const ids=["users","tenant","email","migrate","aura","privacy","management","web","maintenance","plan","fix","hours"];
const money=n=>new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"}).format(n);
function calc(){
 const users=Math.max(1,Math.min(50,Math.floor(Number(el("users").value)||1)));
 ["migrate","privacy"].forEach(id=>{el(id).max=users;if(Number(el(id).value)>users)el(id).value=users});
 el("email").disabled=el("tenant").checked;
 if(el("tenant").checked)el("email").checked=false;
 el("plan").querySelector('[value="essentials"]').disabled=users>2;
 el("plan").querySelector('[value="office"]').disabled=users>5;
 if((users>2&&el("plan").value==="essentials")||(users>5&&el("plan").value==="office"))el("plan").value="custom";
 const s=Object.fromEntries(ids.map(id=>[id,el(id).type==="checkbox"?el(id).checked:el(id).value]));
 const result=window.SuncoastPricing.estimate(s);
 el("estimate-totals").textContent="Known one-time: "+money(result.once)+" · Known monthly: "+money(result.monthly);
 el("estimate-lines").textContent=result.lines.map(l=>l.label+" — "+money(l.amount)+(l.billing==="monthly"?"/month":"")).concat(result.quote.map(q=>q+" — quote required")).join("\n");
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
 help.value=existing+"\n\n--- Package estimate ---\nUsers: "+el("users").value+"\n"+el("estimate-lines").textContent+"\n"+el("estimate-totals").textContent+"\nSubject to scope, licensing and vendor review.";
 help.scrollIntoView({block:"center"});help.focus({preventScroll:true});
});
const params=new URLSearchParams(location.search);
const allowed={email:"email",aura:"aura",management:"management",tenant:"tenant"};
for(const key of Object.keys(allowed))if(params.get(key)==="1")el(allowed[key]).checked=true;
if(["starter","business"].includes(params.get("web")))el("web").value=params.get("web");
if(params.get("privacy")==="1")el("privacy").value=1;
calc();
})();