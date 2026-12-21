import math
import random
from collections import Counter, defaultdict
from decimal import Decimal

from .models import Recipe, StockItem, StoreProduct, UserPreference

# Approximation: 1 g ~ 1 ml (fine for water-like foods, rough for oils and spices).
ML_PER = {"ml": 1, "tsp": 5, "tbsp": 15, "cup": 240}


def convert(qty, from_unit, to_unit):
    """Convert between g / ml / tsp / tbsp / cup. 'pc' converts only to 'pc'.
    Returns None when the conversion is impossible."""
    if from_unit == to_unit:
        return qty
    if from_unit == "pc" or to_unit == "pc":
        return None
    base = qty if from_unit == "g" else qty * ML_PER[from_unit]
    return base if to_unit == "g" else base / ML_PER[to_unit]


def load_prices(supermarket, estimate_missing=True):
    """ingredient_id -> list of (product, latest price BD, pack_size, pack_unit, estimated).
    The chosen store's own products win. An ingredient the store has no product for borrows other
    stores' products (flagged estimated=True) when estimate_missing is on."""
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
        elif estimate_missing:
            other[p.ingredient_id].append((p, history[0].prices_bd, p.pack_size, p.pack_unit, True))
    prices = dict(other)
    prices.update(own)
    return prices


def candidate_recipes(diet_tag_ids, excluded_ids, tool_ids, meal_types):
    qs = Recipe.objects.prefetch_related("recipe_ingredients__ingredient", "diet_tags", "required_tools")
    if meal_types:
        qs = qs.filter(meal_type__in=meal_types)
    for r in qs:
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
                    "ingredient": data["ingredient"].name,
                    "category": data["ingredient"].category,
                    "needed": round(need, 2),
                    "in_stock": round(have, 2),
                    "unit": unit,
                    "product": product.product_name,
                    "store": product.supermarket.name,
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


MEAL_ORDER = ["breakfast", "lunch", "dinner", "snack", "dessert"]
DEFAULT_MEALS = ["breakfast", "lunch", "dinner"]
SWAPPABLE = {"lunch": "dinner", "dinner": "lunch"}  # a lunch recipe can fill a dinner slot and vice versa


def _recipe_summary(recipe):
    return {
        "id": recipe.id,
        "title": recipe.title,
        "meal_type": recipe.meal_type,
        "calories_per_serving": recipe.calories_per_serving,
        "recipe_servings": recipe.servings,
    }


def generate_plan(*, supermarket, servings=1, days=1, meal_types=None, budget_bd=None,
                  diet_tag_ids=(), excluded_ingredient_ids=(), tool_ids=None,
                  stock=None, seed=None, allow_unpriced=False, estimate_missing=True):
    """Plan `days` days with one recipe per chosen meal type per day, plus one grocery list.

    - Recipes match the slot's meal type (lunch and dinner recipes can swap). Least-used recipes are
      preferred, so a recipe repeats only when there are not enough different ones.
    - budget_bd is for the whole plan (grocery list rounded up to whole packs, minus stock).
    - estimate_missing: ingredients without a price at this store use other stores' prices, flagged.
    - allow_unpriced: allow recipes that contain ingredients with no price anywhere.
    - tool_ids=None means no tool filtering. stock: ingredient_id -> list of StockItem.
    """
    rng = random.Random(seed)
    stock = stock or {}
    prices = load_prices(supermarket, estimate_missing)
    slots = [m for m in MEAL_ORDER if m in (meal_types or DEFAULT_MEALS)]

    candidates = list(candidate_recipes(diet_tag_ids, excluded_ingredient_ids, tool_ids, None))
    rng.shuffle(candidates)

    used = Counter()  # recipe id -> times used so far
    chosen = []  # every recipe used, repeats included (drives the grocery list)
    result = ([], [], Decimal("0"))
    missing = Counter()
    schedule = []

    for day_number in range(1, days + 1):
        today = set()
        meals = []
        for slot in slots:
            pool = ([r for r in candidates if r.meal_type == slot]
                    + [r for r in candidates if r.meal_type == SWAPPABLE.get(slot)])
            pool.sort(key=lambda r: (r.id in today, used[r.id]))  # stable: random order breaks ties
            picked = None
            for recipe in pool:
                lines, unpriced, total = build_grocery_list(chosen + [recipe], servings, prices, stock)
                if unpriced and not allow_unpriced:
                    continue
                if budget_bd is not None and total > budget_bd:
                    continue
                picked, result = recipe, (lines, unpriced, total)
                break
            if picked:
                chosen.append(picked)
                used[picked.id] += 1
                today.add(picked.id)
            else:
                missing[slot] += 1
            meals.append({"slot": slot, "recipe": _recipe_summary(picked) if picked else None})

        kcal = [m["recipe"]["calories_per_serving"] for m in meals if m["recipe"]]
        schedule.append({
            "day": day_number,
            "calories_per_serving": sum(kcal) if kcal and all(k is not None for k in kcal) else None,
            "meals": meals,
        })

    lines, unpriced, total = result
    notes = []
    if missing:
        what = ", ".join(f"{slot} x{count}" for slot, count in missing.items())
        notes.append(f"No recipe found for: {what}. Try a bigger budget, fewer filters, or allow recipes "
                     "with missing prices.")
    estimated = sum(1 for line in lines if line["estimated"])
    if estimated:
        notes.append(f"{estimated} grocery item(s) are priced from other stores, so the total is approximate.")
    return {
        "days": schedule,
        "grocery_list": lines,
        "unpriced": unpriced,
        "total_cost_bd": total,
        "budget_bd": budget_bd,
        "notes": notes,
    }


def plan_for_user(user, days=1, meal_types=None, seed=None, allow_unpriced=False):
    pref = UserPreference.objects.get(user=user)
    if pref.preferred_supermarket is None:
        raise ValueError("Choose a preferred supermarket first.")
    stock = defaultdict(list)
    for item in StockItem.objects.filter(user=user):
        stock[item.ingredient_id].append(item)
    return generate_plan(
        supermarket=pref.preferred_supermarket,
        servings=pref.servings,
        days=days,
        meal_types=meal_types,
        budget_bd=pref.budget_bd,
        diet_tag_ids=[d.id for d in pref.dietary_restrictions.all()],
        excluded_ingredient_ids=[i.id for i in pref.excluded_ingredients.all()],
        tool_ids=[t.id for t in pref.avalibale_tools.all()] or None,
        stock=stock,
        seed=seed,
        allow_unpriced=allow_unpriced,
    )