import { api } from "../api.js";
import { el, openForm } from "../forms.js";
import { changed, emptyState } from "../records.js";
import { startPage } from "../shell.js";
import { $, confirmAction, toast } from "../ui.js";

const GROUPS = [
  { path: "/contacts", box: "#people", add: "#add-person", noun: "person",
    fields: [["name", "Name", "text", 80], ["email", "Email", "email", 254], ["phone", "Phone", "tel", 32], ["notes", "Notes", "textarea"]] },
  { path: "/categories", box: "#categories", add: "#add-category", noun: "category",
    fields: [["name", "Name", "text", 40], ["color", "Color", "color"]] },
];

function edit(group, row = {}) {
  openForm({
    title: `${row.id ? "Edit" : "New"} ${group.noun}`, submitLabel: "Save",
    fields: group.fields.map(([name, label, type, maxLength]) => ({ name, label, type, maxLength,
      required: name === "name", value: row[name] ?? (type === "color" ? "#8A7A6B" : "") })),
    onSubmit: async (data) => {
      await api(row.id ? `${group.path}/${row.id}` : group.path, { method: row.id ? "PUT" : "POST", body: data });
      toast("Saved");
      changed();
    },
  });
}

async function remove(group, row) {
  const ok = await confirmAction({ title: `Delete ${row.name}?`, message: "Records that used it are kept.", confirmLabel: "Delete" });
  if (!ok) return;
  try {
    await api(`${group.path}/${row.id}`, { method: "DELETE" });
    toast("Deleted");
    changed();
  } catch (error) {
    toast(error.message, "error");
  }
}

async function load() {
  for (const group of GROUPS) {
    const rows = await api(group.path);
    const link = (text, onclick) => el("button", { type: "button", className: "link", textContent: text, onclick });
    $(group.box).replaceChildren(rows.length ? el("ul", { className: "records" }, ...rows.map((row) => {
      const name = el("span", { textContent: [row.name, row.phone, row.email].filter(Boolean).join(", ") });
      if (row.color) {
        const dot = el("span", { className: "dot" });
        dot.style.background = row.color;
        name.prepend(dot);
      }
      return el("li", { className: "plain" }, name, el("span", { className: "row-actions" },
        link("Edit", () => edit(group, row)), link("Delete", () => remove(group, row))));
    })) : emptyState(`No ${group.noun === "person" ? "people" : "categories"} yet`, "Add one with the button above."));
  }
}

startPage(async () => {
  GROUPS.forEach((group) => ($(group.add).onclick = () => edit(group)));
  await load();
  document.addEventListener("loopin:changed", () => load().catch((e) => toast(e.message, "error")));
});
