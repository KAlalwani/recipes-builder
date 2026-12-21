import { getSavedPlans, deleteSavedPlan } from "./api.js";
import { el } from "./dom.js";

const statusEl = document.getElementById("status");
const tableEl = document.getElementById("plans-table");
const bodyEl = document.getElementById("plans-body");
const emptyEl = document.getElementById("empty-message");

function showStatus(message, isError = false) {
  statusEl.textContent = message;
  statusEl.className = isError ? "error" : "";
}

function render(plans) {
  bodyEl.replaceChildren();
  tableEl.hidden = plans.length === 0;
  emptyEl.hidden = plans.length > 0;
  for (const plan of plans) {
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
    const nameCell = el("td");
    nameCell.append(el("a", plan.name || "Plan", { href: `/plans/${plan.id}/` }));
    const actionsCell = el("td");
    actionsCell.append(deleteButton);

    const row = el("tr");
    row.append(
      nameCell,
      el("td", new Date(plan.created_at).toLocaleDateString()),
      el("td", plan.supermarket_name ?? "-"),
      el("td", `${plan.days} day(s): ${plan.meal_types.join(", ")}`),
      el("td", `BD ${Number(plan.total_cost_bd).toFixed(3)}`),
      actionsCell,
    );
    bodyEl.append(row);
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
