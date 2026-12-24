import math
import random
import re
from collections import Counter, defaultdict
from copy import deepcopy
from decimal import Decimal

from django.templatetags.static import static

from .models import Recipe, Review, StockItem, StoreProduct, UserPreference

# Approximation: 1 g ~ 1 ml (fine for water-like foods, rough for oils and spices).
ML_PER = {"ml": 1, "tsp": 5, "tbsp": 15, "cup": 240}

MEAL_ORDER = ["breakfast", "lunch", "dinner", "snack", "dessert"]
DEFAULT_MEALS = ["breakfast", "lunch", "dinner"]
SWAPPABLE = {"lunch": "dinner", "dinner": "lunch"}  # a lunch recipe can fill a dinner slot and vice versa

# How a user's star rating changes how often a recipe is picked (unrated = 1.0).
STAR_WEIGHTS = {1: 0.1, 2: 0.4, 3: 1.0, 4: 2.0, 5: 3.0}

# Words that mark ingredients people can usually substitute for each other.
SUBSTITUTE_WORDS = {
    "oil", "rice", "lentils", "beans", "chickpeas", "chicken", "beef", "lamb", "cheese", "yogurt",
    "milk", "sugar", "flour", "vinegar", "butter", "noodles", "fillet", "bread",
}


def _image_url(path):
    if not path:
        return ""
    if path.startswith(("/", "//")) or "://" in path:
        return path
    return static(path)


def convert(qty, from_unit, to_unit):
    """Convert between g / ml / tsp / tbsp / cup. 'pc' converts only to 'pc'.
    Returns None when the conversion is impossible."""
    if from_unit == to_unit:
        return qty
    if from_unit == "pc" or to_unit == "pc":
        return None
    base = qty if from_unit == "g" else qty * ML_PER[from_unit]
    return base if to_unit == "g" else base / ML_PER[to_unit]


# ---------- user data ----------
def user_stock(user):
    """ingredient_id -> list of StockItem (with the ingredient loaded)."""
    stock = defaultdict(list)
    for item in StockItem.objects.filter(user=user).select_related("ingredient"):
        stock[item.ingredient_id].append(item)
    return stock


def user_ratings(user):
    """recipe_id -> stars given by this user."""
    return {r.recipe_id: r.stars for r in Review.objects.filter(user=user)}


def _weight(ratings, recipe_id):
    return STAR_WEIGHTS.get(ratings.get(recipe_id), 1.0)


def _weighted_order(candidates, ratings, rng):
    """Random order in which highly rated recipes tend to come first (weighted shuffle)."""
    return sorted(candidates, key=lambda r: rng.random() ** (1.0 / _weight(ratings, r.id)), reverse=True)


# ---------- prices and grocery list ----------
def load_prices(supermarket, estimate_missing=True):
    """ingredient_id -> list of (product, latest price BD, pack_size, pack_unit, estimated).
    The chosen store's own products win. An ingredient the store has no product for borrows other
    stores' products (flagged estimated=True) when estimate_missing is on. The dedicated placeholder
    catalog is always retained as a final fallback."""
    own, other = defaultdict(list), defaultdict(list)
    products = (
        StoreProduct.objects.filter(ingredient__isnull=False)
        .select_related("supermarket")
        .prefetch_related("prices")
    )
    for p in products:
        history = list(p.prices.all())  # Price is ordered newest first
        if not history:
            continue
        if p.supermarket_id == supermarket.id:
            own[p.ingredient_id].append((p, history[0].prices_bd, p.pack_size, p.pack_unit, False))
        elif estimate_missing or p.supermarket.name == "Estimated (placeholder)":
            other[p.ingredient_id].append((p, history[0].prices_bd, p.pack_size, p.pack_unit, True))
    prices = dict(other)
    prices.update(own)
    return prices


def candidate_recipes(diet_tag_ids, excluded_ids, tool_ids, meal_types):
    qs = Recipe.objects.exclude(image_url="").prefetch_related(
        "recipe_ingredients__ingredient",
        "diet_tags",
        "required_tools",
    )
    if meal_types:
        qs = qs.filter(meal_type__in=meal_types)
    for r in qs:
        if not r.image_url.strip():
            continue
        if not set(diet_tag_ids) <= {t.id for t in r.diet_tags.all()}:
            continue
        if {ri.ingredient_id for ri in r.recipe_ingredients.all()} & set(excluded_ids):
            continue
        if tool_ids is not None and not {t.id for t in r.required_tools.all()} <= set(tool_ids):
            continue
        yield r


