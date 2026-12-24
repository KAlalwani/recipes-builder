import { el } from "./dom.js?v=3";

const starImage = document.querySelector('meta[name="star-image"]')?.content;
if (!starImage) throw new Error("Star image URL is missing from the base template.");

export function starIcon(className = "") {
  const icon = el("img", undefined, {
    src: starImage,
    alt: "",
    className: `star-icon ${className}`.trim(),
  });
  icon.setAttribute("aria-hidden", "true");
  return icon;
}

export function starRating(value) {
  const parsed = Number(value);
  const score = Number.isFinite(parsed) ? Math.min(5, Math.max(0, parsed)) : 0;
  const rating = el("span", undefined, { className: "star-rating" });
  rating.setAttribute("role", "img");
  rating.setAttribute("aria-label", `${score} out of 5 stars`);
  for (let index = 1; index <= 5; index++) {
    rating.append(starIcon(index <= Math.round(score) ? "star-icon--filled" : "star-icon--empty"));
  }
  return rating;
}

export function starPicker(value = 5) {
  let selected = Math.min(5, Math.max(1, Number(value) || 5));
  const input = el("input", undefined, { type: "hidden", name: "stars", value: selected });
  const picker = el("span", undefined, { className: "star-picker" });
  picker.setAttribute("role", "radiogroup");
  picker.setAttribute("aria-label", "Rating");

  const buttons = [];
  const update = () => {
    input.value = String(selected);
    for (const [button, score] of buttons) {
      button.setAttribute("aria-checked", String(score === selected));
      button.setAttribute("tabindex", score === selected ? "0" : "-1");
      button.querySelector(".star-icon").className =
        `star-icon ${score <= selected ? "star-icon--filled" : "star-icon--empty"}`;
    }
  };

  for (let score = 1; score <= 5; score++) {
    const button = el("button", undefined, {
      type: "button",
      className: "star-picker__button",
      ariaLabel: `${score} star${score === 1 ? "" : "s"}`,
    });
    button.setAttribute("role", "radio");
    button.append(starIcon());
    button.addEventListener("click", () => {
      selected = score;
      update();
    });
    buttons.push([button, score]);
    picker.append(button);
  }
  update();
  return { picker, input };
}
