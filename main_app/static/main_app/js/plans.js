import { getSavedPlans, deleteSavedPlan } from "./api.js";
import { el } from "./dom.js";

const statusEl = document.getElementById("status");
const plansEl = document.getElementById("plans-list");
const emptyEl = document.getElementById("empty-message");
const toggleEl = document.getElementById("plans-toggle");
let plansExpanded = false;

toggleEl.addEventListener("click", () => {
  plansExpanded = !plansExpanded;
  plansEl.classList.toggle("is-expanded", plansExpanded);
  toggleEl.setAttribute("aria-expanded", String(plansExpanded));
  toggleEl.textContent = plansExpanded ? "Show plans as a belt" : "Expand all plans";
});

function showStatus(message, isError = false) {
  statusEl.textContent = message;
  statusEl.className = isError ? "error" : "";
}

function render(plans) {
  plansEl.replaceChildren();
  plansEl.hidden = plans.length === 0;
  emptyEl.hidden = plans.length > 0;
  toggleEl.hidden = plans.length < 2;
  plansEl.classList.toggle("is-expanded", plansExpanded);
  for (const plan of plans) {
    const card = el("article", undefined, { className: "saved-plan-card" });
    const planLink = el("a", undefined, {
      href: `/plans/${plan.id}/`,
      className: "saved-plan-card__preview",
      ariaLabel: `Open ${plan.name || "plan"}`,
    });
    if (plan.preview_image_url) {
      planLink.append(el("img", undefined, {
        src: plan.preview_image_url,
        alt: "",
        className: "saved-plan-card__image",
        loading: "lazy",
      }));
    } else {
      planLink.append(el("span", "Open plan", { className: "saved-plan-card__placeholder" }));
    }
    const heading = el("h2");
    heading.append(el("a", plan.name || "Plan", { href: `/plans/${plan.id}/` }));
    const details = el("dl", undefined, { className: "saved-plan-card__details" });
    const addDetail = (label, value) => {
      details.append(el("dt", label), el("dd", value));
    };
    addDetail("Saved", new Date(plan.created_at).toLocaleDateString());
    const store = el("dd", undefined, { className: "saved-plan-store" });
    if (plan.supermarket_image_url) {
      store.append(el("img", undefined, {
        src: plan.supermarket_image_url,
        alt: "",
        className: "supermarket-logo",
        loading: "lazy",
      }));
    }
    store.append(el("span", plan.supermarket_name ?? "-"));
    details.append(el("dt", "Store"), store);
    addDetail("Meals", `${plan.days} day(s): ${plan.meal_types.join(", ")}`);
    addDetail("Total", `BD ${Number(plan.total_cost_bd).toFixed(3)}`);

    const deleteButton = el("button", undefined, {
      type: "button",
      className: "plan-icon-button",
      ariaLabel: `Delete ${plan.name || "plan"}`,
      title: "Delete plan",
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
    deleteButton.append(svg);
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
    card.append(planLink, heading, details, actions);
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
