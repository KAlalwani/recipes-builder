import { getRecipe, getReviews, saveReview, deleteReview } from "./api.js?v=2";
import { starIcon, starPicker, starRating } from "./stars.js?v=2";

const root = document.getElementById("recipe");
const statusEl = document.getElementById("status");
const loggedIn = root.dataset.auth === "true";
const recipeId = Number(root.dataset.id);

// Build DOM with textContent (never innerHTML).
const el = (tag, text, props = {}) => {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    return Object.assign(node, props);
};
const capitalize = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const fmt = (n) => String(Number(Number(n).toFixed(2)));

function ingredientAmount(item, factor) {
    const quantity = fmt(item.quantity * factor);
    const unit = item.unit === "pc" ? "" : ` ${item.unit}`;
    return `${quantity}${unit}`;
}

function render(recipe) {
    document.title = recipe.title;
    root.replaceChildren();

    const layout = el("div", undefined, { className: "recipe-layout" });
    const sidebar = el("aside", undefined, { className: "recipe-sidebar" });
    const content = el("div", undefined, { className: "recipe-content" });
    root.append(layout);
    layout.append(sidebar, content);

    content.append(el("h1", recipe.title));
    const print = el("button", "Print recipe", { type: "button", className: "no-print" });
    print.addEventListener("click", () => window.print());
    content.append(print);
    if (recipe.image_url) {
        sidebar.append(el("img", undefined, { src: recipe.image_url, alt: recipe.title, className: "photo" }));
    }

    const info = el("section", undefined, { className: "recipe-info-card" });
    info.append(el("p", `${capitalize(recipe.meal_type)} · ${recipe.prep_time_min} min`, { className: "meta" }));
    sidebar.append(info);

    const nutrition = recipe.nutrition || {};
    const nutritionFacts = [];
    if (recipe.calories_per_serving !== null && recipe.calories_per_serving !== undefined) {
        nutritionFacts.push(["Calories", `${fmt(recipe.calories_per_serving)} kcal`]);
    }
    const nutritionFields = [
        ["Total Fat", nutrition.total_fat_g, "g"],
        ["Saturated Fat", nutrition.saturated_fat_g, "g"],
        ["Trans Fat", nutrition.trans_fat_g, "g"],
        ["Cholesterol", nutrition.cholesterol_mg, "mg"],
        ["Sodium", nutrition.sodium_mg, "mg"],
        ["Total Carbohydrates", nutrition.total_carbohydrates_g, "g"],
        ["Dietary Fiber", nutrition.dietary_fiber_g, "g"],
        ["Total Sugars", nutrition.total_sugars_g, "g"],
        ["Added Sugars", nutrition.added_sugars_g, "g"],
        ["Protein", nutrition.protein_g, "g"],
    ];
    for (const [label, value, unit] of nutritionFields) {
        if (value !== null && value !== undefined) nutritionFacts.push([label, `${fmt(value)} ${unit}`]);
    }
    if (nutritionFacts.length > 0) {
        const card = el("section", undefined, { className: "recipe-info-card" });
        card.append(el("h2", "Nutrition per serving"));
        const facts = el("dl", undefined, { className: "nutrition-list" });
        for (const [label, value] of nutritionFacts) facts.append(el("dt", label), el("dd", value));
        card.append(facts);
        sidebar.append(card);
    }

    const dietTags = recipe.diet_tag_details ?? recipe.diet_tags.map((name) => ({ name }));
    const requiredTools = recipe.required_tool_details ?? recipe.required_tools.map((name) => ({ name }));
    if (dietTags.length > 0 || requiredTools.length > 0) {
        const tags = el("section", undefined, { className: "recipe-info-card" });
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

    const servingsCard = el("section", undefined, { className: "recipe-info-card" });
    const servingsLabel = el("label", "Servings: ");
    const servingsInput = el("input", undefined, {
        id: "servings-input", type: "number", min: "1", value: recipe.servings,
    });
    servingsLabel.className = "servings-control";
    servingsLabel.append(servingsInput);
    servingsCard.append(servingsLabel);
    sidebar.append(servingsCard);

    const ingredientHeading = el("div", undefined, { className: "ingredient-heading" });
    ingredientHeading.append(el("h2", "Ingredients"));
    const toggleIngredients = el("button", "Expand ingredients", {
        type: "button", className: "ingredient-toggle", "aria-expanded": "false",
    });
    ingredientHeading.append(toggleIngredients);
    content.append(ingredientHeading);

    const list = el("div", undefined, { className: "ingredient-grid", role: "list", "aria-label": "Ingredients" });
    toggleIngredients.setAttribute("aria-controls", `ingredient-cards-${recipeId}`);
    list.id = `ingredient-cards-${recipeId}`;
    content.append(list);
    toggleIngredients.addEventListener("click", () => {
        const expanded = list.classList.toggle("expanded");
        toggleIngredients.textContent = expanded ? "Collapse ingredients" : "Expand ingredients";
        toggleIngredients.setAttribute("aria-expanded", String(expanded));
    });
    const renderIngredients = () => {
        const wanted = Number(servingsInput.value);
        const factor = wanted > 0 ? wanted / recipe.servings : 1;
        list.replaceChildren(...recipe.ingredients.map((item) => {
            const card = el("article", undefined, { className: "ingredient-card", role: "listitem" });
            if (item.ingredient_image_url) {
                card.append(el("img", undefined, {
                    src: item.ingredient_image_url,
                    alt: "",
                    className: "ingredient-card__image",
                    loading: "lazy",
                }));
            }
            card.append(
                el("strong", `${item.ingredient_name}${item.preparation ? ` (${item.preparation})` : ""}`, {
                    className: "ingredient-name",
                }),
                el("span", ingredientAmount(item, factor), { className: "ingredient-amount" }),
            );
            return card;
        }));
    };
    servingsInput.addEventListener("input", renderIngredients);
    renderIngredients();

    content.append(el("h2", `${recipe.steps.length} step${recipe.steps.length === 1 ? "" : "s"}`));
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

        if (reviews.length === 0) {
            section.append(el("p", "No ratings yet."));
        } else {
            const average = reviews.reduce((sum, r) => sum + r.stars, 0) / reviews.length;
            const summary = el("p");
            summary.append(
                starIcon("star-icon--single"),
                ` ${average.toFixed(1)} from ${reviews.length} rating${reviews.length === 1 ? "" : "s"}`,
            );
            section.append(summary);
        }

        const mine = reviews.find((r) => r.mine);
        if (loggedIn) {
            section.append(reviewForm(mine));
        } else {
            const prompt = el("p", "Log in to rate this recipe. ");
            prompt.append(el("a", "Log in", { href: "/auth/login/" }));
            section.append(prompt);
        }

        for (const review of reviews) {
            const item = el("div", undefined, { className: "review" });
            item.append(starRating(review.stars),
                        ` ${review.username}${review.mine ? " (you)" : ""} · ${new Date(review.updated_at).toLocaleDateString()}`);
            if (review.comment) item.append(el("p", review.comment));
            section.append(item);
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
    form.append(ratingInput, comment, save);
    form.append(el("small", "Your ratings affect your meal plans: 4-5 stars make a recipe show up more often, 1-2 stars less often."));
    if (mine) {
        const remove = el("button", "Delete my rating", { type: "button" });
        remove.addEventListener("click", async () => {
            try { await deleteReview(mine.id); await loadReviews(); } catch (error) { statusEl.textContent = error.message; statusEl.className = "error"; }
        });
        form.append(remove);
    }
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
