import { getRecipes, getDietTags, getIngredients, getMyPreferences } from "./api.js?v=4";
import { starIcon } from "./stars.js?v=1";

const PAGE_SIZE = 24;
const form = document.getElementById("filters");
const searchForm = document.getElementById("search");
const searchInput = searchForm.elements.search;
const statusEl = document.getElementById("status");
const listEl = document.getElementById("recipe-list");
const moreButton = document.getElementById("show-more");
const excludedBox = document.getElementById("excluded-chips");
const loggedIn = form.dataset.auth === "true";
let recipes = [];
let shown = 0;
let requestCounter = 0; // ignore responses that arrive out of order
let ingredients = [];
let excludedIds = [];
let dietTagsByName = new Map();

// Build DOM with textContent (never innerHTML).
const el = (tag, text, props = {}) => {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    return Object.assign(node, props);
};
const capitalize = (s) => s.charAt(0).toUpperCase() + s.slice(1);

function showStatus(message, isError = false) {
    statusEl.textContent = message;
    statusEl.classList.toggle("error", isError);
}

function renderExcluded() {
    excludedBox.replaceChildren();
    if (excludedIds.length === 0) {
        excludedBox.append(el("span", "None"));
        return;
    }
    for (const id of excludedIds) {
        const ingredient = ingredients.find((item) => item.id === id);
        const remove = el("button", `${ingredient ? ingredient.name : id} \u00d7`, {
            type: "button", className: "chip",
        });
        remove.addEventListener("click", () => {
            excludedIds = excludedIds.filter((excludedId) => excludedId !== id);
            renderExcluded();
            load();
        });
        excludedBox.append(remove, " ");
    }
}

function card(recipe) {
    const link = el("a", undefined, {
        href: `/recipes/${recipe.id}/`,
        className: recipe.image_url ? "card card--with-image" : "card",
    });
    if (recipe.image_url) {
        link.append(el("img", undefined, { src: recipe.image_url, alt: "", loading: "lazy" }));
    }
    const content = el("div", undefined, { className: "card__content" });
    content.append(el("h3", recipe.title));
    const calories = recipe.calories_per_serving ? ` · ~${recipe.calories_per_serving} kcal` : "";
    content.append(el(
        "p",
        `${capitalize(recipe.meal_type)} · ${recipe.prep_time_min} min · ${recipe.servings} servings${calories}`,
        { className: "meta" },
    ));
    if (recipe.review_count > 0) {
        const rating = el("p", undefined, { className: "rating" });
        rating.append(starIcon("star-icon--single"), ` ${recipe.avg_rating} (${recipe.review_count})`);
        content.append(rating);
    }
    if (recipe.diet_tags.length > 0) {
        const tagList = el("div", undefined, { className: "card__tags" });
        for (const name of recipe.diet_tags) {
            const tag = dietTagsByName.get(name);
            const chip = el("span", undefined, { className: "diet-tag" });
            if (tag?.image_url) {
                chip.append(el("img", undefined, { src: tag.image_url, alt: "", loading: "lazy" }));
            }
            chip.append(el("span", name));
            tagList.append(chip);
        }
        content.append(tagList);
    }
    link.append(content);
    return link;
}

function showMore() {
for (const recipe of recipes.filter((recipe) => recipe.image_url)) {
    listEl.append(card(recipe));
}    shown = Math.min(shown + PAGE_SIZE, recipes.length);
    moreButton.hidden = shown >= recipes.length;
}

async function load() {
    const myRequest = ++requestCounter;
    const f = form.elements;
    const diets = [...form.querySelectorAll('input[name="diet"]:checked')].map((i) => i.value);
    showStatus("Loading...");
    try {
        const result = await getRecipes({
            search: searchInput.value.trim(),
            exclude_ingredient_ids: excludedIds,
            meal_type: f.meal_type.value,
            max_time: f.max_time.value,
            max_calories: f.max_calories.value,
            sort: f.sort.value,
            diet: diets,
        });
        if (myRequest !== requestCounter) return;
        recipes = result;
        shown = 0;
        listEl.replaceChildren();
        showMore();
        showStatus(recipes.length ? `${recipes.length} recipes` : "No recipes match these filters.");
    } catch (error) {
        if (myRequest === requestCounter) showStatus(error.message, true);
    }
}

async function init() {
    try {
        const [tags, allIngredients, prefs] = await Promise.all([
            getDietTags(),
            getIngredients(),
            loggedIn ? getMyPreferences() : Promise.resolve(null),
        ]);
        ingredients = allIngredients;
        dietTagsByName = new Map(tags.map((tag) => [tag.name, tag]));
        const container = document.getElementById("diet-options");
        for (const tag of tags) {
            const input = el("input", undefined, { type: "checkbox", name: "diet", value: tag.name });
            const label = el("label");
            label.append(input);
            if (tag.image_url) {
                label.append(el("img", undefined, {
                    src: tag.image_url,
                    alt: "",
                    className: "diet-option-image",
                    loading: "lazy",
                }));
            }
            label.append(el("span", tag.name));
            container.append(label);
        }
        const ingredientList = document.getElementById("ingredient-list");
        for (const ingredient of ingredients) {
            ingredientList.append(el("option", undefined, { value: ingredient.name }));
        }
        excludedIds = prefs?.excluded_ingredients ?? [];
        renderExcluded();
    } catch (error) {
        showStatus(error.message, true);
    }
    load();
}

document.getElementById("add-excluded").addEventListener("click", () => {
    const input = form.elements.excluded_input;
    const match = ingredients.find((ingredient) =>
        ingredient.name.toLowerCase() === input.value.trim().toLowerCase());
    if (!match) {
        showStatus("Pick an ingredient from the list.", true);
        return;
    }
    if (!excludedIds.includes(match.id)) excludedIds.push(match.id);
    input.value = "";
    showStatus("");
    renderExcluded();
    load();
});

let typingTimer;
for (const name of ["max_time", "max_calories"]) {
    form.elements[name].addEventListener("input", () => {
        clearTimeout(typingTimer);
        typingTimer = setTimeout(load, 300);
    });
}
searchInput.addEventListener("input", () => {
    clearTimeout(typingTimer);
    typingTimer = setTimeout(load, 300);
});
searchForm.addEventListener("submit", (event) => {
    event.preventDefault();
    clearTimeout(typingTimer);
    load();
});
form.addEventListener("change", load);
form.addEventListener("submit", (event) => event.preventDefault());
moreButton.addEventListener("click", showMore);

init();
