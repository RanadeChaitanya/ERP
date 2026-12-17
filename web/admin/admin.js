// Everything is set with textContent: entries hold words people and records supplied.
const add = (parent, tag, text) => parent.appendChild(Object.assign(document.createElement(tag), { textContent: text }));

fetch("/admin/audit").then(async (response) => {
  const data = await response.json();
  const status = document.getElementById("status");
  if (!response.ok) {
    status.textContent = data.message || "Not available.";
    return;
  }
  status.textContent = data.chain_ok ? "Chain verified: no entry was changed or removed." : "WARNING: the chain is broken.";
  for (const alert of data.alerts) add(document.getElementById("alerts"), "li", alert);
  document.getElementById("counts").textContent =
    `Last ${data.hours} hours: ` + Object.entries(data.counts).map(([k, v]) => `${k} ${v}`).join(", ");
  for (const e of data.events) {
    const row = add(document.getElementById("events"), "tr", "");
    for (const cell of [e.seq, e.at.slice(0, 19).replace("T", " "), e.login, e.kind, JSON.stringify(e.detail)]) add(row, "td", cell);
  }
});
