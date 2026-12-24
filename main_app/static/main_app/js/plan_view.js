// Draws a meal plan (days + grocery list) into a container.
// options: { onSwap(day, slot), state, onStateChange(state) }
//   state = { checked: Set of ingredient names, removed: Set of ingredient names }
import { el, capitalize, bd } from "./dom.js?v=3";

export const emptyState = () => ({ checked: new Set(), removed: new Set() });
export const stateFromJson = (json = {}) => ({
  checked: new Set(json.checked ?? []),
  removed: new Set(json.removed ?? []),
});
export const stateToJson = (state) => ({ checked: [...state.checked], removed: [...state.removed] });

// Total of the lines still on the list, in whole fils to avoid floating point drift.
export function groceryTotal(plan, state = emptyState()) {
  const fils = plan.grocery_list
    .filter((line) => !state.removed.has(line.ingredient))
    .reduce((sum, line) => sum + Math.round(Number(line.cost_bd) * 1000), 0);
  return fils / 1000;
}

export function renderPlan(plan, container, options = {}) {
  const { onSwap = null, state = emptyState(), onStateChange = () => {} } = options;
  const redraw = () => renderPlan(plan, container, options);
  container.replaceChildren();

  for (const note of plan.notes ?? []) container.append(el("p", note, { className: "note" }));

  // ----- days -----
  const days = el("div", undefined, { className: "plan-days" });
  days.append(el("h2", "Meal plan"));
  const belt = el("div", undefined, { className: "meal-belt" });
  for (const day of plan.days) {
    const dayGroup = el("section", undefined, { className: "meal-day-group" });
    dayGroup.append(el("h3", `Day ${day.day}`));
    for (const meal of day.meals) {
      const item = el("article", undefined, { className: "meal-card" });
      item.append(el("strong", capitalize(meal.slot), { className: "meal-card__slot" }));
      if (meal.recipe) {
        const recipeLink = el("a", undefined, {
          href: `/recipes/${meal.recipe.id}/`,
          className: "meal-card__recipe",
          title: meal.recipe.title,
        });
        if (meal.recipe.image_url) {
          recipeLink.append(el("img", undefined, {
            src: meal.recipe.image_url,
            alt: "",
            className: "meal-card__image",
            loading: "lazy",
          }));
        }
        const overlay = el("span", undefined, { className: "meal-card__overlay" });
        overlay.append(
          el("strong", capitalize(meal.slot)),
          el("span", meal.recipe.title, { className: "meal-card__recipe-title" }),
        );
        if (meal.recipe.calories_per_serving) {
          overlay.append(el("span", `~${meal.recipe.calories_per_serving} kcal per serving`, { className: "meta" }));
        }
        if (meal.recipe.estimated_total_cost_bd !== null
            && meal.recipe.estimated_total_cost_bd !== undefined) {
          const costs = el("span", undefined, { className: "meal-card__price" });
          costs.append(el("strong", `~BD ${bd(meal.recipe.estimated_total_cost_bd)} total`));
          if (meal.recipe.estimated_cost_per_serving_bd !== null
              && meal.recipe.estimated_cost_per_serving_bd !== undefined) {
            costs.append(el("span",
              `BD ${bd(meal.recipe.estimated_cost_per_serving_bd)} per serving`,
              { className: "meal-card__price-unit" }));
          }
          overlay.append(costs);
        }
        recipeLink.append(overlay);
        item.append(recipeLink);
      } else {
        item.append(el("span", "No recipe found", { className: "meal-card__empty" }));
      }
      if (onSwap) {
        const swap = el("button", meal.recipe ? "Different recipe" : "Try to find one", {
          type: "button", className: "swap no-print",
        });
        swap.addEventListener("click", async () => {
          swap.disabled = true;
          await onSwap(day.day, meal.slot);
          swap.disabled = false;
        });
        item.append(swap);
      }
      dayGroup.append(item);
    }
    if (day.calories_per_serving) {
      dayGroup.append(el("p", `About ${day.calories_per_serving} kcal per person this day`, { className: "meta" }));
    }
    belt.append(dayGroup);
  }
  days.append(belt);
  container.append(days);

  // ----- grocery list -----
  const grocery = el("div", undefined, { className: "grocery" });
  const visible = plan.grocery_list.filter((line) => !state.removed.has(line.ingredient));
  const removed = plan.grocery_list.filter((line) => state.removed.has(line.ingredient));

  if (plan.grocery_list.length > 0) {
    grocery.append(el("h2", "Grocery list"));
    const table = el("table");
    const head = el("tr");
    for (const h of ["Got it", "Ingredient", "Product", "Packs to buy", "Cost (BD)"]) head.append(el("th", h));
    table.append(head);

    for (const line of visible) {
      const box = el("input", undefined, {
        type: "checkbox", checked: state.checked.has(line.ingredient), ariaLabel: `Got ${line.ingredient}`,
      });
      const row = el("tr", undefined, { className: box.checked ? "done" : "" });
      box.addEventListener("change", () => {
        if (box.checked) state.checked.add(line.ingredient);
        else state.checked.delete(line.ingredient);
        row.className = box.checked ? "done" : "";
        onStateChange(state);
      });
      const boxCell = el("td");
      boxCell.append(box);

      const productCell = el("td", line.product);
      if (line.estimated) {
        const source = el("span", undefined, { className: "store-source" });
        source.append("(estimate from ");
        if (line.store_image_url) {
          source.append(el("img", undefined, {
            src: line.store_image_url,
            alt: "",
            className: "supermarket-logo",
            loading: "lazy",
          }));
        }
        source.append(el("span", line.store), ")");
        productCell.append(" ", source);
      }
      for (const similar of line.similar_in_stock ?? []) {
        const note = el("div", undefined, { className: "similar" });
        note.append(`You already have ${similar.ingredient} (${Number(similar.quantity)} ${similar.unit}), `
                    + "so you may not need to buy this. ");
        const skip = el("button", "Remove from list", { type: "button", className: "no-print" });
        skip.addEventListener("click", () => {
          state.removed.add(line.ingredient);
          onStateChange(state);
          redraw();
        });
        note.append(skip);
        productCell.append(note);
      }

      const ingredientCell = el("td", undefined, { className: "grocery-ingredient" });
      if (line.ingredient_image_url) {
        ingredientCell.append(el("img", undefined, {
          src: line.ingredient_image_url,
          alt: "",
          className: "grocery-ingredient__image",
          loading: "lazy",
        }));
      }
      const ingredientInfo = el("span", undefined, { className: "grocery-ingredient__info" });
      ingredientInfo.append(
        el("strong", line.ingredient, { className: "grocery-ingredient__name" }),
        el("span", `${Number(line.needed)} ${line.unit} needed`, { className: "grocery-ingredient__amount" }),
      );
      ingredientCell.append(ingredientInfo);

      const costPerItem = Number(line.cost_bd) / Math.max(1, Number(line.packs));
      row.append(
        boxCell,
        ingredientCell,
        productCell,
        el("td", line.packs === 0 ? "In stock" : String(line.packs)),
        el("td", undefined, { className: "grocery-price" }),
      );
      const priceCell = row.lastElementChild;
      priceCell.append(
        el("strong", `BD ${bd(line.cost_bd)}`, { className: "grocery-price__total" }),
        line.packs > 0
          ? el("span", `BD ${bd(costPerItem)} / pack`, { className: "grocery-price__unit" })
          : el("span", "No purchase needed", { className: "grocery-price__unit" }),
      );
      table.append(row);
    }
    grocery.append(table);

    let total = `Total: BD ${bd(groceryTotal(plan, state))}`;
    if (plan.budget_bd !== null && plan.budget_bd !== undefined) total += ` (budget: BD ${bd(plan.budget_bd)})`;
    if (removed.length > 0) total += ` (without ${removed.length} removed item${removed.length === 1 ? "" : "s"})`;
    grocery.append(el("p", total, { className: "total" }));

    if (removed.length > 0) {
      const box = el("p", "Removed from your list: ", { className: "removed no-print" });
      for (const line of removed) {
        const restore = el("button", `${line.ingredient} (restore)`, { type: "button" });
        restore.addEventListener("click", () => {
          state.removed.delete(line.ingredient);
          onStateChange(state);
          redraw();
        });
        box.append(restore, " ");
      }
      grocery.append(box);
    }
  }
  if (plan.unpriced.length > 0) {
    grocery.append(el("p", `No price available for: ${plan.unpriced.join(", ")}`));
  }
  container.append(grocery);
}