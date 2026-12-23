// Shared browser and bridge capability. No page state, key, credentials or paid route.
export const DEMOS = Object.freeze({
  "ready": {country_state:"Fictional Site A",available_mw:20,required_mw:10,power_ready_now:true,utility_interconnection_status:"energized",grid_or_gas_to_power:"grid",energization_rfs_date:"2026-12-01",power_price_usd_mwh:45,price_scope:"power_only",land_size_acres:100,lease_sale_jv:"lease",fiber_availability:"on-site",water_availability:"available",permitting_status:"approved",expansion_capacity_mw:25,intended_use:"both",as_of:"2026-12-23"},
  "future": {country_state:"Fictional Site B",available_mw:0,required_mw:10,power_ready_now:false,utility_interconnection_status:"executed interconnection agreement",grid_or_gas_to_power:"grid",energization_rfs_date:"2027-07-01",power_price_usd_mwh:45,price_scope:"power_only",land_size_acres:120,lease_sale_jv:"lease",fiber_availability:"on-site",water_availability:"secured",permitting_status:"approved",expansion_capacity_mw:40,intended_use:"both",as_of:"2026-12-23"},
  "conflict": {country_state:"Fictional Site C",available_mw:20,required_mw:15,power_ready_now:true,utility_interconnection_status:"energized",grid_or_gas_to_power:"grid",energization_rfs_date:"2026-12-01",power_price_usd_mwh:45,price_scope:"unknown",land_size_acres:100,lease_sale_jv:"lease",fiber_availability:"on-site",water_availability:"available",permitting_status:"approved",expansion_capacity_mw:25,intended_use:"both",as_of:"2026-12-23",evidence:[{field:"available_mw",reference:"Fictional utility capacity statement",observed_on:"2026-12-20",claimed_value:10}]}
});
const API_URL=new URL("/v1/qualify", import.meta.url);
const summaries=(result)=>({
  classification:result.classification,
  assessment_date:result.assessment_date,
  intended_use:result.intended_use,
  tracks:[result.bitcoin_mining_readiness,result.ai_data_center_readiness].map(t=>({name:t.name,score:t.score,classification:t.classification,gates:t.gates,evidence:{known_input_weight_percent:t.evidence?.known_input_weight_percent,referenced_input_weight_percent:t.evidence?.referenced_input_weight_percent,independently_verified:false}})),
  major_blockers:result.major_blockers, recommended_next_questions:result.recommended_next_questions, warnings:result.warnings, economics:result.economics
});
export function publicProfiles(){return {ok:true,profiles:Object.keys(DEMOS).map(id=>({id,site:structuredClone(DEMOS[id]),synthetic:true}))};}
export async function qualifySite(site) {
  if(!site || typeof site!=="object" || Array.isArray(site) || JSON.stringify(site).length>16000)
    return {ok:false,reason:"Provide a bounded JSON object of non-confidential data. No qualification was calculated."};
  try{
    const response=await fetch(API_URL,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(site),credentials:"omit",redirect:"error",signal:AbortSignal.timeout(12000)});
    if (!response.ok) return {ok:false,reason:response.status===422?"Input validation failed; correct the stated values and units. No score was calculated.":"Qualification API unavailable. No score was calculated.",status:response.status};
    const result=await response.json();
    if (!result?.method?.hard_gates_override_weighted_score || !Array.isArray(result?.recommended_next_questions) ||
      !result.bitcoin_mining_readiness?.classification || !result.ai_data_center_readiness?.classification)
      return {ok:false,reason:"Required evidence-first response was not returned. No score can be trusted."};
    return {ok:true,report:summaries(result)};
  }catch(_){return {ok:false,reason:"Qualification API unavailable; do not invent or reuse a score. Recheck power status, current net firm MW, RFS, permits, fiber and cooling before retrying."};}
}
export async function qualifyDemo(id){return Object.hasOwn(DEMOS,id)?qualifySite(DEMOS[id]):{ok:false,reason:"Unknown public synthetic case. Use ready, future, or conflict."};}

export const exampleAction=()=>({name:"get_public_examples",description:"Read the three fictional public site profiles before using a demo. These are not real sales opportunities.",effect:"read",inputSchema:{type:"object",properties:{},additionalProperties:false},execute:publicProfiles});
export const demoAction=()=>({name:"qualify_demo",description:"Run the actual deterministic free site scorer for a public fictional case. Report both scores, the gate failures and questions exactly as returned.",effect:"read",inputSchema:{type:"object",properties:{id:{type:"string",enum:["ready","future","conflict"]}},required:["id"],additionalProperties:false},execute:({id})=>qualifyDemo(id)});
export const customAction=()=>({name:"qualify_reported_site",description:"Run the real free scorer on the explicitly supplied reported facts, not private files. Pass only values the visitor supplied; unknown facts must be omitted. Never infer missing numbers or claim independent verification. If API or validation fails, report no score.",effect:"read",inputSchema:{type:"object",properties:{site:{type:"object",additionalProperties:false,properties:{
 country_state:{type:"string",maxLength:200}, as_of:{type:"string"}, intended_use:{type:"string",enum:["Bitcoin mining","AI data center","both"]},
 available_mw:{type:"number",minimum:0},required_mw:{type:"number",minimum:0.001},power_ready_now:{type:"boolean"}, energization_rfs_date:{type:"string"},utility_interconnection_status:{type:"string"},grid_or_gas_to_power:{type:"string"},
 power_price_usd_kwh:{type:"number",minimum:0},power_price_usd_mwh:{type:"number",minimum:0},price_scope:{type:"string",enum:["all_in","power_only","unknown"]},land_size_acres:{type:"number",minimum:0},lease_sale_jv:{type:"string"},fiber_availability:{type:"string"},water_availability:{type:"string"},gas_availability:{type:"string"},permitting_status:{type:"string"},expansion_capacity_mw:{type:"number",minimum:0}
}}},required:["site"],additionalProperties:false},execute:({site})=>qualifySite(site)});
