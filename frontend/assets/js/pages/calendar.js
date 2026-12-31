import { api } from "../api.js";
import { el } from "../forms.js";
import { day, todayString } from "../records.js";
import { startPage } from "../shell.js";
import { $, toast } from "../ui.js";

const iso = (date) => date.toISOString().slice(0, 10);
let month; // first day of the shown month, in UTC
let selected;
let events = [];
let request = 0;

function agenda() {
  const list = events.filter((e) => e.date === selected);
  $("#agenda").replaceChildren(el("h2", { textContent: day(selected) }), list.length
    ? el("ul", { className: "records" }, ...list.map((e) => el("li", { className: e.done ? "plain done" : "plain" },
      el("span", { textContent: `${e.time ? e.time + " " : ""}${e.title}` }),
      el("span", { className: "muted", textContent: e.type.replace("_", "-") }))))
    : el("p", { className: "muted", textContent: "Nothing on this day." }));
}

function grid() {
  $("#month").textContent = month.toLocaleDateString(undefined, { timeZone: "UTC", month: "long", year: "numeric" });
  const cells = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((d) => el("span", { className: "weekday", textContent: d }));
  for (let i = 0; i < (month.getUTCDay() + 6) % 7; i++) cells.push(el("span"));
  const days = new Date(Date.UTC(month.getUTCFullYear(), month.getUTCMonth() + 1, 0)).getUTCDate();
  for (let n = 1; n <= days; n++) {
    const date = iso(new Date(Date.UTC(month.getUTCFullYear(), month.getUTCMonth(), n)));
    const list = events.filter((e) => e.date === date);
    const cell = el("button", { type: "button", className: "day", onclick: () => { selected = date; grid(); agenda(); } },
      el("span", { textContent: n }),
      ...list.slice(0, 2).map((e) => el("span", { className: e.done ? "chip done" : "chip", textContent: e.title })),
      ...(list.length > 2 ? [el("span", { className: "more", textContent: `+${list.length - 2}` })] : []));
    if (date === todayString()) cell.classList.add("today");
    if (list.length) cell.classList.add("busy");
    cell.setAttribute("aria-pressed", date === selected);
    cell.setAttribute("aria-label", `${day(date)}, ${list.length} entries`);
    cells.push(cell);
  }
  $("#grid").replaceChildren(...cells);
}

async function load() {
  const mine = ++request;
  const end = new Date(Date.UTC(month.getUTCFullYear(), month.getUTCMonth() + 1, 0));
  const data = await api(`/calendar?start=${iso(month)}&end=${iso(end)}`);
  if (mine !== request) return;
  events = data;
  grid();
  agenda();
}
const safely = () => load().catch((error) => toast(error.message, "error"));

function move(step) {
  month = new Date(Date.UTC(month.getUTCFullYear(), month.getUTCMonth() + step, 1));
  selected = iso(month);
  safely();
}

startPage(async () => {
  selected = todayString();
  month = new Date(`${selected.slice(0, 7)}-01T00:00:00Z`);
  $("#prev").onclick = () => move(-1);
  $("#next").onclick = () => move(1);
  await load();
  document.addEventListener("loopin:changed", safely);
});
