// Board UI. All values are inserted with textContent, never innerHTML, so
// listing text cannot inject markup into the page.
const rows = document.getElementById("rows");
const empty = document.getElementById("empty");
const form = document.getElementById("add-form");
const message = document.getElementById("form-message");
const dialog = document.getElementById("confirm-delete");

form.observed_date.valueAsDate = new Date();

async function api(method, path, body) {
  const res = await fetch(`/api/listings${path}`, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = res.status === 204 ? null : await res.json();
  if (!res.ok) throw new Error(data?.error || `HTTP ${res.status}`);
  return data;
}

function cell(text, className) {
  const td = document.createElement("td");
  td.textContent = text;
  if (className) td.className = className;
  return td;
}

function button(label, className, onClick) {
  const b = document.createElement("button");
  b.type = "button";
  b.textContent = label;
  b.className = className;
  b.addEventListener("click", onClick);
  return b;
}

function show(error) {
  message.textContent = error.message;
  message.className = "error";
}

async function load() {
  try {
    const listings = await api("GET", "");
    rows.replaceChildren(...listings.map(render));
    empty.hidden = listings.length > 0;
  } catch (error) {
    show(error);
  }
}

function render(item) {
  const tr = document.createElement("tr");
  tr.append(
    cell(item.kind, `kind ${item.kind}`),
    cell(item.title),
    cell(item.location),
    cell(item.observed_date),
    cell(item.status, `status ${item.status}`),
    cell(item.id.slice(0, 8), "id"),
  );
  tr.lastChild.title = item.id;

  const actions = document.createElement("td");
  actions.className = "actions";
  actions.append(
    button("Edit location", "secondary", async () => {
      const location = prompt("Correct location", item.location);
      if (location === null) return;
      try { await api("PATCH", `/${item.id}`, { location }); load(); } catch (e) { show(e); }
    }),
  );
  if (item.status === "open") {
    actions.append(button("Mark resolved", "", async () => {
      try { await api("PATCH", `/${item.id}`, { status: "resolved" }); load(); } catch (e) { show(e); }
    }));
  }
  actions.append(button("Delete", "danger", () => confirmDelete(item)));
  tr.append(actions);
  return tr;
}

function confirmDelete(item) {
  document.getElementById("delete-title").textContent = item.title;
  dialog.returnValue = "";
  dialog.onclose = async () => {
    if (dialog.returnValue !== "confirm") return;
    try { await api("DELETE", `/${item.id}`); load(); } catch (e) { show(e); }
  };
  dialog.showModal();
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(form));
  try {
    const saved = await api("POST", "", data);
    message.textContent = `Saved listing ${saved.id}`;
    message.className = "ok";
    form.title.value = "";
    form.location.value = "";
    load();
  } catch (error) {
    show(error);
  }
});

document.getElementById("refresh").addEventListener("click", load);
load();
