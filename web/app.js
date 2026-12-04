"use strict";
const byId = id => document.getElementById(id);
const status = message => { byId("status").textContent = message; };
let credentialEpoch=0;
async function api(path, data) {
  const epoch=credentialEpoch;
  const token=byId("token").value;
  const options = {headers: {Authorization: "Bearer " + token,"X-ResearchOS-Auth":byId("auth-mode").value}};
  if (data !== undefined) {
    options.method = "POST";
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(data);
  }
  const response = await fetch("/api/" + path, options);
  const result = await response.json();
  if (epoch!==credentialEpoch || token!==byId("token").value) throw new Error("Credential changed; discarded response");
  if (!response.ok) throw new Error(result.error || "Request failed");
  return result;
}
function show(id, rows, title) {
  const target = byId(id);
  target.replaceChildren();
  for (const row of rows) {
    const item = document.createElement("details");
    const label = document.createElement("summary");
    label.textContent = title(row);
    const body = document.createElement("pre");
    body.textContent = JSON.stringify(row, null, 2);
    item.append(label, body);
    target.append(item);
  }
  if (!rows.length) target.textContent = "No records yet.";
}
let currentGraph = null;
function renderGraph() {
  const target=byId("graph-links");
  target.replaceChildren();
  if (!currentGraph) return;
  const chosen=byId("graph-focus").value;
  const nodes=new Map(currentGraph.nodes.map(n=>[n.id,n]));
  const edges=currentGraph.edges.filter(e=>e.source===chosen || e.target===chosen);
  if (!chosen) { target.textContent="Choose a node to explore its connections."; return; }
  if (!edges.length) { target.textContent="No linked nodes in this graph."; return; }
  for (const edge of edges) {
    const other=nodes.get(edge.source===chosen?edge.target:edge.source);
    const row=document.createElement("div");
    row.className="graph-link";
    const label=document.createElement("span");
    label.textContent=(edge.source===chosen?"→ ":"← ")+edge.relation.replaceAll("_"," ");
    const button=document.createElement("button");
    button.textContent=other.kind+" · "+other.label+" ("+other.id+")";
    button.onclick=()=>{byId("graph-focus").value=other.id;renderGraph();};
    row.append(label,button);
    target.append(row);
  }
}
async function loadGraph() {
  currentGraph=await api("graph");
  const focus=byId("graph-focus");
  const previous=focus.value;
  focus.replaceChildren(new Option("Choose a node",""));
  for (const node of currentGraph.nodes) focus.add(new Option(node.kind+" · "+node.label+" ("+node.id+")",node.id));
  if (currentGraph.nodes.some(n=>n.id===previous)) focus.value=previous;
  byId("graph-summary").textContent=currentGraph.nodes.length+" nodes · "+currentGraph.edges.length+" links. Recent graph scope; linked older evidence included.";
  renderGraph();
}
byId("graph-refresh").onclick=()=>run(loadGraph);
byId("graph-focus").onchange=renderGraph;
async function refresh() {
  const [data, overview, runs, me, portfolio] = await Promise.all([api("state"), api("overview"), api("workflows"), api("me"), api("portfolio")]);
  renderPortfolio(portfolio);
  byId("identity").textContent="Workspace: "+me.workspace+" · Principal: "+me.name+" · "+me.role;
  const metrics = byId("metrics");
  metrics.replaceChildren();
  for (const key of ["evidence","briefs","experiments","decisions","workflows","reviews","evaluations","pilot_plans","pilot_assessments","grounded_drafts","claim_reviews","lifecycle_events","ab_plans","ab_analyses","strategic_objectives","kpi_observations","strategic_initiatives","initiative_reviews","audit_events"]) {
    const tile=document.createElement("div");
    const count=document.createElement("strong");
    count.textContent=overview.counts[key];
    const label=document.createElement("span");
    label.textContent=key.replaceAll("_"," ");
    tile.append(count,label);
    metrics.append(tile);
  }
  byId("decisions-summary").textContent=Object.entries(overview.decision_status).map(([key,value])=>key+": "+value).join(" · ");
  show("workflows", runs.workflows, r=>"#"+r.id+" · "+(r.review?.outcome || r.packet.status)+" · "+r.packet.question);
  show("inventory", data.evidence, r => "#" + r.id + " · " + r.title + " · " + r.classification + " · " + r.lifecycle);
  show("grounded-records",data.records.filter(r=>r.kind==="grounded_draft"||r.kind==="claim_review"),r=>"#"+r.id+" · "+r.kind+" · "+r.payload.status);
  show("ab-records",data.records.filter(r=>r.kind==="ab_plan"||r.kind==="ab_analysis"),r=>"#"+r.id+" · "+r.kind+" · "+r.payload.title);
  show("pilot-records",data.records.filter(r=>r.kind==="pilot_plan"||r.kind==="pilot_assessment"),r=>"#"+r.id+" · "+r.kind+" · "+r.payload.title);
  show("evaluation-summary",data.records.filter(r=>r.kind==="evaluation").map(r=>({id:r.id,created:r.created,lexical:r.payload.modes.lexical.summary,concept:r.payload.modes.concept.summary,hybrid:r.payload.modes.hybrid?.summary??null})),r=>"#"+r.id+" · "+r.created);
  show("records", data.records, r => "#" + r.id + " · " + r.kind + " · " + (r.payload.title || r.payload.name || r.payload.question));
  show("audit", data.audit, r => r.created + " · " + r.actor + " · " + r.action + " · " + r.target);
  if (currentGraph) await loadGraph();
  status("Workspace connected. Showing latest 100 records per section.");
}
async function run(fn) {
  const epoch=credentialEpoch;
  try { await fn(); } catch (error) { if(epoch===credentialEpoch) status(error.message); }
}
async function submit(path, data) {
  const result = await api(path, data);
  byId("result").textContent = JSON.stringify(result, null, 2);
  await refresh();
}
byId("export").onclick = () => run(async () => {
  const data=await api("overview");
  const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:"application/json"}));
  const link=document.createElement("a");
  link.href=url;
  link.download="researchos-overview.json";
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
});
byId("inspect").addEventListener("submit", event => {
  event.preventDefault();
  const id=new FormData(event.currentTarget).get("id");
  if (!/^[1-9][0-9]{0,17}$/.test(id)) { status("Invalid evidence ID"); return; }
  byId("source-result").textContent="";
  run(async()=>{byId("source-result").textContent=JSON.stringify(await api("evidence/"+id),null,2);});
});
byId("refresh").onclick = () => run(refresh);
byId("demo").onclick = () => run(() => submit("demo", {}));
for (const id of ["evidence", "research", "experiment", "decision"]) {
  byId(id).addEventListener("submit", event => {
    event.preventDefault();
    const form = event.currentTarget;
    const data = Object.fromEntries(new FormData(form));
    let path = id;
    if (id === "evidence") data.shareable = form.elements.shareable.checked;
    if (id === "research") {
      path = event.submitter?.value || "search";
      data.external = form.elements.external.checked;
      data.consent = form.elements.consent.checked;
    }
    if (id === "experiment" || id === "decision") {
      path = id + "s";
      data.evidence_ids = data.evidence_ids.split(",").map(s => s.trim()).map(s => s ? Number(s) : null);
    }
    if (id === "experiment") for (const key of ["control", "treatment", "control_n", "treatment_n"]) data[key] = Number(data[key]);
    run(() => submit(path, data));
  });
}

