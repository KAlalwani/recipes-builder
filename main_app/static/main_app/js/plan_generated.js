import { savePlan, swapRecipe } from "./api.js?v=3";
import { el } from "./dom.js?v=3";
import { emptyState, renderPlan, stateFromJson, stateToJson } from "./plan_view.js?v=3";
import { printMode, renderRecipeSheets } from "./print.js?v=3";

const storageKey = "generatedPlan";
const statusEl = document.getElementById("status");
const resultEl = document.getElementById("plan-result");
const sheetsEl = document.getElementById("recipe-sheets");
const saveArea = document.getElementById("save-area");
const actions = document.getElementById("plan-actions");
const saveMessage = document.getElementById("save-message");

let lastPlan = null;
let lastRequest = null;
let listState = emptyState();

function showStatus(message, isError = false) {
  statusEl.textContent = message;
  statusEl.className = isError ? "error" : "";
}

function persistPlan() {
  sessionStorage.setItem(storageKey, JSON.stringify({
    plan: lastPlan,
    request: lastRequest,
    listState: stateToJson(listState),
  }));
}

function draw() {
  renderPlan(lastPlan, resultEl, {
    onSwap: handleSwap,
    state: listState,
    onStateChange: (state) => {
      listState = state;
      try {
        persistPlan();
      } catch (error) {
        showStatus(error.message, true);
      }
    },
  });
}

async function handleSwap(day, slot) {
  try {
    showStatus("Finding another recipe...");
    lastPlan = await swapRecipe({ ...lastRequest, plan: lastPlan, day, slot });
    draw();
    sheetsEl.replaceChildren();
    persistPlan();
    showStatus("");
  } catch (error) {
    showStatus(error.message, true);
  }
}

function loadPlan() {
  let stored;
  try {
    stored = sessionStorage.getItem(storageKey);
  } catch (error) {
    showStatus(error.message, true);
    return;
  }
  if (!stored) {
    showStatus("No generated plan was found. Generate a plan first.", true);
    return;
  }

  try {
    const data = JSON.parse(stored);
    if (!data || !data.plan || !data.request) {
      throw new Error("The generated plan data is invalid. Please generate a new plan.");
    }
    lastPlan = data.plan;
    lastRequest = data.request;
    listState = stateFromJson(data.listState);
    draw();
    actions.hidden = false;
    saveArea.hidden = false;
  } catch (error) {
    showStatus(error.message, true);
  }
}

document.getElementById("save-plan").addEventListener("click", async () => {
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

loadPlan();
