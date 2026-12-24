import { getRecipe, getReviews, saveReview, deleteReview } from "./api.js?v=2";
import { starIcon, starPicker, starRating } from "./stars.js?v=2";

const root = document.getElementById("recipe");
const statusEl = document.getElementById("status");
const loggedIn = root.dataset.auth === "true";
const recipeId = Number(root.dataset.id);
const genericIngredientImage = root.dataset.genericIngredientImage;

// Build DOM with textContent (never innerHTML).
const el = (tag, text, props = {}) => {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    return Object.assign(node, props);
};
const capitalize = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const fmt = (n) => String(Number(Number(n).toFixed(2)));

function icon(path) {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    svg.classList.add("control-icon");
    const shape = document.createElementNS("http://www.w3.org/2000/svg", "path");
    shape.setAttribute("d", path);
    shape.setAttribute("fill", "none");
    shape.setAttribute("stroke", "currentColor");
    shape.setAttribute("stroke-width", "2");
    shape.setAttribute("stroke-linecap", "round");
    shape.setAttribute("stroke-linejoin", "round");
    svg.append(shape);
    return svg;
}

function ingredientAmount(item, factor) {
    const quantity = fmt(item.quantity * factor);
    const unit = item.unit === "pc" ? "" : ` ${item.unit}`;
    return `${quantity}${unit}`;
}

function nutritionLabel(recipe, nutrientRows, servingCount) {
    const scaled = (value) => Number(value) * servingCount;
    const card = el("section", undefined, { className: "nutrition-label" });
    card.append(el("div", "Nutrition Facts", { className: "nutrition-label__title" }));
    const serving = el("div", undefined, { className: "nutrition-label__serving" });
    serving.append(
        el("span", "Serving size "),
        el("strong", `${fmt(servingCount)} serving${servingCount === 1 ? "" : "s"}`),
    );
    card.append(serving);
    card.append(el("div", `Amount for ${fmt(servingCount)} serving${servingCount === 1 ? "" : "s"}`, {
        className: "nutrition-label__amount",
    }));
    if (recipe.calories_per_serving !== null && recipe.calories_per_serving !== undefined) {
        const calories = el("div", undefined, { className: "nutrition-label__calories" });
        calories.append(
            el("strong", "Calories"),
            el("strong", fmt(scaled(recipe.calories_per_serving)), {
                className: "nutrition-label__calories-value",
            }),
        );
        card.append(calories);
    }
    card.append(el("div", "% Daily Value*", { className: "nutrition-label__dv-heading" }));
    const rows = el("div", undefined, { className: "nutrition-label__rows" });
    for (const [label, value, unit, dailyValue, indented] of nutrientRows) {
        if (value === null || value === undefined) continue;
        const amount = scaled(value);
        const row = el("div", undefined, {
            className: `nutrition-label__row${indented ? " nutrition-label__row--indented" : ""}`,
        });
        const name = el("span", undefined);
        name.append(el(indented ? "span" : "strong", label), ` ${fmt(amount)}${unit}`);
        row.append(name);
        if (dailyValue !== null) {
            row.append(el("strong", `${Math.round((amount / dailyValue) * 100)}%`));
        }
        rows.append(row);
    }
    card.append(rows);
    card.append(el("div", undefined, { className: "nutrition-label__heavy-rule" }));
    card.append(el("p",
        "* The % Daily Value tells you how much a nutrient in the selected serving quantity contributes to a daily diet. 2,000 calories a day is used for general nutrition advice.",
        { className: "nutrition-label__footnote" },
    ));
    return card;
}