for (const [id,path] of [["workflow","workflows"],["workflow-review","workflow-reviews"]]) {
  byId(id).addEventListener("submit",event=>{
    event.preventDefault();
    const data=Object.fromEntries(new FormData(event.currentTarget));
    if (id==="workflow-review") data.workflow_id=Number(data.workflow_id);
    run(()=>submit(path,data));
  });
}

byId("import-form").addEventListener("submit",event=>{
  event.preventDefault();
  const raw=new FormData(event.currentTarget).get("batch");
  run(()=>submit("import",JSON.parse(raw)));
});

byId("evaluation-form").addEventListener("submit",event=>{
  event.preventDefault();
  const raw=new FormData(event.currentTarget).get("cases");
  run(()=>submit("evaluations",{cases:JSON.parse(raw)}));
});
byId("metrics-refresh").onclick=()=>run(async()=>{
  byId("service-metrics").textContent="";
  byId("service-metrics").textContent=JSON.stringify(await api("metrics"),null,2);
});

byId("exchange-export").addEventListener("submit",event=>{
  event.preventDefault();
  const form=event.currentTarget;
  const data=Object.fromEntries(new FormData(form));
  const ids=data.evidence_ids.split(",").map(s=>s.trim());
  if (ids.some(s=>!/^\d+$/.test(s)||!Number.isSafeInteger(Number(s))||Number(s)<1)) {status("Invalid evidence IDs");return;}
  run(async()=>{
    const bundle=await api("exchange/export",{source_system:data.source_system,evidence_ids:ids.map(Number),confirm_export:form.elements.confirm_export.checked});
    const url=URL.createObjectURL(new Blob([JSON.stringify(bundle)],{type:"application/json"}));
    const link=document.createElement("a");
    link.href=url;
    link.download="researchos-evidence-exchange.json";
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
    await refresh();
  });
});
byId("exchange-import").addEventListener("submit",event=>{
  event.preventDefault();
  const raw=new FormData(event.currentTarget).get("bundle");
  run(()=>submit("exchange/import",JSON.parse(raw)));
});

