import { api, currencies } from "../api.js";
import { goToLogin, startPage } from "../shell.js";
import { $, confirmAction, fillSelect, handleForm, setBusy, toast } from "../ui.js";

startPage(async (user) => {
  const profile = $("#profile-form");
  const zones = Intl.supportedValuesOf("timeZone");
  if (!zones.includes(user.timezone)) zones.unshift(user.timezone);
  fillSelect(profile.elements.timezone, zones, user.timezone);
  fillSelect(profile.elements.currency, await currencies(), user.currency);
  profile.elements.name.value = user.name;
  $("#email").textContent = user.email;

  handleForm(profile, async (data) => {
    await api("/users/me", { method: "PATCH", body: data });
    toast("Profile saved");
  });

  handleForm($("#password-form"), async (data) => {
    await api("/auth/change-password", { method: "POST", body: data });
    goToLogin("?password-changed");
  });

  const everywhere = $("#sign-out-all");
  everywhere.addEventListener("click", async () => {
    const confirmed = await confirmAction({
      title: "Sign out of all devices?",
      message: "Every phone and computer using this account, including this one, will need to log in again.",
      confirmLabel: "Sign out everywhere",
    });
    if (!confirmed) return;
    setBusy(everywhere, true);
    try {
      await api("/auth/logout-all", { method: "POST" });
      goToLogin();
    } catch (error) {
      setBusy(everywhere, false);
      toast(error.message, "error");
    }
  });
});
