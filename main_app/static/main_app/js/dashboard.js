import {
  getSupermarkets, getDietTags, getTools, getIngredients, getMyPreferences, saveMyPreferences, generatePlan,
} from "./api.js?v=3";
import { el } from "./dom.js?v=3";
import { fillImageOptions, fillSupermarketOptions } from "./choices.js?v=1";

const form = document.getElementById("plan-form");
const statusEl = document.getElementById("status");
const excludedBox = document.getElementById("excluded-chips");

let excludedIds = []; // ingredients the user never wants, from their saved preferences
let ingredients = [];
let supermarkets = [];
const servingsInput = form.elements.servings;
const servingPeople = document.getElementById("serving-people");
const MAX_VISIBLE_SERVINGS = 8;
const loader = document.getElementById("plan-loader");

function showStatus(message, isError = false) {
  statusEl.textContent = message;
  statusEl.className = isError ? "error" : "";
}

function fillCheckboxes(container, name, items) {
  fillImageOptions(container, name, items);
}

const checkedValues = (name) =>
  [...form.querySelectorAll(`input[name="${name}"]:checked`)].map((i) => i.value);
const checkedIds = (name) => checkedValues(name).map(Number);

function setChecked(name, ids = []) {
  form.querySelectorAll(`input[name="${name}"]`).forEach((i) => {
    i.checked = ids.includes(Number(i.value));
  });
}

function renderServingPeople() {
  const servings = Math.max(1, Number(servingsInput.value) || 1);
  const visibleCount = Math.min(servings, MAX_VISIBLE_SERVINGS);
  servingPeople.replaceChildren();
  for (let index = 1; index <= MAX_VISIBLE_SERVINGS; index++) {
    const person = el("button", undefined, {
      type: "button",
      className: `serving-person${index <= visibleCount ? " is-filled" : ""}`,
      tabIndex: -1,
    });
    person.append(el("img", undefined, {
      src: servingPeople.dataset.imageUrl,
      alt: "",
    }));
    person.addEventListener("click", () => {
      servingsInput.value = String(index);
      renderServingPeople();
      servingsInput.dispatchEvent(new Event("change", { bubbles: true }));
    });
    servingPeople.append(person);
  }
  if (servings > MAX_VISIBLE_SERVINGS) {
    servingPeople.append(el("span", `+${servings - MAX_VISIBLE_SERVINGS}`, {
      className: "serving-more",
      title: `${servings} servings selected`,
    }));
  }
}

function renderExcluded() {
  excludedBox.replaceChildren();
  if (excludedIds.length === 0) {
    excludedBox.append(el("span", "No excluded ingredients yet", { className: "empty-option-hint" }));
    return;
  }
  for (const id of excludedIds) {
    const ingredient = ingredients.find((item) => item.id === id);
    const remove = el("button", undefined, {
      type: "button", className: "chip ingredient-chip selected",
      title: ingredient ? `Remove ${ingredient.name}` : `Remove ingredient ${id}`,
    });
    if (ingredient?.image_url) {
      remove.append(el("img", undefined, { src: ingredient.image_url, alt: "", loading: "lazy" }));
    }
    remove.append(el("span", ingredient ? ingredient.name : String(id), { className: "image-only-chip__label" }));
    remove.addEventListener("click", () => {
      excludedIds = excludedIds.filter((excludedId) => excludedId !== id);
      renderExcluded();
    });
    excludedBox.append(remove, " ");
  }
}

function readForm() {
  const f = form.elements;
  const tools = checkedIds("tool");
  return {
    supermarket: Number(f.supermarket.value),
    servings: Number(f.servings.value),
    days: Number(f.days.value),
    meal_types: checkedValues("meal"),
    budget_bd: f.budget.value === "" ? null : f.budget.value,
    max_calories_per_day: f.max_calories_per_day.value === "" ? null : Number(f.max_calories_per_day.value),
    diet_tag_ids: checkedIds("diet"),
    excluded_ingredient_ids: excludedIds,
    tool_ids: tools.length ? tools : null, // null = no tool filtering
    estimate_missing: f.estimate_missing.checked,
    allow_unpriced: f.allow_unpriced.checked,
  };
}

async function init() {
  try {
    const [storeList, tags, tools, allIngredients, prefs] = await Promise.all([
      getSupermarkets(), getDietTags(), getTools(), getIngredients(), getMyPreferences(),
    ]);
    supermarkets = storeList;
    ingredients = allIngredients;
    const select = form.elements.supermarket;
    for (const s of supermarkets) select.append(el("option", s.name, { value: s.id }));
    fillCheckboxes(document.getElementById("diet-options"), "diet", tags);
    fillCheckboxes(document.getElementById("tool-options"), "tool", tools);
    const ingredientList = document.getElementById("ingredient-list");
    for (const ingredient of ingredients) {
      ingredientList.append(el("option", undefined, { value: ingredient.name }));
    }

    // Prefill from saved preferences
    if (prefs.preferred_supermarket) select.value = prefs.preferred_supermarket;
    fillSupermarketOptions(document.getElementById("supermarket-options"), select, supermarkets);
    if (prefs.servings) servingsInput.value = prefs.servings;
    renderServingPeople();
    if (prefs.budget_bd) form.elements.budget.value = prefs.budget_bd;
    setChecked("diet", prefs.dietary_restrictions);
    setChecked("tool", prefs.avalibale_tools);
    excludedIds = prefs.excluded_ingredients ?? [];
    renderExcluded();
  } catch (error) {
    showStatus(error.message, true);
  }
}

document.getElementById("add-excluded").addEventListener("click", () => {
  const input = form.elements.excluded_input;
  const match = ingredients.find((ingredient) =>
    ingredient.name.toLowerCase() === input.value.trim().toLowerCase());
  if (!match) {
    showStatus("Pick an ingredient from the list.", true);
    return;
  }
  if (!excludedIds.includes(match.id)) excludedIds.push(match.id);
  input.value = "";
  showStatus("");
  renderExcluded();
});

servingsInput.addEventListener("input", renderServingPeople);

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const request = readForm();
  if (request.meal_types.length === 0) {
    showStatus("Choose at least one meal.", true);
    return;
  }
  const button = document.getElementById("plan-button");
  button.disabled = true;
  showStatus("");
  loader.dataset.scene = Math.random() < 0.5 ? "stir" : "fall";
  loader.hidden = false;
  try {
    const [planResult] = await Promise.allSettled([
      generatePlan(request),
      new Promise((resolve) => setTimeout(resolve, 6000)),
    ]);
    if (planResult.status === "rejected") throw planResult.reason;
    const plan = planResult.value;
    const supermarket = supermarkets.find((item) => String(item.id) === String(request.supermarket)) ?? null;
    sessionStorage.setItem("generatedPlan", JSON.stringify({ plan, request, supermarket }));
    window.location.assign("/plan-generated/");
  } catch (error) {
    showStatus(error.message, true);
  } finally {
    button.disabled = false;
    loader.hidden = true;
  }
});

document.getElementById("save-prefs").addEventListener("click", async () => {
  const data = readForm();
  try {
    await saveMyPreferences({
      preferred_supermarket: data.supermarket,
      budget_bd: data.budget_bd,
      servings: data.servings,
      dietary_restrictions: data.diet_tag_ids,
      avalibale_tools: data.tool_ids ?? [],
      excluded_ingredients: data.excluded_ingredient_ids,
    });
    showStatus("Preferences saved.");
  } catch (error) {
    showStatus(error.message, true);
  }
});

renderServingPeople();
init();