for (const [id,path] of [["pilot-plan","pilot-plans"],["pilot-assessment","pilot-assessments"]]) {
  byId(id).addEventListener("submit",event=>{
    event.preventDefault();
    const raw=new FormData(event.currentTarget).get("payload");
    run(()=>submit(path,JSON.parse(raw)));
  });
}

byId("grounded-draft").addEventListener("submit",event=>{
  event.preventDefault();
  const form=event.currentTarget;
  const data=Object.fromEntries(new FormData(form));
  data.external=form.elements.external.checked;
  data.consent=form.elements.consent.checked;
  run(()=>submit("grounded-drafts",data));
});
byId("claim-review").addEventListener("submit",event=>{
  event.preventDefault();
  const raw=new FormData(event.currentTarget).get("payload");
  run(()=>submit("claim-reviews",JSON.parse(raw)));
});

byId("lifecycle-form").addEventListener("submit",event=>{
  event.preventDefault();
  const raw=new FormData(event.currentTarget).get("policy");
  run(()=>submit("lifecycle",JSON.parse(raw)));
});
byId("lifecycle-refresh").onclick=()=>run(async()=>{
  byId("lifecycle-report").textContent="";
  byId("lifecycle-report").textContent=JSON.stringify(await api("lifecycle"),null,2);
});

byId("token").addEventListener("input",()=>{
  credentialEpoch++;
  currentGraph=null;
  for (const id of ["identity","metrics","portfolio-view","decisions-summary","workflows","inventory","grounded-records","ab-records","pilot-records","evaluation-summary","records","audit","audit-integrity-report","result","source-result","service-metrics","index-report","lifecycle-report","graph-summary","graph-links"]) {
    byId(id).replaceChildren();
  }
  byId("graph-focus").replaceChildren(new Option("Choose a node",""));
  for (const form of document.querySelectorAll("form")) form.reset();
  status("Credential changed. Connect to the selected workspace.");
});

for (const [id,path] of [["ab-plan","ab-plans"],["ab-analysis","ab-analyses"]]) {
  byId(id).addEventListener("submit",event=>{
    event.preventDefault();
    const raw=new FormData(event.currentTarget).get("payload");
    run(()=>submit(path,JSON.parse(raw)));
  });
}

function renderPortfolio(p) {
  show("portfolio-view",[{summary:p.counts,limitations:p.limitations},...p.objectives,...p.initiatives],r=>
    r.summary?"Portfolio totals":r.latest_observation!==undefined?
      "#"+r.id+" · "+r.title+" · "+r.target_status:
      "#"+r.id+" · "+r.title+" · Score "+r.score+"/100 · "+(r.review?.outcome||r.status));
}
byId("portfolio-refresh").onclick=()=>run(async()=>renderPortfolio(await api("portfolio")));
for (const [id,path] of [["strategy-objective","strategic-objectives"],["strategy-observation","kpi-observations"],["strategy-initiative","strategic-initiatives"],["strategy-review","initiative-reviews"]]) {
  byId(id).addEventListener("submit",event=>{
    event.preventDefault();
    const raw=new FormData(event.currentTarget).get("payload");
    run(()=>submit(path,JSON.parse(raw)));
  });
}

byId("index-status").onclick=()=>run(async()=>{
  byId("index-report").textContent=JSON.stringify(await api("search-index"),null,2);
});
byId("index-rebuild").addEventListener("submit",event=>{
  event.preventDefault();
  run(async()=>{
    const report=await api("search-index",{confirm_rebuild:true});
    byId("index-report").textContent=JSON.stringify(report,null,2);
    await refresh();
  });
});

byId("auth-mode").addEventListener("change",()=>{
  byId("token").value="";
  byId("token").dispatchEvent(new Event("input"));
});

byId("audit-integrity-refresh").onclick=()=>run(async()=>{
  byId("audit-integrity-report").textContent="";
  byId("audit-integrity-report").textContent=JSON.stringify(await api("audit-integrity"),null,2);
});
