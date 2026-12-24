import {
  getAccount, saveAccount, getMyPreferences, saveMyPreferences, getSupermarkets, getDietTags, getTools,
  getIngredients, getReviews, deleteReview, getSavedPlans, getStock,
} from "./api.js?v=3";
import { el } from "./dom.js?v=3";
import { starRating } from "./stars.js?v=1";
import { fillImageOptions, fillSupermarketOptions } from "./choices.js?v=1";

const PROFILE_ICONS = [
  ["apple", "Apple"],
  ["blueberry", "Blueberry"],
  ["coconut", "Coconut"],
  ["dragon_fruit", "Dragon fruit"],
  ["kiwi", "Kiwi"],
  ["lemon", "Lemon"],
  ["lime", "Lime"],
  ["onion", "Onion"],
  ["papay", "Papaya"],
  ["peach", "Peach"],
  ["pineapple", "Pineapple"],
  ["strawberry", "Strawberry"],
  ["tomato", "Tomato"],
  ["watermelon", "Watermelon"],
];

const accountForm = document.getElementById("account-form");
const prefsForm = document.getElementById("prefs-form");
const excludedBox = document.getElementById("excluded-chips");
const reviewsEl = document.getElementById("my-reviews");
const accountStatus = document.getElementById("account-status");
const prefsStatus = document.getElementById("prefs-status");
const profileAvatar = document.querySelector(".profile-avatar");
const accountProfileIcon = document.getElementById("account-profile-icon");
const editAccountButton = document.getElementById("edit-account");
const cancelAccountButton = document.getElementById("cancel-account-edit");
const servingsInput = prefsForm.elements.servings;
const servingPeople = document.getElementById("profile-serving-people");

let ingredients = [];
let excluded = []; // ingredient ids the user never wants in a plan
let currentPrefs = null;

function say(node, message, isError = false) {
  node.textContent = message;
  node.className = isError ? "error" : "";
}

function fillCheckboxes(container, name, items, selected = []) {
  fillImageOptions(container, name, items, selected);
}

function fillProfileIcons(container, selectedIcon) {
  const options = [["", "No icon"], ...PROFILE_ICONS];
  container.replaceChildren();
  for (const [value, labelText] of options) {
    const input = el("input", undefined, {
      type: "radio",
      name: "profile_icon",
      value,
      checked: value === selectedIcon,
    });
    const label = el("label", undefined, {
      className: `image-option${value ? "" : " profile-icon-option--empty"}`,
      title: labelText,
    });
    label.append(input);
    if (value) {
      label.append(el("img", undefined, {
        src: `${container.dataset.imageBase}${value}.png`,
        alt: "",
        loading: "lazy",
      }));
    }
    else label.append(el("span", "No icon"));
    label.append(el("span", labelText, { className: "option-label" }));
    container.append(label);
  }
}

function updateProfileAvatar(icon) {
  if (!profileAvatar) return;
  if (icon) {
    profileAvatar.src = `${profileAvatar.dataset.iconBase}${icon}.png`;
    profileAvatar.hidden = false;
  } else {
    profileAvatar.removeAttribute("src");
    profileAvatar.hidden = true;
  }
}

function updateAccountProfileIcon(icon, base = document.getElementById("profile-icon-options").dataset.imageBase) {
  if (icon) {
    accountProfileIcon.src = `${base}${icon}.png`;
    accountProfileIcon.hidden = false;
  } else {
    accountProfileIcon.removeAttribute("src");
    accountProfileIcon.hidden = true;
  }
}

function setAccountEditing(editing) {
  accountForm.hidden = !editing;
  editAccountButton.hidden = editing;
  editAccountButton.setAttribute("aria-expanded", String(editing));
  if (editing) accountForm.querySelector('input[name="first_name"]').focus();
}

function renderServingPeople() {
  const count = Math.max(1, Number(servingsInput.value) || 1);
  servingPeople.replaceChildren();
  for (let index = 1; index <= 8; index++) {
    const button = el("button", undefined, {
      type: "button",
      className: `profile-serving-person${index <= count ? " is-filled" : ""}`,
      tabIndex: -1,
    });
    button.append(el("img", undefined, { src: servingPeople.dataset.imageUrl, alt: "" }));
    button.addEventListener("click", () => {
      servingsInput.value = String(index);
      renderServingPeople();
    });
    servingPeople.append(button);
  }
  if (count > 8) {
    servingPeople.append(el("span", `+${count - 8}`, { className: "profile-serving-more" }));
  }
}

const checkedIds = (name) =>
  [...prefsForm.querySelectorAll(`input[name="${name}"]:checked`)].map((i) => Number(i.value));

function renderExcluded() {
  excludedBox.replaceChildren();
  if (excluded.length === 0) excludedBox.append(el("span", "None"));
  for (const id of excluded) {
    const ingredient = ingredients.find((i) => i.id === id);
    const remove = el("button", undefined, {
      type: "button",
      className: "chip ingredient-chip selected",
      title: ingredient ? `Remove ${ingredient.name}` : `Remove ingredient ${id}`,
    });
    if (ingredient?.image_url) {
      remove.append(el("img", undefined, { src: ingredient.image_url, alt: "", loading: "lazy" }));
    }
    remove.append(el("span", ingredient ? ingredient.name : String(id), { className: "image-only-chip__label" }));
    remove.addEventListener("click", () => {
      excluded = excluded.filter((x) => x !== id);
      renderExcluded();
    });
    excludedBox.append(remove, " ");
  }
}

