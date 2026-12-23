import { getSavedPlans, deleteSavedPlan } from "./api.js";
import { el } from "./dom.js";

const statusEl = document.getElementById("status");
const plansEl = document.getElementById("plans-list");
const emptyEl = document.getElementById("empty-message");

function showStatus(message, isError = false) {
  statusEl.textContent = message;
  statusEl.className = isError ? "error" : "";
}

function render(plans) {
  plansEl.replaceChildren();
  plansEl.hidden = plans.length === 0;
  emptyEl.hidden = plans.length > 0;
  for (const plan of plans) {
    const card = el("article", undefined, { className: "saved-plan-card" });
    const heading = el("h2");
    heading.append(el("a", plan.name || "Plan", { href: `/plans/${plan.id}/` }));
    const details = el("dl", undefined, { className: "saved-plan-card__details" });
    const addDetail = (label, value) => {
      details.append(el("dt", label), el("dd", value));
    };
    addDetail("Saved", new Date(plan.created_at).toLocaleDateString());
    addDetail("Store", plan.supermarket_name ?? "-");
    addDetail("Meals", `${plan.days} day(s): ${plan.meal_types.join(", ")}`);
    addDetail("Total", `BD ${Number(plan.total_cost_bd).toFixed(3)}`);

    const deleteButton = el("button", "Delete", { type: "button" });
    deleteButton.addEventListener("click", async () => {
      if (!confirm(`Delete "${plan.name}"?`)) return;
      try {
        await deleteSavedPlan(plan.id);
        load();
      } catch (error) {
        showStatus(error.message, true);
      }
    });
    const actions = el("div", undefined, { className: "saved-plan-card__actions" });
    actions.append(deleteButton);
    card.append(heading, details, actions);
    plansEl.append(card);
  }
}

async function load() {
  try {
    render(await getSavedPlans());
  } catch (error) {
    showStatus(error.message, true);
  }
}

load();
