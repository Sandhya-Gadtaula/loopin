import { api } from "../api.js";
import { el } from "../forms.js";
import { day, emptyState, itemRow, loanRow, money, moment, reminderRow } from "../records.js";
import { startPage } from "../shell.js";
import { $, toast } from "../ui.js";

const totals = (map) => Object.entries(map).map(([currency, sum]) => money(sum, currency)).join(" + ") || money(0);
const section = (title, rows, none) => el("section", { className: "block" }, el("h2", { textContent: title }),
  rows.length ? el("ul", { className: "records" }, ...rows) : el("p", { className: "muted", textContent: none }));

async function load() {
  const d = await api("/dashboard");
  const stat = (label, value, href) => el("a", { href, className: "stat" },
    el("span", { className: "stat-value", textContent: value }), el("span", { textContent: label }));
  $("#stats").replaceChildren(
    stat("Open loops", d.open_loops, "/search.html?status=active"),
    stat("Due in 7 days", d.due_soon, "/calendar.html"),
    stat("Overdue", d.overdue, "/search.html?status=overdue"),
    stat("Pending follow-ups", d.follow_ups, "/follow-ups.html"),
    stat("Owed to you", totals(d.lent), "/borrow-lend.html?direction=lent"),
    stat("You owe", totals(d.borrowed), "/borrow-lend.html?direction=borrowed"));

  if (!d.open_loops && !d.reminders.length && !d.recent.length) {
    return $("#feed").replaceChildren(emptyState("No open loops yet", "Use Quick capture to add the first thing you don't want to forget."));
  }
  $("#feed").replaceChildren(
    section("Overdue", [...d.overdue_items.map(itemRow), ...d.overdue_loans.map(loanRow)], "Nothing is overdue."),
    section("Due soon", [...d.soon_items.map(itemRow), ...d.soon_loans.map(loanRow)], "Nothing due in the next 7 days."),
    section("Upcoming reminders", d.reminders.map(reminderRow), "No reminders set."),
    section("Recently completed", d.recent.map((r) => el("li", { className: "plain" },
      el("span", { textContent: r.summary }), el("span", { className: "muted", textContent: moment(r.created_at) }))), "Nothing completed yet."));
}

startPage(async (user) => {
  const part = (options) => new Intl.DateTimeFormat("en-GB", { timeZone: user.timezone, ...options }).format(new Date());
  const hour = Number(part({ hour: "numeric", hourCycle: "h23" }));
  $("#greeting").textContent = `Good ${hour < 12 ? "morning" : hour < 17 ? "afternoon" : "evening"}, ${user.name.split(" ")[0]}`;
  $("#today").textContent = part({ weekday: "long", day: "numeric", month: "long" });
  await load();
  document.addEventListener("loopin:changed", () => load().catch((e) => toast(e.message, "error")));
});
