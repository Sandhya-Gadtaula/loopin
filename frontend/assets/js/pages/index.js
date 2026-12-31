import { refreshSession } from "../api.js";

refreshSession()
  .then(() => location.replace("/home.html"))
  .catch(() => location.replace("/login.html"));
