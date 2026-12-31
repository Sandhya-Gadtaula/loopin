// Runs on every signed-in page: session, navigation, quick capture and alerts.
import { api, logout, refreshSession } from "./api.js";
import { changed, itemForm, setUser } from "./records.js";
import { $, setBusy, toast } from "./ui.js";

const channel = "BroadcastChannel" in window ? new BroadcastChannel("loopin") : null;
if (channel) channel.onmessage = () => location.replace("/login.html");

export function goToLogin(query = "") {
  channel?.postMessage("signed-out");
  location.replace(`/login.html${query}`);
}

// Remember which alerts were announced, so changing page does not repeat them.
const readSeen = () => { try { return new Set(JSON.parse(sessionStorage.getItem("loopin-seen"))); } catch { return new Set(); } };
let seen = readSeen();
async function checkAlerts() {
  try {
    const alerts = await api("/notifications");
    const badge = $("#alert-count");
    badge.textContent = alerts.length;
    badge.hidden = !alerts.length;
    const fresh = alerts.filter((a) => !seen.has(a.id));
    if (fresh.length) toast(fresh.length === 1 ? `Reminder: ${fresh[0].title}` : `${fresh.length} reminders are due`);
    seen = new Set(alerts.map((a) => a.id));
    try { sessionStorage.setItem("loopin-seen", JSON.stringify([...seen])); } catch { /* not essential */ }
  } catch { /* try again on the next tick */ }
}

export async function startPage(render) {
  const button = $("#sign-out");
  button.addEventListener("click", async () => {
    setBusy(button, true);
    try {
      await logout();
      goToLogin();
    } catch (error) {
      setBusy(button, false);
      toast(error.message, "error");
    }
  });

  try {
    const { user } = await refreshSession();
    setUser(user);
    await render(user);
    $("#loading").hidden = true;
    $("#page").hidden = false;
    $("#capture").hidden = false;
    $("#capture").addEventListener("click", () => itemForm());
    document.addEventListener("loopin:changed", checkAlerts);
    checkAlerts();
    setInterval(checkAlerts, 60_000);
  } catch (error) {
    if (error.status === 401) return location.replace("/login.html");
    $("#loading").hidden = true;
    $("#load-error").hidden = false;
    $("#load-error p").textContent = error.message;
    $("#retry").addEventListener("click", () => location.reload());
  }
}

export { changed };
