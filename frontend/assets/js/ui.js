// Small helpers shared by every page. User data is only ever set with textContent.
export const $ = (selector, root = document) => root.querySelector(selector);

export function toast(message, type = "success") {
  $(".toast")?.remove();
  const element = document.createElement("div");
  element.className = `toast ${type}`;
  element.setAttribute("role", type === "error" ? "alert" : "status");
  element.textContent = message;
  document.body.append(element);
  setTimeout(() => element.remove(), 4000);
}

export function setBusy(button, busy) {
  button.disabled = busy;
  button.setAttribute("aria-busy", busy);
}

export function showErrors(form, error) {
  clearErrors(form);
  let first = null;
  for (const [name, message] of Object.entries(error.fields || {})) {
    const input = form.elements[name];
    if (!input) continue;
    input.setAttribute("aria-invalid", "true");
    $(`#${input.id}-error`, form).textContent = message;
    first ??= input;
  }
  if (first) return first.focus();
  const alert = $("[data-form-error]", form);
  alert.textContent = error.message;
  alert.hidden = false;
}

export function clearErrors(form) {
  form.querySelectorAll("[aria-invalid]").forEach((input) => input.removeAttribute("aria-invalid"));
  form.querySelectorAll(".field .error").forEach((element) => (element.textContent = ""));
  const alert = $("[data-form-error]", form);
  if (alert) alert.hidden = true;
}

// Submit handling for every form: validation, loading state, errors.
export function handleForm(form, action) {
  form.noValidate = true;
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearErrors(form);
    const invalid = [...form.elements].filter((el) => el.willValidate && !el.validity.valid);
    if (invalid.length) {
      const fields = Object.fromEntries(invalid.map((el) => [el.name, el.validationMessage]));
      return showErrors(form, { fields });
    }
    const button = $("[type=submit]", form);
    setBusy(button, true);
    try {
      await action(Object.fromEntries(new FormData(form)));
    } catch (error) {
      showErrors(form, error);
    } finally {
      setBusy(button, false);
    }
  });
}

export function confirmAction({ title, message, confirmLabel }) {
  const dialog = document.createElement("dialog");
  dialog.innerHTML = `<h2></h2><p></p><form method="dialog" class="actions">
    <button class="button quiet" value="no">Cancel</button><button class="button" value="yes"></button></form>`;
  $("h2", dialog).textContent = title;
  $("p", dialog).textContent = message;
  $("[value=yes]", dialog).textContent = confirmLabel;
  document.body.append(dialog);
  dialog.showModal();
  return new Promise((resolve) => dialog.addEventListener("close", () => {
    resolve(dialog.returnValue === "yes");
    dialog.remove();
  }));
}

export function fillSelect(select, values, selected) {
  select.replaceChildren(...values.map((value) => new Option(value, value, false, value === selected)));
}
