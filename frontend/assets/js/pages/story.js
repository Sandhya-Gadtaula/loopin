// The "close a loop" demo beside the sign-in forms.
document.querySelectorAll(".loops button").forEach((button) =>
  button.addEventListener("click", () =>
    button.setAttribute("aria-pressed", button.getAttribute("aria-pressed") !== "true")));
