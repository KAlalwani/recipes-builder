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
// Fresh produce, herbs, meat, seafood, and dairy are shown in the fridge; other categories go in cabinets.
const FRIDGE_CATEGORIES = new Set(["herb", "vegetable", "fruit", "meat", "seafood", "dairy"]);
const VIEW_LABELS = { all: "Everything", fridge: "Fridge", cabinets: "Cabinets" };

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
const cardsEl = document.getElementById("stock-cards");
const emptyEl = document.getElementById("empty-message");
const form = document.getElementById("stock-form");
const viewButtons = [...document.querySelectorAll("#stock-views [data-view]")];
const suggestionsTitle = document.getElementById("suggestions-title");
const drawer = document.getElementById("ingredient-drawer");
const drawerBackdrop = document.getElementById("ingredient-drawer-backdrop");
const openDrawerButton = document.getElementById("open-ingredient-drawer");
const closeDrawerButton = document.getElementById("close-ingredient-drawer");

let ingredients = [];
let byId = new Map();
let stockByIngredient = new Map(); // ingredient id -> stock items
let stockItems = [];
let currentView = "all";
const chips = new Map(); // ingredient id -> chip button

const unitLabel = (unit) => (unit === "pc" ? "pieces" : unit);
const findIngredient = (name) => ingredients.find((i) => i.name.toLowerCase() === name.trim().toLowerCase());
const inCurrentView = (ingredient) => currentView === "all"
  || (currentView === "fridge"
    ? FRIDGE_CATEGORIES.has(ingredient?.category)
    : !FRIDGE_CATEGORIES.has(ingredient?.category));

function setView(view) {
  currentView = view;
  for (const button of viewButtons) {
    button.setAttribute("aria-pressed", String(button.dataset.view === view));
  }
  suggestionsTitle.textContent = `${VIEW_LABELS[view]} ingredients`;
  buildBrowser();
  updateChips();
  renderCards(stockItems);
}

function openDrawer() {
  drawer.hidden = false;
  drawerBackdrop.hidden = false;
  openDrawerButton.setAttribute("aria-expanded", "true");
  closeDrawerButton.focus();
}

function closeDrawer() {
  drawer.hidden = true;
  drawerBackdrop.hidden = true;
  openDrawerButton.setAttribute("aria-expanded", "false");
  openDrawerButton.focus();
}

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
  suggestionsTitle.textContent = currentView === "all"
    ? "All suggested ingredients"
    : `${VIEW_LABELS[currentView]} ingredients`;
  const groups = new Map();
  for (const ingredient of ingredients.filter(inCurrentView)) {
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
  applySearch();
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

function renderCards(items) {
  const visibleItems = items.filter((item) => inCurrentView(byId.get(item.ingredient)));
  cardsEl.replaceChildren();
  cardsEl.hidden = visibleItems.length === 0;
  emptyEl.hidden = visibleItems.length > 0;
  if (visibleItems.length === 0) {
    emptyEl.textContent = items.length === 0
      ? "Nothing here yet. Open Suggested ingredients to add some."
      : `No ${VIEW_LABELS[currentView].toLowerCase()} ingredients in your stock yet.`;
  }

  for (const item of visibleItems) {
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
    const card = el("article", undefined, { className: "stock-card" });
    const heading = el("div");
    heading.append(el("h3", item.ingredient_name));
    if (ingredient && LABELS[ingredient.category]) {
      heading.append(el("span", LABELS[ingredient.category], { className: "stock-card__category" }));
    }
    const fields = el("div", undefined, { className: "stock-card__fields" });
    const packsLabel = el("label", "Packs left");
    packsLabel.append(packsInput);
    const sizeLabel = el("label", `Pack size (${unitLabel(item.pack_unit)})`);
    sizeLabel.append(sizeInput);
    fields.append(packsLabel, sizeLabel);

    const actions = el("div", undefined, { className: "stock-card__actions" });
    actions.append(save, remove);
    const statusLine = el("p", undefined, { className: "stock-status-line" });
    statusLine.append(stockStatus);
    card.append(
      heading,
      fields,
      el("p", `Amount left: ${fmt(amountLeft)} ${unitLabel(item.pack_unit)}`),
      statusLine,
      actions,
    );
    cardsEl.append(card);
  }
}

async function refresh() {
  stockItems = await getStock();
  stockByIngredient = new Map();
  for (const item of stockItems) {
    if (!stockByIngredient.has(item.ingredient)) stockByIngredient.set(item.ingredient, []);
    stockByIngredient.get(item.ingredient).push(item);
  }
  updateChips();
  renderCards(stockItems);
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

viewButtons.forEach((button) => {
  button.addEventListener("click", () => setView(button.dataset.view));
});
openDrawerButton.addEventListener("click", openDrawer);
closeDrawerButton.addEventListener("click", closeDrawer);
drawerBackdrop.addEventListener("click", closeDrawer);
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !drawer.hidden) closeDrawer();
});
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
    if (!inCurrentView(match)) {
      setView(FRIDGE_CATEGORIES.has(match.category) ? "fridge" : "cabinets");
    }
    form.reset();
    showStatus("Added.");
  });
});

init();
