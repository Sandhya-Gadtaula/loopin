// Shared rendering and dialogs for items, loans and reminders.
import { api } from "./api.js";
import { el, openForm, showWhen } from "./forms.js";
import { confirmAction, toast } from "./ui.js";

export let user = null;
export const setUser = (value) => (user = value);
export const changed = () => document.dispatchEvent(new Event("loopin:changed"));

export const KINDS = [["task", "Task"], ["commitment", "Commitment"], ["promise", "Promise"],
  ["payment", "Upcoming payment"], ["renewal", "Subscription or renewal"],
  ["document", "Document to submit"], ["follow_up", "Follow-up"], ["other", "Other"]];
export const STATUSES = [["open", "Open"], ["in_progress", "In progress"], ["waiting", "Waiting for reply"],
  ["completed", "Completed"], ["cancelled", "Cancelled"]];
export const PRIORITIES = [["low", "Low"], ["medium", "Medium"], ["high", "High"]];
const label = (list, value) => list.find(([v]) => v === value)?.[1] ?? value;

export const todayString = () =>
  new Intl.DateTimeFormat("en-CA", { timeZone: user.timezone }).format(new Date());
export const day = (value) => value && new Date(`${value}T00:00:00Z`).toLocaleDateString(undefined,
  { timeZone: "UTC", day: "numeric", month: "short", year: "numeric" });
