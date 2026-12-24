import { getSavedPlan, updateSavedPlan, swapRecipe } from "./api.js?v=3";
import { el } from "./dom.js?v=3";
import { renderPlan, stateFromJson, stateToJson } from "./plan_view.js?v=8";
import { printMode, renderRecipeSheets } from "./print.js?v=3";

const root = document.getElementById("saved-plan");
const statusEl = document.getElementById("status");
const planEl = document.getElementById("plan-result");
const sheetsEl = document.getElementById("recipe-sheets");
const planId = Number(root.dataset.id);

let saved = null;
let state = null;
let timer;

function showStatus(message, isError = false) {
  statusEl.textContent = message;
  statusEl.className = isError ? "error" : "";
}

// Save tick-offs and removals shortly after the last change.
function onStateChange() {
  clearTimeout(timer);
  timer = setTimeout(async () => {
    try {
      await updateSavedPlan(planId, { list_state: stateToJson(state) });
    } catch (error) {
      showStatus(error.message, true);
    }
  }, 400);
}

const canSwap = () => Boolean(saved.filters && saved.filters.supermarket);

async function handleSwap(day, slot) {
  try {
    showStatus("Finding another recipe...");
    const plan = await swapRecipe({ ...saved.filters, plan: saved.plan, day, slot });
    const updated = await updateSavedPlan(planId, { plan });
    saved.plan = updated.plan;
    sheetsEl.replaceChildren();
    draw();
    showStatus("Plan updated and saved.");
  } catch (error) {
    showStatus(error.message, true);
  }
}

function draw() {
  renderPlan(saved.plan, planEl, { onSwap: canSwap() ? handleSwap : null, state, onStateChange });
}

async function init() {
  try {
    saved = await getSavedPlan(planId);
    state = stateFromJson(saved.list_state);
    document.title = saved.name;
    const when = new Date(saved.created_at).toLocaleDateString();
    const titleRow = el("div", undefined, { className: "saved-plan-heading" });
    titleRow.append(
      el("h1", saved.name, { className: "saved-plan-title" }),
      el("span", when, { className: "saved-plan-date" }),
    );
    root.prepend(titleRow);
    const meta = document.getElementById("plan-meta");
    const store = el("span", undefined, { className: "saved-plan-store" });
    if (saved.supermarket_image_url) {
      store.append(el("img", undefined, {
        src: saved.supermarket_image_url,
        alt: "",
        className: "supermarket-logo",
      }));
    }
    store.append(el("span", saved.supermarket_name ?? "no store"));
    meta.replaceChildren(
      store,
    );
    const actions = document.getElementById("plan-actions");
    actions.prepend(el("span", `${saved.servings} serving${saved.servings === 1 ? "" : "s"} per meal`, {
      className: "saved-plan-servings",
    }));
    document.getElementById("plan-actions").hidden = false;
    draw();
  } catch (error) {
    showStatus(error.message, true);
  }
}

document.getElementById("print-list").addEventListener("click", () => printMode("list"));
document.getElementById("print-recipes").addEventListener("click", async () => {
  try {
    await renderRecipeSheets(saved.plan, saved.servings, sheetsEl);
    printMode("recipes");
  } catch (error) {
    showStatus(error.message, true);
  }
});

init();