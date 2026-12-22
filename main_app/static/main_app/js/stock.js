import { getIngredients, getStock, addStockItem, updateStockItem, deleteStockItem } from "./api.js";
import { el, fmt } from "./dom.js";

// Same codes as categories.py, in display order.
const CATEGORY_LABELS = [
  ["spice", "Spices & seasonings"], ["herb", "Herbs"], ["vegetable", "Vegetables"], ["fruit", "Fruits"],
  ["meat", "Meat & poultry"], ["seafood", "Seafood"], ["dairy", "Dairy & eggs"],
  ["grain", "Grains, rice & pasta"], ["legume", "Legumes"], ["oil", "Oils & fats"],
  ["baking", "Baking & sweeteners"], ["nuts", "Nuts & seeds"], ["condiment", "Sauces & condiments"],
  ["bakery", "Bread & bakery"], ["pantry", "Other pantry"],
];
const LABELS = Object.fromEntries(CATEGORY_LABELS);

// Size of one pack added by a quick tap (editable afterwards), by category and unit.
const DEFAULT_PACK = {
  spice: { g: 100 }, herb: { g: 100 }, vegetable: { g: 1000 }, fruit: { g: 1000, pc: 1 },
  meat: { g: 1000 }, seafood: { g: 500 }, dairy: { g: 500, ml: 1000, pc: 12 }, grain: { g: 1000 },
  legume: { g: 500 }, oil: { ml: 500 }, baking: { g: 1000, ml: 250 }, nuts: { g: 250 },
  condiment: { g: 400, ml: 250 }, bakery: { pc: 1 }, pantry: { g: 500, ml: 500, pc: 1 },
};
const FALLBACK_PACK = { g: 500, ml: 500, pc: 1 };
const STOCK_UNITS = ["g", "ml", "pc"];

const statusEl = document.getElementById("status");
const browserEl = document.getElementById("browser");
const searchEl = document.getElementById("stock-search");
const tableEl = document.getElementById("stock-table");
const bodyEl = document.getElementById("stock-body");
const emptyEl = document.getElementById("empty-message");
const form = document.getElementById("stock-form");

let ingredients = [];
let byId = new Map();
let stockByIngredient = new Map(); // ingredient id -> stock items
const chips = new Map(); // ingredient id -> chip button

const unitLabel = (unit) => (unit === "pc" ? "pieces" : unit);
const findIngredient = (name) => ingredients.find((i) => i.name.toLowerCase() === name.trim().toLowerCase());

function showStatus(message, isError = false) {
  statusEl.textContent = message;
  statusEl.className = isError ? "error" : "";
}

function quickPack(ingredient) {
  const unit = STOCK_UNITS.includes(ingredient.base_unit) ? ingredient.base_unit : "g";
  const size = (DEFAULT_PACK[ingredient.category] ?? {})[unit] ?? FALLBACK_PACK[unit];
  return { ingredient: ingredient.id, packs: "1", pack_size: String(size), pack_unit: unit };
}

// Run an action, refresh everything, show any error.
async function run(action) {
  try {
    await action();
    await refresh();
  } catch (error) {
    showStatus(error.message, true);
  }
}

async function toggle(ingredient) {
  const items = stockByIngredient.get(ingredient.id);
  if (items && items.some((item) => Number(item.packs) > 0)) {
    if (!confirm(`Remove ${ingredient.name} from your stock?`)) return;
    await run(async () => {
      for (const item of items) await deleteStockItem(item.id);
      showStatus(`Removed ${ingredient.name}.`);
    });
  } else if (items && items.length > 0) {
    await run(async () => {
      await updateStockItem(items[0].id, { packs: "1" });
      showStatus(`Restocked ${ingredient.name} (1 pack).`);
    });
  } else {
    const pack = quickPack(ingredient);
    await run(async () => {
      await addStockItem(pack);
      showStatus(`Added ${ingredient.name} (1 pack of ${pack.pack_size} ${unitLabel(pack.pack_unit)}). ` +
                 "Change the pack size below if yours is different.");
    });
  }
}

function buildBrowser() {
  browserEl.replaceChildren();
  chips.clear();
  const groups = new Map();
  for (const ingredient of ingredients) {
    const key = LABELS[ingredient.category] ? ingredient.category : "other";
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(ingredient);
  }
  const order = [...CATEGORY_LABELS.map(([code]) => code), "other"];
  for (const key of order) {
    const items = groups.get(key);
    if (!items) continue;
    const details = el("details", undefined, { className: "group" });
    details.append(el("summary", `${LABELS[key] ?? "Other"} (${items.length})`));
    const chipBox = el("div", undefined, { className: "chips" });
    for (const ingredient of items) {
      const chip = el("button", ingredient.name, { type: "button", className: "chip" });
      chip.dataset.name = ingredient.name.toLowerCase();
      chip.setAttribute("aria-pressed", "false");
      chip.addEventListener("click", () => toggle(ingredient));
      chips.set(ingredient.id, chip);
      chipBox.append(chip);
    }
    details.append(chipBox);
    browserEl.append(details);
  }
}