def build_grocery_list(recipes, servings, prices, stock):
    """Merge ingredients, subtract what the user has in stock, round up to whole packs.
    Returns (lines, unpriced ingredient names, total cost)."""
    needs = {}
    for r in recipes:
        factor = Decimal(servings) / Decimal(r.servings or 1)
        for ri in r.recipe_ingredients.all():
            entry = needs.setdefault(ri.ingredient_id, {"ingredient": ri.ingredient, "items": []})
            entry["items"].append((ri.quantity * factor, ri.unit))

    lines, unpriced, total = [], [], Decimal("0")
    for ing_id, data in needs.items():
        best = None
        for product, price, size, unit, estimated in prices.get(ing_id, []):
            need, ok = Decimal("0"), True
            for qty, u in data["items"]:
                converted = convert(qty, u, unit)
                if converted is None:
                    ok = False
                    break
                need += converted
            if not ok:
                continue

            have = Decimal("0")
            for item in stock.get(ing_id, []):
                converted = convert(item.packs * item.pack_size, item.pack_unit, unit)
                if converted is not None:
                    have += converted
            to_buy = max(need - have, Decimal("0"))
            packs = math.ceil(to_buy / size) if to_buy > 0 else 0
            cost = packs * price
            if best is None or cost < best["cost_bd"]:
                best = {
                    "ingredient_id": ing_id,
                    "ingredient": data["ingredient"].name,
                    "ingredient_image_url": _image_url(data["ingredient"].image_url),
                    "category": data["ingredient"].category,
                    "needed": round(need, 2),
                    "in_stock": round(have, 2),
                    "unit": unit,
                    "product": product.product_name,
                    "store": product.supermarket.name,
                    "store_image_url": _image_url(product.supermarket.image_url),
                    "estimated": estimated,
                    "packs": packs,
                    "pack_size": size,
                    "cost_bd": cost,
                }
        if best is None:
            unpriced.append(data["ingredient"].name)
        else:
            lines.append(best)
            total += best["cost_bd"]
    return lines, unpriced, total


def _words(name):
    return set(re.findall(r"[a-z]+", name.lower()))


def annotate_similar(lines, stock):
    """For lines still to be bought, note similar (substitutable) items the user already has."""
    owned = defaultdict(list)
    for items in stock.values():
        for item in items:
            owned[item.ingredient_id].append(item)
    for line in lines:
        line["similar_in_stock"] = []
        if line["packs"] == 0 or not line["category"]:
            continue
        shared = _words(line["ingredient"]) & SUBSTITUTE_WORDS
        if not shared:
            continue
        for ing_id, items in owned.items():
            ingredient = items[0].ingredient
            if ing_id == line["ingredient_id"] or ingredient.category != line["category"]:
                continue
            if _words(ingredient.name) & shared:
                unit = items[0].pack_unit
                line["similar_in_stock"].append({
                    "ingredient": ingredient.name,
                    "quantity": sum((i.packs * i.pack_size for i in items if i.pack_unit == unit), Decimal("0")),
                    "unit": unit,
                })


# ---------- planning ----------
def estimate_recipe_costs(recipe, prices, servings=None):
    """Estimate total and per-serving ingredient cost from the cheapest usable products."""
    requested_servings = Decimal(servings or recipe.servings or 1)
    recipe_servings = Decimal(recipe.servings or 1)
    total = Decimal("0")
    for recipe_ingredient in recipe.recipe_ingredients.all():
        usable_costs = []
        for _, price, pack_size, pack_unit, _ in prices.get(recipe_ingredient.ingredient_id, []):
            converted = convert(recipe_ingredient.quantity, recipe_ingredient.unit, pack_unit)
            if converted is not None and pack_size > 0:
                usable_costs.append(converted * price / pack_size)
        if not usable_costs:
            return None, None
        total += min(usable_costs)
    per_serving = total / recipe_servings
    prepared_total = per_serving * requested_servings
    return (
        prepared_total.quantize(Decimal("0.001")),
        per_serving.quantize(Decimal("0.001")),
    )


def _recipe_summary(recipe, prices=None, servings=None):
    estimated_total, estimated_per_serving = (
        estimate_recipe_costs(recipe, prices, servings)
        if prices is not None
        else (None, None)
    )
    return {
        "id": recipe.id,
        "title": recipe.title,
        "meal_type": recipe.meal_type,
        "image_url": _image_url(recipe.image_url),
        "calories_per_serving": recipe.calories_per_serving,
        "recipe_servings": recipe.servings,
        "estimated_total_cost_bd": estimated_total,
        "estimated_cost_per_serving_bd": estimated_per_serving,
    }


