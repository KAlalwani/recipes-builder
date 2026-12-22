import {
  getSupermarkets, getDietTags, getTools, getIngredients, getMyPreferences, saveMyPreferences, generatePlan, savePlan, swapRecipe,
} from "./api.js?v=3";
import { el } from "./dom.js?v=3";
import { emptyState, renderPlan, stateToJson } from "./plan_view.js?v=3";
import { printMode, renderRecipeSheets } from "./print.js?v=3";

const form = document.getElementById("plan-form");
const statusEl = document.getElementById("status");
const resultEl = document.getElementById("plan-result");
const sheetsEl = document.getElementById("recipe-sheets");
const saveArea = document.getElementById("save-area");
const actions = document.getElementById("plan-actions");
const saveMessage = document.getElementById("save-message");
const excludedBox = document.getElementById("excluded-chips");

let lastPlan = null;
let lastRequest = null;
let listState = emptyState();
let excludedIds = []; // ingredients the user never wants, from their saved preferences
let ingredients = [];

function showStatus(message, isError = false) {
  statusEl.textContent = message;
  statusEl.className = isError ? "error" : "";
}

function fillCheckboxes(container, name, items) {
  container.replaceChildren();
  for (const item of items) {
    const input = el("input", undefined, { type: "checkbox", name, value: item.id });
    const label = el("label");
    label.append(input, " " + item.name);
    container.append(label);
  }
}

const checkedValues = (name) =>
  [...form.querySelectorAll(`input[name="${name}"]:checked`)].map((i) => i.value);
const checkedIds = (name) => checkedValues(name).map(Number);

function setChecked(name, ids = []) {
  form.querySelectorAll(`input[name="${name}"]`).forEach((i) => {
    i.checked = ids.includes(Number(i.value));
  });
}

function renderExcluded() {
  excludedBox.replaceChildren();
  if (excludedIds.length === 0) {
    excludedBox.append(el("span", "None"));
    return;
  }
  for (const id of excludedIds) {
    const ingredient = ingredients.find((item) => item.id === id);
    const remove = el("button", `${ingredient ? ingredient.name : id} \u00d7`, {
      type: "button", className: "chip",
    });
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

function draw() {
  renderPlan(lastPlan, resultEl, { onSwap: handleSwap, state: listState });
}

async function handleSwap(day, slot) {
  try {
    showStatus("Finding another recipe...");
    lastPlan = await swapRecipe({ ...lastRequest, plan: lastPlan, day, slot });
    draw();
    sheetsEl.replaceChildren(); // recipe sheets are rebuilt when printing
    showStatus("");
  } catch (error) {
    showStatus(error.message, true);
  }
}

async function init() {
  try {
    const [supermarkets, tags, tools, allIngredients, prefs] = await Promise.all([
      getSupermarkets(), getDietTags(), getTools(), getIngredients(), getMyPreferences(),
    ]);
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
    if (prefs.servings) form.elements.servings.value = prefs.servings;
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

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const request = readForm();
  if (request.meal_types.length === 0) {
    showStatus("Choose at least one meal.", true);
    return;
  }
  const button = document.getElementById("plan-button");
  button.disabled = true;
  showStatus("Planning...");
  try {
    lastPlan = await generatePlan(request);
    lastRequest = request;
    listState = emptyState();
    draw();
    sheetsEl.replaceChildren();
    saveArea.hidden = false;
    actions.hidden = false;
    saveMessage.replaceChildren();
    showStatus("");
  } catch (error) {
    showStatus(error.message, true);
  } finally {
    button.disabled = false;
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

document.getElementById("save-plan").addEventListener("click", async () => {
  if (!lastPlan) return;
  try {
    const saved = await savePlan({
      name: document.getElementById("plan-name").value.trim(),
      supermarket: lastRequest.supermarket,
      servings: lastRequest.servings,
      days: lastRequest.days,
      meal_types: lastRequest.meal_types,
      plan: lastPlan,
      filters: lastRequest,
      list_state: stateToJson(listState),
    });
    saveMessage.replaceChildren("Saved. ", el("a", "Open it in My plans", { href: `/plans/${saved.id}/` }));
  } catch (error) {
    showStatus(error.message, true);
  }
});

document.getElementById("print-list").addEventListener("click", () => printMode("list"));
document.getElementById("print-recipes").addEventListener("click", async () => {
  try {
    await renderRecipeSheets(lastPlan, lastRequest.servings, sheetsEl);
    printMode("recipes");
  } catch (error) {
    showStatus(error.message, true);
  }
});

init();