// One script for Commitments, Follow-ups, Borrow & Lend, Reminders and Search.
import { api } from "../api.js";
import { buildField, el } from "../forms.js";
import * as records from "../records.js";
import { startPage } from "../shell.js";
import { $ } from "../ui.js";

const { listView, itemRow, loanRow, reminderRow, itemForm, loanForm, reminderForm, KINDS, PRIORITIES } = records;
const STATE = [["active", "Still open"], ["completed", "Completed"], ["", "All"]];
const select = (name, label, options, value) => ({ name, label, type: "select", options, value });
const text = (name, label, type = "text") => ({ name, label, type });
const commitmentKinds = KINDS.filter(([k]) => k !== "follow_up");
const fromUrl = new URLSearchParams(location.search);

async function categoryFilter() {
  const categories = await api("/categories");
  return select("category", "Category", [["", "Any"], ...categories.map((c) => [c.id, c.name])]);
}

function filterBar(fields, onChange) {
  const form = el("form", { className: "filters", onsubmit: (e) => e.preventDefault() },
    ...fields.map((f) => buildField({ ...f, value: fromUrl.get(f.name) ?? f.value }, "f")));
  let timer;
  form.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(onChange, 250); });
  return form;
}
const values = (form) => Object.fromEntries(new FormData(form));

const pages = {
  async commitments() {
    return { add: ["Add commitment", () => itemForm({}, { kind: "commitment" })], path: "/items", render: itemRow,
      fields: [text("q", "Search"), select("status", "Status", STATE, "active"),
        select("kind", "Type", [[commitmentKinds.map(([k]) => k).join(","), "Any"], ...commitmentKinds]),
        await categoryFilter(), select("priority", "Priority", [["", "Any"], ...PRIORITIES]),
        text("person", "Person"), text("end", "Due by", "date")],
      empty: ["Nothing here", "Add a commitment, or change the filters."] };
  },
  async "follow-ups"() {
    return { add: ["Add follow-up", () => itemForm({}, { kind: "follow_up" })], path: "/items", render: itemRow,
      fixed: { kind: "follow_up" },
      fields: [text("q", "Search"), select("status", "Status", [["active", "Still open"], ["waiting", "Waiting for reply"], ["completed", "Completed"], ["", "All"]], "active"), text("person", "Contact name")],
      empty: ["No follow-ups", "Add someone you need to get back to."] };
  },
  async "borrow-lend"() {
    return { add: ["Add record", () => loanForm()], path: "/transactions", render: loanRow,
      fields: [text("q", "Search"), select("direction", "Which way", [["", "Both"], ["lent", "I lent"], ["borrowed", "I borrowed"]]),
        select("status", "Status", STATE, "active"), text("person", "Person")],
      empty: ["Nothing lent or borrowed", "Record money or items so nobody has to guess later."] };
  },
  async reminders() {
    await api("/notifications/read-all", { method: "POST" });
    return { add: ["Add reminder", () => reminderForm()], path: "/reminders", render: reminderRow,
      fields: [text("q", "Search"), select("status", "Status", STATE, "active")],
      empty: ["No reminders", "Set a date and time for something you need a nudge about."] };
  },
};

async function searchPage() {
  const overdueState = [["", "All"], ["active", "Still open"], ["completed", "Completed"], ["overdue", "Overdue"]];
  const holder = $("#results");
  const form = filterBar([text("q", "Search everything"), select("status", "Status", overdueState),
    await categoryFilter(), select("priority", "Priority", [["", "Any"], ...PRIORITIES]),
    text("person", "Person"), text("start", "Due from", "date"), text("end", "Due to", "date")], () => reload());
  $("#filters").replaceChildren(form);
  const params = () => {
    const v = values(form);
    return v.status === "overdue" ? { ...v, status: "", overdue: "true" } : v;
  };
  const group = (title) => {
    const box = el("div");
    const node = el("section", { className: "block" }, el("h2", { textContent: title }), box);
    holder.append(node);
    return { node, box };
  };
  const items = group("Tasks, commitments and follow-ups");
  const loans = group("Borrow and lend");
  const reminders = group("Reminders");
  const none = ["No matches", "Try fewer filters."];
  const loaders = [
    listView({ container: items.box, path: "/items", params, render: itemRow, empty: none }),
    listView({ container: loans.box, path: "/transactions", params, render: loanRow, empty: none }),
    listView({ container: reminders.box, path: "/reminders", render: reminderRow, empty: none,
      params: () => ({ q: values(form).q, status: values(form).status || "all" }) }),
  ];
  function reload() {
    const v = values(form);
    loans.node.hidden = Boolean(v.category || v.priority);
    reminders.node.hidden = Boolean(v.category || v.priority || v.person || v.start || v.end || v.status === "overdue");
    loaders.forEach((load) => load(true));
  }
  reload();
}

startPage(async () => {
  const name = document.body.dataset.page;
  if (name === "search") return searchPage();
  const config = await pages[name]();
  const add = $("#add");
  add.textContent = config.add[0];
  add.onclick = config.add[1];
  const form = filterBar(config.fields, () => load(true));
  $("#filters").replaceChildren(form);
  const load = listView({ container: $("#results"), path: config.path, render: config.render, empty: config.empty,
    params: () => ({ ...values(form), ...config.fixed }) });
  load();
});
