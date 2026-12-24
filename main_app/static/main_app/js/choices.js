import { el } from "./dom.js?v=3";

export function fillImageOptions(container, name, items, selected = []) {
  const selectedValues = new Set(selected.map(String));
  container.replaceChildren();
  container.classList.add("image-choice-grid");
  for (const item of [...items].sort((a, b) => a.name.localeCompare(b.name))) {
    const input = el("input", undefined, {
      type: "checkbox",
      name,
      value: item.id,
      checked: selectedValues.has(String(item.id)),
    });
    const label = el("label", undefined, {
      className: "image-option",
      title: item.name,
    });
    label.append(input);
    if (item.image_url) {
      label.append(el("img", undefined, {
        src: item.image_url,
        alt: "",
        loading: "lazy",
      }));
    }
    label.append(el("span", item.name, { className: "option-label" }));
    container.append(label);
  }
}

export function fillSupermarketOptions(container, select, stores, allowEmpty = false) {
  container.replaceChildren();
  container.classList.add("image-choice-grid", "supermarket-options");
  select.classList.add("visually-hidden-select");

  const choices = allowEmpty ? [{ id: "", name: "No preference", image_url: "" }, ...stores] : stores;
  const buttons = [];
  for (const store of choices) {
    const button = el("button", undefined, {
      type: "button",
      className: `image-option supermarket-option${store.id === "" ? " supermarket-option--none" : ""}`,
      title: store.name,
    });
    button.setAttribute("role", "radio");
    if (store.image_url) {
      button.append(el("img", undefined, {
        src: store.image_url,
        alt: "",
        loading: "lazy",
      }));
    } else {
      const icon = store.id === "" ? "∅" : "≈";
      button.append(el("span", icon, { className: "supermarket-option__empty", ariaHidden: "true" }));
    }
    button.append(el("span", store.name, { className: "image-option__label" }));
    button.addEventListener("click", () => {
      select.value = String(store.id);
      select.dispatchEvent(new Event("change", { bubbles: true }));
    });
    buttons.push([button, String(store.id)]);
    container.append(button);
  }

  const sync = () => {
    for (const [button, id] of buttons) {
      const selected = select.value === id;
      button.classList.toggle("is-selected", selected);
      button.setAttribute("aria-checked", String(selected));
    }
  };
  select.addEventListener("change", sync);
  sync();
}
