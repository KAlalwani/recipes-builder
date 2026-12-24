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