def _day_calories(meals):
    kcal = [m["recipe"]["calories_per_serving"] for m in meals if m["recipe"]]
    return sum(kcal) if kcal and all(k is not None for k in kcal) else None


def _build_notes(missing, lines, max_calories_per_day=None, allow_unpriced=False):
    notes = []
    if missing:
        what = ", ".join(f"{slot} x{count}" for slot, count in missing.items())
        suggestions = ["a bigger budget", "fewer filters"]
        if max_calories_per_day is not None:
            suggestions.append("a higher daily calorie maximum")
        elif not allow_unpriced:
            suggestions.append("allow recipes with missing prices")
        suggestion = (
            ", ".join(suggestions[:-1]) + f", or {suggestions[-1]}"
            if len(suggestions) > 2
            else " or ".join(suggestions)
        )
        notes.append(f"No recipe found for: {what}. Try {suggestion}.")
        if max_calories_per_day is not None:
            notes.append("Recipes without calorie information are excluded when a daily maximum is set.")
    estimated = sum(1 for line in lines if line["estimated"])
    if estimated:
        notes.append(f"{estimated} grocery item(s) are priced from other stores, so the total is approximate.")
    return notes


def generate_plan(*, supermarket, servings=1, days=1, meal_types=None, budget_bd=None,
                  diet_tag_ids=(), excluded_ingredient_ids=(), tool_ids=None,
                  stock=None, ratings=None, seed=None, allow_unpriced=True, estimate_missing=True,
                  max_calories_per_day=None):
    """Plan `days` days with one recipe per chosen meal type per day, plus one grocery list.

    - Recipes match the slot's meal type (lunch and dinner recipes can swap). Least-used recipes are
      preferred, so a recipe repeats only when there are not enough different ones.
    - ratings (recipe id -> stars) make liked recipes more likely and disliked ones less likely.
    - budget_bd is for the whole plan (grocery list rounded up to whole packs, minus stock).
    - max_calories_per_day caps the sum of meal calories per serving for each day.
    - estimate_missing: ingredients without a price at this store use other stores' prices, flagged.
    - allow_unpriced: allow recipes that contain ingredients with no price anywhere.
    - tool_ids=None means no tool filtering. stock: ingredient_id -> list of StockItem.
    """
    rng = random.Random(seed)
    stock, ratings = stock or {}, ratings or {}
    prices = load_prices(supermarket, estimate_missing)
    slots = [m for m in MEAL_ORDER if m in (meal_types or DEFAULT_MEALS)]

    candidates = _weighted_order(
        list(candidate_recipes(diet_tag_ids, excluded_ingredient_ids, tool_ids, None)), ratings, rng
    )

    used = Counter()  # recipe id -> times used so far
    chosen = []  # every recipe used, repeats included (drives the grocery list)
    result = ([], [], Decimal("0"))
    missing = Counter()
    schedule = []

    for day_number in range(1, days + 1):
        today = set()
        today_calories = 0
        meals = []
        for slot in slots:
            pool = ([r for r in candidates if r.meal_type == slot]
                    + [r for r in candidates if r.meal_type == SWAPPABLE.get(slot)])
            # stable sort: avoid same-day repeats, then prefer the least used (liked recipes repeat sooner)
            pool.sort(key=lambda r: (r.id in today, used[r.id] / _weight(ratings, r.id)))
            eligible = []
            for recipe in pool:
                if max_calories_per_day is not None:
                    calories = recipe.calories_per_serving
                    if calories is None or today_calories + calories > max_calories_per_day:
                        continue
                lines, unpriced, total = build_grocery_list(chosen + [recipe], servings, prices, stock)
                if unpriced and not allow_unpriced:
                    continue
                if budget_bd is not None and total > budget_bd:
                    continue
                eligible.append((recipe, lines, unpriced, total))
                if budget_bd is None:
                    break
            if budget_bd is not None:
                # Choose the least costly feasible meal first so one expensive pick does not
                # consume the whole-plan budget and unnecessarily leave later slots empty.
                eligible.sort(key=lambda option: option[3])
            picked = eligible[0][0] if eligible else None
            if picked:
                _, lines, unpriced, total = eligible[0]
                result = (lines, unpriced, total)
                chosen.append(picked)
                used[picked.id] += 1
                today.add(picked.id)
                if max_calories_per_day is not None:
                    today_calories += picked.calories_per_serving
            else:
                missing[slot] += 1
            meals.append({
                "slot": slot,
                "recipe": _recipe_summary(picked, prices, servings) if picked else None,
            })

        schedule.append({"day": day_number, "calories_per_serving": _day_calories(meals), "meals": meals})

    lines, unpriced, total = result
    annotate_similar(lines, stock)
    return {
        "days": schedule,
        "grocery_list": lines,
        "unpriced": unpriced,
        "total_cost_bd": total,
        "budget_bd": budget_bd,
        "notes": _build_notes(missing, lines, max_calories_per_day, allow_unpriced),
    }


