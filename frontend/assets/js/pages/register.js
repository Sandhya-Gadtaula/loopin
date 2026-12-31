import { currencies, register } from "../api.js";
import { $, fillSelect, handleForm } from "../ui.js";
import "./story.js";

const REGION_CURRENCY = { NP: "NPR", IN: "INR", US: "USD", GB: "GBP", AU: "AUD", CA: "CAD", JP: "JPY", AE: "AED" };
const form = $("#register-form");
const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
const region = timezone.startsWith("Asia/Kat") ? "NP" : navigator.language.split("-")[1];
const guess = REGION_CURRENCY[region] || "USD";

currencies()
  .then((list) => fillSelect(form.elements.currency, list, guess))
  .catch(() => fillSelect(form.elements.currency, [guess], guess));

handleForm(form, async (data) => {
  await register({ ...data, timezone });
  location.replace("/home.html");
});
