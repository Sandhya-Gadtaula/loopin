import { login, refreshSession } from "../api.js";
import { $, handleForm } from "../ui.js";
import "./story.js";

if (new URLSearchParams(location.search).has("password-changed")) $("#notice").hidden = false;
else refreshSession().then(() => location.replace("/home.html")).catch(() => {}); // already signed in

handleForm($("#login-form"), async (data) => {
  await login(data);
  location.replace("/home.html");
});
