import { getSavedPlan } from "./api.js";
import { el } from "./dom.js";
import { renderPlan } from "./plan_view.js";

const root = document.getElementById("saved-plan");
const statusEl = document.getElementById("status");
const planEl = document.getElementById("plan-result");

async function init() {
  try {
    const saved = await getSavedPlan(Number(root.dataset.id));
    document.title = saved.name;
    root.prepend(el("h1", saved.name));
    const when = new Date(saved.created_at).toLocaleDateString();
    document.getElementById("plan-meta").textContent =
      `Saved ${when} · ${saved.supermarket_name ?? "no store"} · ${saved.servings} serving(s) per meal. ` +
      "Prices are as they were when you saved this plan.";
    renderPlan(saved.plan, planEl);
  } catch (error) {
    statusEl.textContent = error.message;
    statusEl.className = "error";
  }
}

init();
