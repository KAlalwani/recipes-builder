import {
  getAccount, saveAccount, getMyPreferences, saveMyPreferences, getSupermarkets, getDietTags, getTools,
  getIngredients, getReviews, deleteReview, getSavedPlans, getStock,
} from "./api.js?v=3";
import { el } from "./dom.js?v=3";
import { starRating } from "./stars.js?v=1";

const PROFILE_ICONS = [
  ["apple", "Apple"],
  ["coconut", "Coconut"],
  ["dragon_fruit", "Dragon fruit"],
  ["kiwi", "Kiwi"],
  ["lemon", "Lemon"],
  ["lime", "Lime"],
  ["onion", "Onion"],
  ["papay", "Papaya"],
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
const supermarketImage = document.getElementById("supermarket-image");
const profileAvatar = document.querySelector(".profile-avatar");

let ingredients = [];
let excluded = []; // ingredient ids the user never wants in a plan

function say(node, message, isError = false) {
  node.textContent = message;
  node.className = isError ? "error" : "";
}

function fillCheckboxes(container, name, items, selected = []) {
  container.replaceChildren();
  for (const item of items) {
    const input = el("input", undefined, { type: "checkbox", name, value: item.id, checked: selected.includes(item.id) });
    const label = el("label", undefined, { className: "image-option" });
    label.append(input);
    if (item.image_url) {
      label.append(el("img", undefined, {
        src: item.image_url,
        alt: "",
        className: "option-image",
        loading: "lazy",
      }));
    }
    label.append(el("span", item.name));
    container.append(label);
  }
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
    const label = el("label", undefined, { className: "profile-icon-option" });
    label.append(input);
    if (value) {
      label.append(el("img", undefined, {
        src: `${container.dataset.imageBase}${value}.png`,
        alt: "",
        loading: "lazy",
      }));
    }
    label.append(el("span", labelText));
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

const checkedIds = (name) =>
  [...prefsForm.querySelectorAll(`input[name="${name}"]:checked`)].map((i) => Number(i.value));

function renderExcluded() {
  excludedBox.replaceChildren();
  if (excluded.length === 0) excludedBox.append(el("span", "None"));
  for (const id of excluded) {
    const ingredient = ingredients.find((i) => i.id === id);
    const remove = el("button", `${ingredient ? ingredient.name : id} \u00d7`, { type: "button", className: "chip selected" });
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
    const remove = el("button", "Delete", { type: "button" });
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

    document.getElementById("username").textContent = account.username;
    document.getElementById("joined").textContent = new Date(account.date_joined).toLocaleDateString();
    accountForm.elements.email.value = account.email;
    accountForm.elements.first_name.value = account.first_name;

    const select = prefsForm.elements.supermarket;
    select.append(el("option", "No preference", { value: "" }));
    for (const s of supermarkets) select.append(el("option", s.name, { value: s.id }));
    select.value = prefs.preferred_supermarket ?? "";
    const updateSupermarketImage = () => {
      const store = supermarkets.find((item) => String(item.id) === select.value);
      if (store?.image_url) {
        supermarketImage.src = store.image_url;
        supermarketImage.alt = `${store.name} logo`;
        supermarketImage.hidden = false;
      } else {
        supermarketImage.removeAttribute("src");
        supermarketImage.alt = "";
        supermarketImage.hidden = true;
      }
    };
    select.addEventListener("change", updateSupermarketImage);
    updateSupermarketImage();
    fillProfileIcons(
      document.getElementById("profile-icon-options"),
      prefs.profile_icon ?? "",
    );
    prefsForm.elements.servings.value = prefs.servings;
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
    say(accountStatus, "Account saved.");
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
  const profileIcon = prefsForm.querySelector('input[name="profile_icon"]:checked')?.value ?? "";
  try {
    await saveMyPreferences({
      profile_icon: profileIcon,
      preferred_supermarket: f.supermarket.value === "" ? null : Number(f.supermarket.value),
      budget_bd: f.budget.value === "" ? null : f.budget.value,
      servings: Number(f.servings.value),
      dietary_restrictions: checkedIds("diet"),
      avalibale_tools: checkedIds("tool"),
      excluded_ingredients: excluded,
    });
    updateProfileAvatar(profileIcon);
    say(prefsStatus, "Preferences saved. The meal planner will use them.");
  } catch (error) {
    say(prefsStatus, error.message, true);
  }
});

init();
