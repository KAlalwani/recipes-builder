// Draws a meal plan (days + grocery list) into a container. Used by the dashboard and saved plans.
import { el, capitalize, bd } from "./dom.js";

export function renderPlan(plan, container) {
  container.replaceChildren();

  for (const note of plan.notes ?? []) container.append(el("p", note, { className: "note" }));

  container.append(el("h2", "Meal plan"));
  for (const day of plan.days) {
    container.append(el("h3", `Day ${day.day}`));
    const list = el("ul");
    for (const meal of day.meals) {
      const item = el("li");
      item.append(el("strong", `${capitalize(meal.slot)}: `));
      if (meal.recipe) {
        item.append(el("a", meal.recipe.title, { href: `/recipes/${meal.recipe.id}/` }));
        if (meal.recipe.calories_per_serving) item.append(` (~${meal.recipe.calories_per_serving} kcal)`);
      } else {
        item.append("no recipe found");
      }
      list.append(item);
    }
    container.append(list);
    if (day.calories_per_serving) {
      container.append(el("p", `About ${day.calories_per_serving} kcal per person this day`, { className: "meta" }));
    }
  }

  if (plan.grocery_list.length > 0) {
    container.append(el("h2", "Grocery list"));
    const table = el("table");
    const head = el("tr");
    for (const h of ["Ingredient", "Product", "Packs to buy", "Cost (BD)"]) head.append(el("th", h));
    table.append(head);
    for (const line of plan.grocery_list) {
      const product = line.estimated ? `${line.product} (estimate from ${line.store})` : line.product;
      const row = el("tr");
      row.append(
        el("td", line.ingredient),
        el("td", product),
        el("td", line.packs === 0 ? "In stock" : String(line.packs)),
        el("td", bd(line.cost_bd)),
      );
      table.append(row);
    }
    container.append(table);

    let total = `Total: BD ${bd(plan.total_cost_bd)}`;
    if (plan.budget_bd !== null && plan.budget_bd !== undefined) total += ` (budget: BD ${bd(plan.budget_bd)})`;
    container.append(el("p", total, { className: "total" }));
  }

  if (plan.unpriced.length > 0) {
    container.append(el("p", `No price available for: ${plan.unpriced.join(", ")}`));
  }
}
