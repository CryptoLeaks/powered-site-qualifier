import {qualifyDemo} from "./qualification.js";
const el=id=>document.getElementById(id);
for(const id of ["ready","future","conflict"]){
  el(id+"-demo").addEventListener("click",async()=>{
    el("demo-result").textContent="";
    el("demo-status").textContent="Assessing the fictional profile…";
    const result=await qualifyDemo(id);
    el("demo-status").textContent=result.ok?("Classification: "+result.report.classification):result.reason;
    el("demo-result").textContent=result.ok?JSON.stringify(result.report,null,2):"No current score available.";
  });
}
try{
  const {boot}=await import("./runtime/index.js");
  const base=new URL("./",import.meta.url).href;
  await boot("#agent-app",{originUrl:base,sandboxWorkerUrl:new URL("runtime/sandbox-worker.js",base).href});
  el("assistant-status").textContent="Browser agent loaded. Configure an authorized AI provider below to chat, or use the free cases above.";
}catch(error){
  el("assistant-status").textContent="Agent runtime unavailable. The deterministic assessment remains available.";
  console.error("Agent runtime startup",error);
}
