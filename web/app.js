"use strict";
const byId = id => document.getElementById(id);
const status = message => { byId("status").textContent = message; };
async function api(path, data) {
  const options = {headers: {Authorization: "Bearer " + byId("token").value}};
  if (data !== undefined) {
    options.method = "POST";
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(data);
  }
  const response = await fetch("/api/" + path, options);
  const result = await response.json();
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
async function refresh() {
  const data = await api("state");
  show("inventory", data.evidence, r => "#" + r.id + " · " + r.title);
  show("records", data.records, r => "#" + r.id + " · " + r.kind + " · " + (r.payload.title || r.payload.name || r.payload.question));
  show("audit", data.audit, r => r.created + " · " + r.action + " · #" + r.target);
  status("Workspace connected. Showing latest 100 records per section.");
}
async function run(fn) {
  try { await fn(); } catch (error) { status(error.message); }
}
async function submit(path, data) {
  const result = await api(path, data);
  byId("result").textContent = JSON.stringify(result, null, 2);
  await refresh();
}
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