function updateChips() {
  for (const [id, chip] of chips) {
    const selected = (stockByIngredient.get(id) ?? []).some((item) => Number(item.packs) > 0);
    chip.classList.toggle("selected", selected);
    chip.setAttribute("aria-pressed", String(selected));
    chip.textContent = (selected ? "\u2713 " : "") + byId.get(id).name;
  }
}

function applySearch() {
  const query = searchEl.value.trim().toLowerCase();
  for (const details of browserEl.querySelectorAll("details.group")) {
    let visible = 0;
    for (const chip of details.querySelectorAll(".chip")) {
      const match = !query || chip.dataset.name.includes(query);
      chip.hidden = !match;
      if (match) visible += 1;
    }
    details.hidden = visible === 0;
    details.open = query !== "" && visible > 0;
  }
}

function renderTable(items) {
  bodyEl.replaceChildren();
  tableEl.hidden = items.length === 0;
  emptyEl.hidden = items.length > 0;
  for (const item of items) {
    const packsInput = el("input", undefined, { type: "number", min: "0", step: "0.01", value: fmt(item.packs) });
    const sizeInput = el("input", undefined, { type: "number", min: "0.01", step: "0.01", value: fmt(item.pack_size) });
    const save = el("button", "Save", { type: "button" });
    const remove = el("button", "Delete", { type: "button" });
    const packsRemaining = Number(item.packs);
    const amountLeft = packsRemaining * Number(item.pack_size);
    const stockStatus = packsRemaining <= 0
      ? el("strong", "Empty", { className: "stock-status empty" })
      : packsRemaining <= 0.25
        ? el("strong", "Near empty", { className: "stock-status near-empty" })
        : el("span", "In stock", { className: "stock-status in-stock" });
    save.addEventListener("click", () => run(async () => {
      await updateStockItem(item.id, { packs: packsInput.value, pack_size: sizeInput.value });
      showStatus("Saved.");
    }));
    remove.addEventListener("click", () => run(async () => {
      if (!confirm(`Remove ${item.ingredient_name} from your stock?`)) return;
      await deleteStockItem(item.id);
      showStatus("Removed.");
    }));

    const ingredient = byId.get(item.ingredient);
    const nameCell = el("td", item.ingredient_name);
    if (ingredient && LABELS[ingredient.category]) {
      nameCell.append(el("br"), el("small", LABELS[ingredient.category]));
    }
    const packsCell = el("td"); packsCell.append(packsInput);
    const sizeCell = el("td"); sizeCell.append(sizeInput, ` ${unitLabel(item.pack_unit)}`);
    const statusCell = el("td"); statusCell.append(stockStatus);
    const actionsCell = el("td"); actionsCell.append(save, " ", remove);

    const row = el("tr");
    row.append(nameCell, packsCell, sizeCell,
      el("td", `${fmt(amountLeft)} ${unitLabel(item.pack_unit)}`),
      statusCell, actionsCell);
    bodyEl.append(row);
  }
}

async function refresh() {
  const items = await getStock();
  stockByIngredient = new Map();
  for (const item of items) {
    if (!stockByIngredient.has(item.ingredient)) stockByIngredient.set(item.ingredient, []);
    stockByIngredient.get(item.ingredient).push(item);
  }
  updateChips();
  renderTable(items);
}

async function init() {
  try {
    ingredients = await getIngredients();
    byId = new Map(ingredients.map((i) => [i.id, i]));
    const list = document.getElementById("ingredient-list");
    for (const i of ingredients) list.append(el("option", undefined, { value: i.name }));
    buildBrowser();
    await refresh();
  } catch (error) {
    showStatus(error.message, true);
  }
}

searchEl.addEventListener("input", applySearch);

// Custom pack: pick an ingredient by name and enter the exact pack.
form.elements.ingredient.addEventListener("input", () => {
  const match = findIngredient(form.elements.ingredient.value);
  const unitSelect = form.elements.pack_unit;
  if (match && [...unitSelect.options].some((o) => o.value === match.base_unit)) unitSelect.value = match.base_unit;
});
form.addEventListener("submit", (event) => {
  event.preventDefault();
  const match = findIngredient(form.elements.ingredient.value);
  if (!match) {
    showStatus("Pick an ingredient from the list.", true);
    return;
  }
  run(async () => {
    await addStockItem({
      ingredient: match.id,
      packs: form.elements.packs.value,
      pack_size: form.elements.pack_size.value,
      pack_unit: form.elements.pack_unit.value,
    });
    form.reset();
    showStatus("Added.");
  });
});

init();
