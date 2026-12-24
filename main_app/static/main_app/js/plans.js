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
  toggleEl.setAttribute("aria-label", plansExpanded ? "Show plans as a belt" : "Expand all plans");
  toggleEl.title = plansExpanded ? "Show plans as a belt" : "Expand all plans";
  toggleEl.innerHTML = plansExpanded
    ? '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>'
    : '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z" fill="none" stroke="currentColor" stroke-width="2"/></svg>';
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
    const planTitle = plan.name || "Plan";
    heading.classList.toggle("is-long", planTitle.length > 14);
    heading.classList.toggle("is-very-long", planTitle.length > 28);
    heading.append(el("a", planTitle, { href: `/plans/${plan.id}/` }));
    const details = el("div", undefined, { className: "saved-plan-card__details" });
    const date = el("span", new Date(plan.created_at).toLocaleDateString(), {
      className: "saved-plan-card__date",
    });
    const summary = el("div", undefined, { className: "saved-plan-card__summary" });
    const mealCount = plan.days * plan.meal_types.length;
    summary.append(
      el("strong", `${mealCount} meals`, { className: "saved-plan-card__meals" }),
      el("span", `BD ${Number(plan.total_cost_bd).toFixed(3)}`, { className: "saved-plan-card__total" }),
    );
    details.append(date, summary);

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
    const header = el("div", undefined, { className: "saved-plan-card__header" });
    header.append(heading, date);
    card.append(header, planLink, details, actions);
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