function render(recipe) {
    document.title = recipe.title;
    root.replaceChildren();

    const layout = el("div", undefined, { className: "recipe-layout" });
    const sidebar = el("aside", undefined, { className: "recipe-sidebar" });
    const content = el("div", undefined, { className: "recipe-content" });
    root.append(layout);
    layout.append(sidebar, content);

    const titleRow = el("div", undefined, { className: "recipe-title-row" });
    titleRow.append(el("h1", recipe.title));
    content.append(titleRow);
    const print = el("button", undefined, {
        type: "button",
        className: "icon-control no-print",
        ariaLabel: "Print recipe",
        title: "Print recipe",
    });
    print.append(icon("M6 9V3h12v6M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2M6 14h12v7H6z"));
    print.addEventListener("click", () => window.print());
    if (recipe.image_url) {
        const photo = el("div", undefined, { className: "recipe-photo" });
        photo.append(el("img", undefined, {
            src: recipe.image_url,
            alt: recipe.title,
            className: "photo",
        }));
        sidebar.append(photo);
    }

    const info = el("section", undefined, { className: "recipe-info-card recipe-info-card--meta" });
    const mealMeta = el("p", `${capitalize(recipe.meal_type)} · ${recipe.prep_time_min} min`, { className: "meta" });
    info.append(mealMeta);
    sidebar.append(info);

    const nutrition = recipe.nutrition || {};
    const nutrientRows = [
        ["Total Fat", nutrition.total_fat_g, "g", 78, false],
        ["Saturated Fat", nutrition.saturated_fat_g, "g", 20, true],
        ["Trans Fat", nutrition.trans_fat_g, "g", null, true],
        ["Cholesterol", nutrition.cholesterol_mg, "mg", 300, false],
        ["Sodium", nutrition.sodium_mg, "mg", 2300, false],
        ["Total Carbohydrate", nutrition.total_carbohydrates_g, "g", 275, false],
        ["Dietary Fiber", nutrition.dietary_fiber_g, "g", 28, true],
        ["Total Sugars", nutrition.total_sugars_g, "g", null, true],
        ["Includes Added Sugars", nutrition.added_sugars_g, "g", 50, true],
        ["Protein", nutrition.protein_g, "g", 50, false],
    ];
    const hasNutrition = (
        recipe.calories_per_serving !== null && recipe.calories_per_serving !== undefined
    ) || nutrientRows.some((row) => row[1] !== null && row[1] !== undefined);
    let nutritionCard = null;
    if (hasNutrition) {
        nutritionCard = nutritionLabel(recipe, nutrientRows, recipe.servings);
        sidebar.append(nutritionCard);
    }

    const dietTags = recipe.diet_tag_details ?? recipe.diet_tags.map((name) => ({ name }));
    const requiredTools = recipe.required_tool_details ?? recipe.required_tools.map((name) => ({ name }));
    if (dietTags.length > 0 || requiredTools.length > 0) {
        const tags = el("section", undefined, { className: "recipe-info-card recipe-info-card--tags" });
        if (dietTags.length > 0) {
            tags.append(el("h2", "Tags"));
            const tagList = el("div", undefined, { className: "recipe-tag-list" });
            for (const tag of dietTags) {
                const chip = el("span", undefined, { className: "recipe-tag image-only-chip", title: tag.name });
                if (tag.image_url) chip.append(el("img", undefined, { src: tag.image_url, alt: "", loading: "lazy" }));
                chip.append(el("span", tag.name, { className: "image-only-chip__label" }));
                tagList.append(chip);
            }
            tags.append(tagList);
        }
        if (requiredTools.length > 0) {
            tags.append(el("h2", "Kitchen tools"));
            const toolList = el("div", undefined, { className: "recipe-tag-list" });
            for (const tool of requiredTools) {
                const chip = el("span", undefined, { className: "recipe-tag image-only-chip", title: tool.name });
                if (tool.image_url) chip.append(el("img", undefined, { src: tool.image_url, alt: "", loading: "lazy" }));
                chip.append(el("span", tool.name, { className: "image-only-chip__label" }));
                toolList.append(chip);
            }
            tags.append(toolList);
        }
        sidebar.append(tags);
    }

    const servingsLabel = el("label", "Servings: ");
    const servingsInput = el("input", undefined, {
        id: "servings-input", type: "number", min: "1", value: recipe.servings,
    });
    servingsLabel.className = "servings-control";
    servingsLabel.append(servingsInput);
    const contentControls = el("div", undefined, { className: "recipe-content-controls" });
    contentControls.append(print);
    titleRow.insertBefore(contentControls, titleRow.querySelector(".recipe-title-rating"));
    info.append(servingsLabel);

    const ingredientHeading = el("div", undefined, { className: "ingredient-heading" });
    ingredientHeading.append(el("h2", "Ingredients"));
    const toggleIngredients = el("button", undefined, {
        type: "button",
        className: "icon-control ingredient-toggle",
        "aria-expanded": "false",
        ariaLabel: "Expand ingredients",
        title: "Expand ingredients",
    });
    const toggleIcon = icon("M8 3H3v5M16 3h5v5M21 16v5h-5M3 16v5h5");
    toggleIngredients.append(toggleIcon);
    ingredientHeading.append(toggleIngredients);
    content.append(ingredientHeading);

    const list = el("div", undefined, { className: "ingredient-grid", role: "list", "aria-label": "Ingredients" });
    toggleIngredients.setAttribute("aria-controls", `ingredient-cards-${recipeId}`);
    list.id = `ingredient-cards-${recipeId}`;
    content.append(list);
    toggleIngredients.addEventListener("click", () => {
        const expanded = list.classList.toggle("expanded");
        toggleIngredients.setAttribute("aria-label", expanded ? "Collapse ingredients" : "Expand ingredients");
        toggleIngredients.title = expanded ? "Collapse ingredients" : "Expand ingredients";
        toggleIngredients.classList.toggle("is-expanded", expanded);
        toggleIngredients.setAttribute("aria-expanded", String(expanded));
    });
    const renderIngredients = () => {
        const wanted = Number(servingsInput.value);
        const factor = wanted > 0 ? wanted / recipe.servings : 1;
        list.replaceChildren(...recipe.ingredients.map((item) => {
            const card = el("article", undefined, { className: "ingredient-card", role: "listitem" });
            card.append(el("img", undefined, {
                src: item.ingredient_image_url || genericIngredientImage,
                alt: "",
                className: `ingredient-card__image${item.ingredient_image_url ? "" : " ingredient-card__image--fallback"}`,
                loading: "lazy",
            }));
            card.append(
                el("strong", `${item.ingredient_name}${item.preparation ? ` (${item.preparation})` : ""}`, {
                    className: "ingredient-name",
                }),
                el("span", ingredientAmount(item, factor), { className: "ingredient-amount" }),
            );
            return card;
        }));
    };
    servingsInput.addEventListener("input", () => {
        renderIngredients();
        if (hasNutrition && nutritionCard) {
            const wanted = Number(servingsInput.value);
            const servingCount = wanted > 0 ? wanted : recipe.servings;
            const updated = nutritionLabel(recipe, nutrientRows, servingCount);
            nutritionCard.replaceWith(updated);
            nutritionCard = updated;
        }
    });
    renderIngredients();

    if (recipe.steps.length === 0) {
        content.append(el("p", "No steps listed for this recipe."));
    } else {
        const steps = el("ol", undefined, { className: "recipe-steps" });
        for (const [index, step] of recipe.steps.entries()) {
            const item = el("li");
            item.append(
                el("span", String(index + 1), { className: "recipe-step-number", ariaHidden: "true" }),
                el("span", step.text),
            );
            steps.append(item);
        }
        content.append(steps);
    }

    sidebar.append(el("section", undefined, { id: "reviews", className: "no-print" }));
    loadReviews();
}