def swap_recipe(*, plan, day, slot, supermarket, servings=1, budget_bd=None, diet_tag_ids=(),
                excluded_ingredient_ids=(), tool_ids=None, stock=None, ratings=None, seed=None,
                allow_unpriced=True, estimate_missing=True, max_calories_per_day=None):
    """Replace the recipe in one slot of an existing plan with a different one.
    Returns the updated plan (grocery list recalculated), or None if no other recipe fits."""
    rng = random.Random(seed)
    stock, ratings = stock or {}, ratings or {}
    prices = load_prices(supermarket, estimate_missing)

    plan = deepcopy(plan)
    target_day = next((d for d in plan["days"] if d["day"] == day), None)
    target = next((m for m in target_day["meals"] if m["slot"] == slot), None) if target_day else None
    if target is None:
        raise ValueError("That meal is not in the plan.")
    current_id = target["recipe"]["id"] if target["recipe"] else None

    ids = {m["recipe"]["id"] for d in plan["days"] for m in d["meals"] if m["recipe"]}
    known = {r.id: r for r in Recipe.objects.filter(id__in=ids).prefetch_related("recipe_ingredients__ingredient")}
    kept = [known[m["recipe"]["id"]] for d in plan["days"] for m in d["meals"]
            if m["recipe"] and m is not target and m["recipe"]["id"] in known]
    in_plan = Counter(r.id for r in kept)
    same_day = {m["recipe"]["id"] for m in target_day["meals"] if m["recipe"] and m is not target}
    other_day_calories = 0
    known_other_day_calories = True
    if max_calories_per_day is not None:
        for meal in target_day["meals"]:
            if meal is target or not meal["recipe"]:
                continue
            calories = meal["recipe"]["calories_per_serving"]
            if calories is None:
                known_other_day_calories = False
                break
            other_day_calories += calories

    candidates = _weighted_order(
        list(candidate_recipes(diet_tag_ids, excluded_ingredient_ids, tool_ids, None)), ratings, rng
    )
    pool = ([r for r in candidates if r.meal_type == slot]
            + [r for r in candidates if r.meal_type == SWAPPABLE.get(slot)])
    pool = [r for r in pool if r.id != current_id]
    pool.sort(key=lambda r: (r.id in same_day, in_plan[r.id] / _weight(ratings, r.id)))

    for recipe in pool:
        if max_calories_per_day is not None:
            calories = recipe.calories_per_serving
            if (
                not known_other_day_calories
                or calories is None
                or other_day_calories + calories > max_calories_per_day
            ):
                continue
        lines, unpriced, total = build_grocery_list(kept + [recipe], servings, prices, stock)
        if unpriced and not allow_unpriced:
            continue
        if budget_bd is not None and total > budget_bd:
            continue
        annotate_similar(lines, stock)
        target["recipe"] = _recipe_summary(recipe, prices, servings)
        target_day["calories_per_serving"] = _day_calories(target_day["meals"])
        missing = Counter(m["slot"] for d in plan["days"] for m in d["meals"] if m["recipe"] is None)
        plan.update({
            "grocery_list": lines,
            "unpriced": unpriced,
            "total_cost_bd": total,
            "budget_bd": budget_bd,
            "notes": _build_notes(missing, lines, max_calories_per_day),
        })
        return plan
    return None


def plan_for_user(user, days=1, meal_types=None, seed=None, allow_unpriced=True,
                  max_calories_per_day=None):
    pref = UserPreference.objects.get(user=user)
    if pref.preferred_supermarket is None:
        raise ValueError("Choose a preferred supermarket first.")
    return generate_plan(
        supermarket=pref.preferred_supermarket,
        servings=pref.servings,
        days=days,
        meal_types=meal_types,
        budget_bd=pref.budget_bd,
        diet_tag_ids=[d.id for d in pref.dietary_restrictions.all()],
        excluded_ingredient_ids=[i.id for i in pref.excluded_ingredients.all()],
        tool_ids=[t.id for t in pref.avalibale_tools.all()] or None,
        stock=user_stock(user),
        ratings=user_ratings(user),
        seed=seed,
        allow_unpriced=allow_unpriced,
        max_calories_per_day=max_calories_per_day,
    )