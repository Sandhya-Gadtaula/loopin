// Builds every dialog form from a list of field descriptions.
import { handleForm } from "./ui.js";

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}
export { el };

export function buildField(f, prefix) {
  const id = `${prefix}-${f.name}`;
  let input;
  if (f.type === "select") {
    input = el("select", {}, ...f.options.map(([value, label]) => new Option(label, value)));
  } else if (f.type === "textarea") {
    input = el("textarea", { rows: 3, maxLength: 4000 });
  } else {
    input = el("input", { type: f.type || "text" });
    if (f.maxLength) input.maxLength = f.maxLength;
    if (f.type === "number") Object.assign(input, { step: "0.01", min: "0.01" });
  }
  Object.assign(input, { id, name: f.name, required: Boolean(f.required) });
  if (f.value !== undefined && f.value !== null) input.value = f.value;
  const nodes = [el("label", { htmlFor: id, textContent: f.label }), input];
  if (f.suggestions) {
    input.setAttribute("list", `${id}-list`);
    nodes.push(el("datalist", { id: `${id}-list` }, ...f.suggestions.map((s) => new Option(s))));
  }
  if (f.hint) nodes.push(el("span", { className: "hint", textContent: f.hint }));
  nodes.push(el("span", { className: "error", id: `${id}-error` }));
  return el("div", { className: "field" }, ...nodes);
}

let counter = 0;

/** Open a modal form. onSubmit may throw an ApiError; its field messages are shown. */
export function openForm({ title, fields, submitLabel, onSubmit, onReady }) {
  const prefix = `d${++counter}`;
  const error = el("p", { className: "alert error", hidden: true, role: "alert" });
  error.setAttribute("data-form-error", "");
  const cancel = el("button", { type: "button", className: "button quiet", textContent: "Cancel" });
  const form = el("form", { className: "form" }, error, ...fields.map((f) => buildField(f, prefix)),
    el("div", { className: "actions" }, cancel,
      el("button", { type: "submit", className: "button", textContent: submitLabel })));
  const dialog = el("dialog", { className: "sheet" }, el("h2", { textContent: title }), form);
  cancel.onclick = () => dialog.close();
  dialog.addEventListener("close", () => dialog.remove());
  handleForm(form, async (data) => {
    await onSubmit(data);
    dialog.close();
  });
  document.body.append(dialog);
  dialog.showModal();
  onReady?.(form);
}

// Show only the fields that apply to the current choice.
export function showWhen(form, controller, rules) {
  const update = () => {
    for (const [name, visible] of Object.entries(rules)) {
      const field = form.elements[name].closest(".field");
      field.hidden = !visible(form.elements[controller].value);
    }
  };
  form.elements[controller].addEventListener("change", update);
  update();
}