export const moment = (value) => new Date(value).toLocaleString(undefined,
  { timeZone: user.timezone, day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
export const money = (amount, currency = user.currency) =>
  new Intl.NumberFormat(undefined, { style: "currency", currency }).format(Number(amount));

export async function run(action, message) {
  try {
    await action();
    if (message) toast(message);
    changed();
  } catch (error) {
    toast(error.message, "error");
  }
}

async function remove(path, what) {
  const ok = await confirmAction({ title: `Delete ${what}?`, message: "This cannot be undone.", confirmLabel: "Delete" });
  if (ok) await run(() => api(path, { method: "DELETE" }), "Deleted");
}

const blank = (data) => Object.fromEntries(Object.entries(data).map(([k, v]) => [k, v === "" ? null : v]));

async function lookups() {
  const [categories, contacts] = await Promise.all([api("/categories"), api("/contacts")]);
  return { categories, people: contacts.map((c) => c.name) };
}

export async function itemForm(item = {}, defaults = {}) {
  let found;
  try { found = await lookups(); } catch (error) { return toast(error.message, "error"); }
  const v = { kind: "task", priority: "medium", status: "open", ...defaults, ...item };
  openForm({
    title: item.id ? "Edit" : "Quick capture",
    submitLabel: item.id ? "Save changes" : "Save",
    fields: [
      { name: "title", label: "What do you need to remember?", value: v.title, required: true, maxLength: 160 },
      { name: "kind", label: "Type", type: "select", options: KINDS, value: v.kind },
      { name: "description", label: "Description", type: "textarea", value: v.description },
      { name: "category_id", label: "Category", type: "select", value: v.category_id ?? "",
        options: [["", "No category"], ...found.categories.map((c) => [c.id, c.name])] },
      { name: "due_date", label: "Due date", type: "date", value: v.due_date },
      { name: "priority", label: "Priority", type: "select", options: PRIORITIES, value: v.priority },
      { name: "status", label: "Status", type: "select", options: STATUSES, value: v.status },
      { name: "person", label: "Related person", value: v.person, maxLength: 80, suggestions: found.people },
      { name: "amount", label: "Amount (optional)", type: "number", value: v.amount },
      { name: "last_contacted_on", label: "Last contact date", type: "date", value: v.last_contacted_on },
      { name: "notes", label: "Notes", type: "textarea", value: v.notes },
    ],
    onReady: (form) => showWhen(form, "kind", {
      last_contacted_on: (kind) => kind === "follow_up",
    }),
    onSubmit: async (data) => {
      await api(item.id ? `/items/${item.id}` : "/items", { method: item.id ? "PUT" : "POST", body: blank(data) });
      toast("Saved");
      changed();
    },
  });
}

export async function loanForm(loan = {}) {
  let found;
  try { found = await lookups(); } catch (error) { return toast(error.message, "error"); }
  const v = { direction: "lent", asset_type: "money", transaction_date: todayString(), ...loan };
  openForm({
    title: loan.id ? "Edit record" : "New borrow or lend",
    submitLabel: "Save",
    fields: [
      { name: "direction", label: "Which way?", type: "select", options: [["lent", "I lent"], ["borrowed", "I borrowed"]], value: v.direction },
      { name: "asset_type", label: "What?", type: "select", options: [["money", "Money"], ["item", "An item"]], value: v.asset_type },
      { name: "person", label: "Person", value: v.person, required: true, maxLength: 80, suggestions: found.people },
      { name: "amount", label: `Amount (${v.currency || user.currency})`, type: "number", value: v.amount },
      { name: "item_description", label: "Item", value: v.item_description, maxLength: 200 },
      { name: "transaction_date", label: "Date", type: "date", value: v.transaction_date, required: true },
      { name: "due_date", label: "Expected return date", type: "date", value: v.due_date },
      { name: "notes", label: "Notes", type: "textarea", value: v.notes },
    ],
    onReady: (form) => showWhen(form, "asset_type", {
      amount: (type) => type === "money", item_description: (type) => type === "item",
    }),
    onSubmit: async (data) => {
      await api(loan.id ? `/transactions/${loan.id}` : "/transactions", { method: loan.id ? "PUT" : "POST", body: blank(data) });
      toast("Saved");
      changed();
    },
  });
}

export function reminderForm(reminder = {}) {
  openForm({
    title: reminder.id ? "Edit reminder" : "New reminder",
    submitLabel: "Save reminder",
    fields: [
      { name: "title", label: "Remind me to", value: reminder.title, required: true, maxLength: 160 },
      { name: "remind_at", label: "Date and time", type: "datetime-local", required: true,
        value: reminder.remind_at_local ?? `${todayString()}T18:00`, hint: `Time zone: ${user.timezone}` },
      { name: "recurrence", label: "Repeat", type: "select", value: reminder.recurrence ?? "none",
        options: [["none", "Does not repeat"], ["daily", "Daily"], ["weekly", "Weekly"], ["monthly", "Monthly"], ["yearly", "Yearly"]] },
      { name: "recurrence_until", label: "Repeat until (optional)", type: "date", value: reminder.recurrence_until },
      { name: "notes", label: "Notes", type: "textarea", value: reminder.notes },
    ],
    onReady: (form) => showWhen(form, "recurrence", { recurrence_until: (r) => r !== "none" }),
    onSubmit: async (data) => {
      const body = blank({ ...data, item_id: reminder.item_id ?? null, transaction_id: reminder.transaction_id ?? null });
      await api(reminder.id ? `/reminders/${reminder.id}` : "/reminders", { method: reminder.id ? "PUT" : "POST", body });
      toast("Reminder saved");
      changed();
    },
  });
}

// ---- rows ----
const action = (text, onclick) => el("button", { type: "button", className: "link", textContent: text, onclick });

function row({ done, onToggle, toggleLabel, title, meta, flag, actions, extra }) {
  const ring = el("button", { type: "button", className: "loop", onclick: onToggle });
  ring.setAttribute("aria-pressed", done);
  ring.setAttribute("aria-label", `${toggleLabel}: ${title}`);
  const body = el("div", { className: "row-body" },
    el("p", { className: "row-title", textContent: title }),
    el("p", { className: "row-meta" }, ...(flag ? [el("strong", { textContent: flag }), " "] : []),
      meta.filter(Boolean).join(", ")));
  if (extra) body.append(extra);
  body.append(el("div", { className: "row-actions" }, ...actions));
  return el("li", { className: done ? "record done" : "record" }, ring, body);
}

export function itemRow(item) {
  const done = item.status === "completed";
  const actions = [action("Edit", () => itemForm(item)),
    action("Remind me", () => reminderForm({ title: item.title, item_id: item.id }))];
  if (item.kind === "follow_up" && !done) {
    actions.push(action("Log contact", () => openForm({
      title: "Contacted today", submitLabel: "Log contact",
      fields: [{ name: "next_date", label: "Next follow-up date (optional)", type: "date" }],
      onSubmit: async (data) => {
        await api(`/items/${item.id}/log-contact`, { method: "POST", body: blank(data) });
        toast("Contact logged");
        changed();
      },
    })));
  }
  actions.push(action("Delete", () => remove(`/items/${item.id}`, `"${item.title}"`)));
  return row({
    done, title: item.title, toggleLabel: done ? "Reopen" : "Complete",
    onToggle: () => run(() => api(`/items/${item.id}/${done ? "reopen" : "complete"}`, { method: "POST" }),
      done ? "Reopened" : "Loop closed"),
    flag: item.overdue ? "Overdue." : "",
    meta: [label(KINDS, item.kind), item.due_date && `due ${day(item.due_date)}`, item.person, item.category,
      `${label(PRIORITIES, item.priority).toLowerCase()} priority`, item.amount && money(item.amount),
      item.status !== "open" && label(STATUSES, item.status).toLowerCase(),
      item.last_contacted_on && `last contact ${day(item.last_contacted_on)}`],
    actions,
    extra: (item.description || item.notes) &&
      el("p", { className: "row-note", textContent: [item.description, item.notes].filter(Boolean).join("\n") }),
  });
}

export function loanRow(t) {
  const done = t.status === "settled";
  const isMoney = t.asset_type === "money";
  const amount = isMoney ? money(t.amount, t.currency) : t.item_description;
  const title = t.direction === "lent" ? `You lent ${t.person}: ${amount}` : `You borrowed from ${t.person}: ${amount}`;
  const actions = [];
  if (isMoney && !done) {
    actions.push(action("Record repayment", () => openForm({
      title: "Record repayment", submitLabel: "Record repayment",
      fields: [
        { name: "amount", label: `Amount (${money(t.outstanding, t.currency)} left)`, type: "number", required: true },
        { name: "paid_on", label: "Date", type: "date", value: todayString(), required: true },
        { name: "note", label: "Note", maxLength: 200 },
      ],
      onSubmit: async (data) => {
        await api(`/transactions/${t.id}/repayments`, { method: "POST", body: blank(data) });
        toast("Repayment recorded");
        changed();
      },
    })));
  }
  actions.push(action("Edit", () => loanForm(t)),
    action("Remind me", () => reminderForm({ title, transaction_id: t.id })),
    action("Delete", () => remove(`/transactions/${t.id}`, "this record and its repayments")));

  const history = t.repayments.length && el("details", {},
    el("summary", { textContent: `Repayments (${t.repayments.length})` }),
    el("ul", {}, ...t.repayments.map((p) => el("li", {},
      `${money(p.amount, t.currency)} on ${day(p.paid_on)}${p.note ? `, ${p.note}` : ""} `,
      action("Remove", async () => {
        if (await confirmAction({ title: "Remove repayment?", message: "The balance will go back up.", confirmLabel: "Remove" }))
          run(() => api(`/repayments/${p.id}`, { method: "DELETE" }), "Repayment removed");
      })))));

  return row({
    done, title, toggleLabel: done ? "Reopen" : isMoney ? "Mark paid in full" : "Mark returned",
    onToggle: async () => {
      if (!done && isMoney && !(await confirmAction({ title: "Mark paid in full?",
        message: `This records a final repayment of ${money(t.outstanding, t.currency)}.`, confirmLabel: "Mark paid" }))) return;
      run(() => api(`/transactions/${t.id}/${done ? "reopen" : "settle"}`, { method: "POST" }), done ? "Reopened" : "Loop closed");
    },
    flag: t.overdue ? "Overdue." : "",
    meta: [done ? "settled" : isMoney && `${money(t.outstanding, t.currency)} outstanding`,
      `since ${day(t.transaction_date)}`, t.due_date && `due ${day(t.due_date)}`, t.notes],
    actions, extra: history || null,
  });
}

export function reminderRow(r) {
  const done = Boolean(r.completed_at);
  const actions = [action("Edit", () => reminderForm(r)), action("Delete", () => remove(`/reminders/${r.id}`, "this reminder"))];
  return row({
    done, title: r.title, toggleLabel: "Complete",
    onToggle: () => done ? toast("Edit the date to use this reminder again")
      : run(() => api(`/reminders/${r.id}/complete`, { method: "POST" }),
        r.recurrence === "none" ? "Reminder done" : "Done. Moved to the next date"),
    flag: r.overdue ? "Due." : "",
    meta: [moment(r.remind_at), r.recurrence !== "none" && `repeats ${r.recurrence}`, r.notes],
    actions,
  });
}

export function emptyState(title, text) {
  return el("section", { className: "empty" }, el("h2", { textContent: title }), el("p", { className: "muted", textContent: text }));
}

/** A filterable, paginated list bound to one API endpoint. */
export function listView({ container, path, params, render, empty }) {
  let page = 1;
  let request = 0;
  async function load(reset) {
    if (reset) page = 1;
    const mine = ++request;
    container.setAttribute("aria-busy", "true");
    const query = new URLSearchParams(Object.entries({ ...params(), page, page_size: 20 }).filter(([, v]) => v));
    try {
      const data = await api(`${path}?${query}`);
      if (mine !== request) return;
      const pages = Math.max(1, Math.ceil(data.total / data.page_size));
      if (page > pages) { page = pages; return load(); }
      const nodes = data.items.length ? [el("ul", { className: "records" }, ...data.items.map(render))] : [emptyState(...empty)];
      if (pages > 1) {
        const prev = el("button", { className: "button quiet", textContent: "Previous", disabled: page === 1, onclick: () => { page--; load(); } });
        const next = el("button", { className: "button quiet", textContent: "Next", disabled: page === pages, onclick: () => { page++; load(); } });
        nodes.push(el("nav", { className: "pager" }, prev, el("span", { textContent: `Page ${page} of ${pages}` }), next));
      }
      container.replaceChildren(...nodes);
    } catch (error) {
      if (mine === request) container.replaceChildren(emptyState("This list didn't load", error.message));
    } finally {
      container.removeAttribute("aria-busy");
    }
  }
  document.addEventListener("loopin:changed", () => load());
  return load;
}