async function loadReviews() {
    const section = document.getElementById("reviews");
    try {
        const reviews = await getReviews({ recipe: recipeId });
        section.replaceChildren(el("h2", "Ratings and comments"));

        if (reviews.length > 0) {
            const average = reviews.reduce((sum, r) => sum + r.stars, 0) / reviews.length;
            const titleRating = root.querySelector(".recipe-title-row .recipe-title-rating")
                ?? el("span", undefined, { className: "recipe-title-rating" });
            titleRating.replaceChildren(starIcon("star-icon--single"), average.toFixed(1));
            root.querySelector(".recipe-title-row").append(titleRating);
        }

        const mine = reviews.find((r) => r.mine);
        if (loggedIn) {
            section.append(reviewForm(mine));
        } else {
            const prompt = el("p", "Log in to rate this recipe. ");
            prompt.append(el("a", "Log in", { href: "/auth/login/" }));
            section.append(prompt);
        }

        for (const review of reviews.filter((entry) => !entry.mine)) {
            const item = el("div", undefined, { className: "review" });
            item.append(starRating(review.stars),
                        ` ${review.username}${review.mine ? " (you)" : ""} · ${new Date(review.updated_at).toLocaleDateString()}`);
            if (review.comment) item.append(el("p", review.comment));
            section.append(item);
        }
        if (reviews.some((review) => review.comment)) {
            const showComments = el("button", "View comments", { type: "button", className: "comments-popup-button" });
            showComments.addEventListener("click", () => {
                const dialog = el("dialog", undefined, { className: "comments-dialog" });
                dialog.append(el("h2", "Comments"));
                for (const review of reviews.filter((entry) => entry.comment)) {
                    const item = el("article", undefined, { className: "review" });
                    item.append(
                        el("strong", review.username),
                        starRating(review.stars),
                        el("p", review.comment),
                    );
                    dialog.append(item);
                }
                const close = el("button", "Close", { type: "button" });
                close.addEventListener("click", () => dialog.close());
                dialog.append(close);
                dialog.addEventListener("click", (event) => {
                    if (event.target === dialog) dialog.close();
                });
                dialog.addEventListener("close", () => dialog.remove());
                section.append(dialog);
                dialog.showModal();
            });
            const actionRow = section.querySelector(".comment-delete-row, .review-actions");
            if (actionRow) actionRow.append(showComments);
            else section.append(showComments);
        }
    } catch (error) {
        section.replaceChildren(el("p", error.message, { className: "error" }));
    }
}

