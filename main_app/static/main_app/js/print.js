// Printing: a recipe sheet for every recipe in a plan, and print modes that show only part of the page.
import { getRecipe } from "./api.js?v=3";
import { el, fmt } from "./dom.js?v=3";

export async function renderRecipeSheets(plan, servings, container) {
  const ids = [...new Set(plan.days.flatMap((d) => d.meals.filter((m) => m.recipe).map((m) => m.recipe.id)))];
  const recipes = await Promise.all(ids.map((id) => getRecipe(id)));
  container.replaceChildren();
  for (const recipe of recipes) {
    const sheet = el("article", undefined, { className: "sheet" });
    sheet.append(el("h2", recipe.title));
    const factor = servings / recipe.servings;
    sheet.append(el("p", `For ${servings} serving(s) · ${recipe.prep_time_min} min`, { className: "meta" }));
    sheet.append(el("h3", "Ingredients"));
    const list = el("ul");
    for (const item of recipe.ingredients) {
      const unit = item.unit === "pc" ? "" : ` ${item.unit}`;
      const name = `${item.ingredient_name}${item.preparation ? ` (${item.preparation})` : ""}`;
      list.append(el("li", `${fmt(item.quantity * factor)}${unit} ${name}`));
    }
    sheet.append(list, el("h3", "Steps"));
    const steps = el("ol");
    for (const step of recipe.steps) steps.append(el("li", step.text));
    sheet.append(steps);
    container.append(sheet);
  }
}

// mode: "list" prints only the grocery list, "recipes" prints only the recipe sheets.
export function printMode(mode) {
  const className = `print-${mode}`;
  document.body.classList.add(className);
  window.addEventListener("afterprint", () => document.body.classList.remove(className), { once: true });
  window.print();
}
