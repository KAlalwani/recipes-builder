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
const exactPackDialog = document.getElementById("exact-pack-dialog");
const openExactPackDialogButton = document.getElementById("open-exact-pack-dialog");
const closeExactPackDialogButton = document.getElementById("close-exact-pack-dialog");
const viewButtons = [...document.querySelectorAll("#stock-views [data-view]")];
const suggestionsTitle = document.getElementById("suggestions-title");
const drawer = document.getElementById("ingredient-drawer");
const drawerBackdrop = document.getElementById("ingredient-drawer-backdrop");
const openDrawerButton = document.getElementById("open-ingredient-drawer");
const closeDrawerButton = document.getElementById("close-ingredient-drawer");
const detailDrawer = document.getElementById("stock-detail-drawer");
const detailBackdrop = document.getElementById("stock-detail-backdrop");
const detailTitle = document.getElementById("stock-detail-title");
const detailImage = document.getElementById("stock-detail-image");
const detailCategory = document.getElementById("stock-detail-category");
const detailSummary = document.getElementById("stock-detail-summary");
const detailForm = document.getElementById("stock-detail-form");
const detailPacksInput = document.getElementById("stock-detail-packs");
const detailPackSizeInput = document.getElementById("stock-detail-pack-size");
const detailPackUnitInput = document.getElementById("stock-detail-pack-unit");
const closeDetailsButton = document.getElementById("close-stock-details");
const deleteDetailsButton = document.getElementById("delete-stock-details");
const genericIngredientImage = document.getElementById("stock-detail-image").dataset.fallbackSrc;

let ingredients = [];
let byId = new Map();
let stockByIngredient = new Map(); // ingredient id -> stock items
let stockItems = [];
let currentView = "all";
let activeStockItem = null;
let detailTrigger = null;
const chips = new Map(); // ingredient id -> chip button

const unitLabel = (unit) => (unit === "pc" ? "pieces" : unit);
const statusForPacks = (packs) => packs <= 0
  ? { label: "Empty", className: "empty" }
  : packs <= 0.25
    ? { label: "Near empty", className: "near-empty" }
    : { label: "In stock", className: "in-stock" };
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

function updateDetailSummary() {
  const packs = detailPacksInput.value === "" ? NaN : Number(detailPacksInput.value);
  const packSize = detailPackSizeInput.value === "" ? NaN : Number(detailPackSizeInput.value);
  if (!Number.isFinite(packs) || packs < 0 || !Number.isFinite(packSize) || packSize <= 0) {
    detailSummary.textContent = "Enter valid pack amounts to preview the quantity left.";
    return;
  }
  const status = statusForPacks(packs);
  detailSummary.textContent = `${fmt(packs * packSize)} ${unitLabel(detailPackUnitInput.value)} left | ${status.label}`;
}

function openStockDetails(item, trigger) {
  activeStockItem = item;
  detailTrigger = trigger;
  detailTitle.textContent = item.ingredient_name;
  const ingredient = byId.get(item.ingredient);
  if (ingredient?.image_url) {
    detailImage.src = ingredient.image_url;
    detailImage.hidden = false;
  } else {
    detailImage.removeAttribute("src");
    detailImage.hidden = true;
  }
  detailCategory.textContent = "";
  detailPacksInput.value = fmt(item.packs);
  detailPackSizeInput.value = fmt(item.pack_size);
  detailPackUnitInput.value = item.pack_unit;
  updateDetailSummary();
  detailBackdrop.hidden = false;
  detailDrawer.hidden = false;
  closeDetailsButton.focus();
}

function closeStockDetails(restoreFocus = true) {
  detailDrawer.hidden = true;
  detailBackdrop.hidden = true;
  const trigger = detailTrigger;
  detailTrigger = null;
  activeStockItem = null;
  if (restoreFocus && trigger?.isConnected) trigger.focus();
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
      const chip = el("button", undefined, { type: "button", className: "chip stock-chip" });
      if (ingredient.image_url) {
        chip.append(el("img", undefined, {
          src: ingredient.image_url,
          alt: "",
          className: "stock-chip__image",
          loading: "lazy",
        }));
      } else {
        chip.append(el("img", undefined, {
          src: genericIngredientImage,
          alt: "",
          className: "stock-chip__image stock-chip__image--fallback",
          loading: "lazy",
        }));
      }
      chip.append(el("span", ingredient.name, { className: "stock-chip__name image-only-chip__label" }));
      chip.title = ingredient.name;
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
    chip.querySelector(".stock-chip__name").textContent = byId.get(id).name;
    chip.title = `${byId.get(id).name}${selected ? " (in stock)" : ""}`;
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
    const packsRemaining = Number(item.packs);
    const amountLeft = packsRemaining * Number(item.pack_size);
    const status = statusForPacks(packsRemaining);
    const stockStatus = el("span", status.label, { className: `stock-status ${status.className} stock-card__status` });
    const ingredient = byId.get(item.ingredient);
    const card = el("button", undefined, {
      type: "button", className: "stock-card", ariaLabel: `View and edit ${item.ingredient_name} stock details`,
    });
    card.setAttribute("aria-haspopup", "dialog");
    card.addEventListener("click", () => openStockDetails(item, card));
    card.append(ingredient?.image_url
      ? el("img", undefined, {
        src: ingredient.image_url,
        alt: "",
        className: "stock-card__image",
        loading: "lazy",
      })
      : el("span", undefined, { className: "stock-card__image-placeholder", ariaHidden: "true" }));
    card.append(el("span", item.ingredient_name, { className: "stock-card__name" }));
    card.append(el("span", `${fmt(amountLeft)} ${unitLabel(item.pack_unit)} left`, { className: "stock-card__amount" }));
    card.append(stockStatus);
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
closeDetailsButton.addEventListener("click", () => closeStockDetails());
detailBackdrop.addEventListener("click", () => closeStockDetails());
detailForm.addEventListener("input", updateDetailSummary);
detailForm.addEventListener("submit", (event) => {
  event.preventDefault();
  if (!activeStockItem) return;
  const item = activeStockItem;
  run(async () => {
    await updateStockItem(item.id, {
      packs: detailPacksInput.value,
      pack_size: detailPackSizeInput.value,
      pack_unit: detailPackUnitInput.value,
    });
    showStatus("Saved.");
    closeStockDetails();
  });
});
deleteDetailsButton.addEventListener("click", () => {
  if (!activeStockItem || !confirm(`Remove ${activeStockItem.ingredient_name} from your stock?`)) return;
  const item = activeStockItem;
  run(async () => {
    await deleteStockItem(item.id);
    showStatus("Removed.");
    closeStockDetails(false);
  });
});
document.addEventListener("keydown", (event) => {
  if (exactPackDialog.open) return;
  if (event.key === "Escape") {
    if (!detailDrawer.hidden) closeStockDetails();
    else if (!drawer.hidden) closeDrawer();
  } else if (event.key === "Tab" && !detailDrawer.hidden) {
    const focusable = [...detailDrawer.querySelectorAll("button:not(:disabled), input:not(:disabled), select:not(:disabled)")];
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  }
});
searchEl.addEventListener("input", applySearch);

// Custom pack: pick an ingredient by name and enter the exact pack.
openExactPackDialogButton.addEventListener("click", () => exactPackDialog.showModal());
closeExactPackDialogButton.addEventListener("click", () => exactPackDialog.close());
exactPackDialog.addEventListener("click", (event) => {
  if (event.target === exactPackDialog) exactPackDialog.close();
});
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
    exactPackDialog.close();
    showStatus("Added.");
  });
});

init();