function reviewForm(mine) {
    const form = el("form", undefined, { id: "review-form" });
    form.append(el("strong", mine ? "Your rating" : "Rate this recipe"));
    const { picker, input } = starPicker(mine ? mine.stars : 5);
    const ratingInput = el("div", undefined, { className: "rating-input" });
    ratingInput.append(picker, input);
    const comment = el("textarea", undefined, { name: "comment", maxLength: 1000, placeholder: "Comment (optional)" });
    comment.value = mine ? mine.comment : "";
    const save = el("button", mine ? "Update rating" : "Save rating", { type: "submit" });
    const actions = el("div", undefined, { className: "review-actions" });
    actions.append(save);
    form.append(ratingInput);
    if (mine?.comment) {
        const existing = el("div", undefined, { className: "my-comment" });
        existing.append(el("p", mine.comment));
        comment.hidden = true;
        form.append(existing);
    }
    form.append(comment);
    if (!mine?.comment) form.append(actions);
    if (mine) {
        const remove = el("button", undefined, {
            type: "button",
            className: "icon-control review-delete",
            ariaLabel: "Delete my rating",
            title: "Delete my rating",
        });
        remove.append(icon("M3 6h18M8 6V3h8v3m-9 0 1 15h8l1-15M10 10v7M14 10v7"));
        remove.addEventListener("click", async () => {
            try { await deleteReview(mine.id); await loadReviews(); } catch (error) { statusEl.textContent = error.message; statusEl.className = "error"; }
        });
        if (!mine.comment) actions.append(remove);
        else {
            const deleteRow = el("div", undefined, { className: "comment-delete-row" });
            deleteRow.append(remove);
            form.append(deleteRow);
        }
    }
    const ratingHelp = el("span", undefined, { className: "rating-help", tabIndex: 0 });
    ratingHelp.append(
        el("span", "i", { className: "rating-help__icon", ariaHidden: "true" }),
        el("span",
            "Your ratings affect your meal plans: 4-5 stars make a recipe show up more often, 1-2 stars less often.",
            { className: "rating-help__text" }),
    );
    ratingHelp.setAttribute("aria-label",
        "Your ratings affect your meal plans: 4-5 stars make a recipe show up more often, 1-2 stars less often.");
    if (mine?.comment) {
        const deleteRow = form.querySelector(".comment-delete-row");
        deleteRow.append(ratingHelp);
    } else actions.append(ratingHelp);
    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        try {
            await saveReview({ recipe: recipeId, stars: Number(input.value), comment: comment.value.trim() });
            await loadReviews();
        } catch (error) {
            statusEl.textContent = error.message;
            statusEl.className = "error";
        }
    });
    return form;
}

async function init() {
    try {
        render(await getRecipe(recipeId));
    } catch (error) {
        statusEl.textContent = error.message;
        statusEl.className = "error";
    }
}

init();