function renderReviews(reviews) {
  reviewsEl.replaceChildren();
  if (reviews.length === 0) {
    reviewsEl.append(el("p", "You haven't rated any recipes yet. Rate recipes to tune your plans."));
    return;
  }
  for (const review of reviews) {
    const item = el("div", undefined, { className: "review" });
    item.append(el("a", review.recipe_title, { href: `/recipes/${review.recipe}/` }), " ",
                starRating(review.stars));
    if (review.comment) item.append(el("p", review.comment));
    const remove = el("button", undefined, {
      type: "button",
      className: "review-delete",
      ariaLabel: `Delete rating for ${review.recipe_title}`,
      title: "Delete rating",
    });
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", "M3 6h18M8 6V3h8v3m-9 0 1 15h8l1-15M10 10v7M14 10v7");
    path.setAttribute("fill", "none");
    path.setAttribute("stroke", "currentColor");
    path.setAttribute("stroke-width", "2");
    path.setAttribute("stroke-linecap", "round");
    path.setAttribute("stroke-linejoin", "round");
    svg.append(path);
    remove.append(svg);
    remove.addEventListener("click", async () => {
      try {
        await deleteReview(review.id);
        renderReviews(await getReviews({ mine: 1 }));
      } catch (error) {
        reviewsEl.append(el("p", error.message, { className: "error" }));
      }
    });
    item.append(remove);
    reviewsEl.append(item);
  }
}

async function init() {
  try {
    const [account, prefs, supermarkets, diets, tools, all, reviews, plans, stock] = await Promise.all([
      getAccount(), getMyPreferences(), getSupermarkets(), getDietTags(), getTools(), getIngredients(),
      getReviews({ mine: 1 }), getSavedPlans(), getStock(),
    ]);
    ingredients = all;
    currentPrefs = prefs;

    document.getElementById("username").textContent = account.username;
    document.getElementById("joined").textContent = new Date(account.date_joined).toLocaleDateString();
    accountForm.elements.email.value = account.email;
    accountForm.elements.first_name.value = account.first_name;

    const select = prefsForm.elements.supermarket;
    select.append(el("option", "No preference", { value: "" }));
    for (const s of supermarkets) select.append(el("option", s.name, { value: s.id }));
    select.value = prefs.preferred_supermarket ?? "";
    fillSupermarketOptions(
      document.getElementById("supermarket-options"),
      select,
      supermarkets,
      true,
    );
    fillProfileIcons(
      document.getElementById("profile-icon-options"),
      prefs.profile_icon ?? "",
    );
    updateAccountProfileIcon(prefs.profile_icon ?? "");
    prefsForm.elements.servings.value = prefs.servings;
    renderServingPeople();
    prefsForm.elements.budget.value = prefs.budget_bd ?? "";
    fillCheckboxes(document.getElementById("diet-options"), "diet", diets, prefs.dietary_restrictions);
    fillCheckboxes(document.getElementById("tool-options"), "tool", tools, prefs.avalibale_tools);

    const list = document.getElementById("ingredient-list");
    for (const i of all) list.append(el("option", undefined, { value: i.name }));
    excluded = [...prefs.excluded_ingredients];
    renderExcluded();

    renderReviews(reviews);
    document.getElementById("plans-count").textContent = String(plans.length);
    document.getElementById("stock-count").textContent = String(stock.length);
  } catch (error) {
    say(prefsStatus, error.message, true);
  }
}

accountForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    await saveAccount({ email: accountForm.elements.email.value.trim(), first_name: accountForm.elements.first_name.value.trim() });
    const profileIcon = accountForm.querySelector('input[name="profile_icon"]:checked')?.value ?? "";
    currentPrefs = await saveMyPreferences({ ...currentPrefs, profile_icon: profileIcon });
    updateProfileAvatar(profileIcon);
    updateAccountProfileIcon(profileIcon);
    say(accountStatus, "Account saved.");
    setAccountEditing(false);
  } catch (error) {
    say(accountStatus, error.message, true);
  }
});

document.getElementById("add-excluded").addEventListener("click", () => {
  const input = prefsForm.elements.excluded_input;
  const match = ingredients.find((i) => i.name.toLowerCase() === input.value.trim().toLowerCase());
  if (!match) {
    say(prefsStatus, "Pick an ingredient from the list.", true);
    return;
  }
  if (!excluded.includes(match.id)) excluded.push(match.id);
  input.value = "";
  say(prefsStatus, "");
  renderExcluded();
});

prefsForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const f = prefsForm.elements;
  const profileIcon = currentPrefs?.profile_icon ?? "";
  try {
    currentPrefs = await saveMyPreferences({
      profile_icon: profileIcon,
      preferred_supermarket: f.supermarket.value === "" ? null : Number(f.supermarket.value),
      budget_bd: f.budget.value === "" ? null : f.budget.value,
      servings: Number(f.servings.value),
      dietary_restrictions: checkedIds("diet"),
      avalibale_tools: checkedIds("tool"),
      excluded_ingredients: excluded,
    });
    say(prefsStatus, "Preferences saved. The meal planner will use them.");
  } catch (error) {
    say(prefsStatus, error.message, true);
  }
});

editAccountButton.addEventListener("click", () => setAccountEditing(true));
cancelAccountButton.addEventListener("click", () => setAccountEditing(false));
servingsInput.addEventListener("input", renderServingPeople);

renderServingPeople();
init();
