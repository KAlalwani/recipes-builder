// Draws a meal plan (days + grocery list) into a container.
// options: { onSwap(day, slot), state, onStateChange(state) }
//   state = { checked: Set of ingredient names, removed: Set of ingredient names }
import { el, capitalize, bd } from "./dom.js?v=3";

function actionIcon(path, label) {
  const button = el("button", undefined, {
    type: "button",
    className: "plan-icon-button no-print",
    ariaLabel: label,
    title: label,
  });
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const shape = document.createElementNS("http://www.w3.org/2000/svg", "path");
  shape.setAttribute("d", path);
  shape.setAttribute("fill", "none");
  shape.setAttribute("stroke", "currentColor");
  shape.setAttribute("stroke-width", "2");
  shape.setAttribute("stroke-linecap", "round");
  shape.setAttribute("stroke-linejoin", "round");
  svg.append(shape);
  button.append(svg);
  return button;
}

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
  const track = el("div", undefined, { className: "meal-track" });
  for (const day of plan.days) {
    const dayGroup = el("section", undefined, { className: "meal-day-group" });
    const dayCalories = day.calories_per_serving
      ? ` · ${day.calories_per_serving} kcal`
      : "";
    dayGroup.append(el("h3", `Day ${day.day}${dayCalories}`));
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
        const swap = actionIcon(
          "M20 7h-5V2M4 17h5v5M5.5 9A7 7 0 0 1 18 5l2 2M18.5 15A7 7 0 0 1 6 19l-2-2",
          meal.recipe ? "Different recipe" : "Try to find one",
        );
        swap.classList.add("swap");
        swap.addEventListener("click", async () => {
          swap.disabled = true;
          await onSwap(day.day, meal.slot);
          swap.disabled = false;
        });
        item.append(swap);
      }
      dayGroup.append(item);
    }
    track.append(dayGroup);
  }
  const clone = track.cloneNode(true);
  clone.classList.add("meal-track--clone");
  clone.setAttribute("aria-hidden", "true");
  clone.setAttribute("inert", "");
  belt.append(track, clone);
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
        const notice = el("div", undefined, { className: "stock-notice" });
        const trigger = el("button", "!", {
          type: "button",
          className: "stock-notice__trigger no-print",
          ariaLabel: "Show stock warning",
          title: "You may already have a similar ingredient",
          "aria-expanded": "false",
        });
        const popup = el("div", undefined, {
          className: "stock-notice__popup",
          role: "dialog",
          ariaLabel: "Stock warning",
          hidden: true,
        });
        popup.append(el("p",
          `You already have ${similar.ingredient} (${Number(similar.quantity)} ${similar.unit}), so you may not need to buy this.`,
        ));
        const skip = actionIcon("M3 6h18M8 6V3h8v3m-9 0 1 15h8l1-15M10 10v7M14 10v7", "Remove from grocery list");
        skip.addEventListener("click", () => {
          state.removed.add(line.ingredient);
          onStateChange(state);
          redraw();
        });
        trigger.addEventListener("click", (event) => {
          event.stopPropagation();
          const opening = popup.hidden;
          document.querySelectorAll(".stock-notice__popup").forEach((openPopup) => {
            if (openPopup !== popup) openPopup.hidden = true;
          });
          popup.hidden = !opening;
          trigger.setAttribute("aria-expanded", String(opening));
        });
        popup.append(skip);
        notice.append(trigger, popup);
        productCell.append(notice);
      }

      const ingredientCell = el("td", undefined, { className: "grocery-ingredient" });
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

    const total = el("p", undefined, { className: "total" });
    total.append(
      el("span", "BD", { className: "total__currency" }),
      el("span", bd(groceryTotal(plan, state)), { className: "total__amount" }),
    );
    grocery.append(total);
    const details = [];
    if (plan.budget_bd !== null && plan.budget_bd !== undefined) {
      details.push(`Budget: BD ${bd(plan.budget_bd)}`);
    }
    if (removed.length > 0) {
      details.push(`Without ${removed.length} removed item${removed.length === 1 ? "" : "s"}`);
    }
    if (details.length) grocery.append(el("p", details.join(" · "), { className: "total__details" }));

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
    console.warn(`No price available for: ${plan.unpriced.join(", ")}`);
  }
  container.append(grocery);
}