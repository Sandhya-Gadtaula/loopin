import { el } from "../forms.js";
import { listView, moment } from "../records.js";
import { startPage } from "../shell.js";
import { $ } from "../ui.js";

startPage(async () => {
  listView({
    container: $("#results"), path: "/activity", params: () => ({}),
    render: (a) => el("li", { className: "plain" }, el("span", { textContent: a.summary }),
      el("span", { className: "muted", textContent: moment(a.created_at) })),
    empty: ["No activity yet", "What you add and complete will be listed here."],
  })();
});
