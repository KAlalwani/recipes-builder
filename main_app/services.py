import math
import random
from collections import defaultdict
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


def load_prices(supermarket):
    """ingredient_id -> list of (product, latest price BD, pack_size, pack_unit)."""
    prices = defaultdict(list)
    products = (
        StoreProduct.objects.filter(supermarket=supermarket, ingredient__isnull=False)
        .prefetch_related("prices")
    )
    for p in products:
        history = list(p.prices.all())  # Price is ordered newest first
        if history:
            prices[p.ingredient_id].append((p, history[0].prices_bd, p.pack_size, p.pack_unit))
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
        for product, price, size, unit in prices.get(ing_id, []):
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
                    "needed": round(need, 2),
                    "in_stock": round(have, 2),
                    "unit": unit,
                    "product": product.product_name,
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


def generate_plan(*, supermarket, servings=1, meals_count=3, budget_bd=None,
                  diet_tag_ids=(), excluded_ingredient_ids=(), tool_ids=None,
                  meal_types=None, stock=None, seed=None, allow_unpriced=False):
    """Pick up to `meals_count` recipes that fit the diet, tools and budget, plus a grocery list.
    tool_ids=None means no tool filtering. stock: ingredient_id -> list of StockItem."""
    rng = random.Random(seed)
    stock = stock or {}
    prices = load_prices(supermarket)

    candidates = list(candidate_recipes(diet_tag_ids, excluded_ingredient_ids, tool_ids, meal_types))
    rng.shuffle(candidates)

    selected, result = [], ([], [], Decimal("0"))
    for recipe in candidates:
        if len(selected) == meals_count:
            break
        trial = selected + [recipe]
        lines, unpriced, total = build_grocery_list(trial, servings, prices, stock)
        if unpriced and not allow_unpriced:
            continue
        if budget_bd is not None and total > budget_bd:
            continue
        selected, result = trial, (lines, unpriced, total)

    lines, unpriced, total = result
    notes = []
    if len(selected) < meals_count:
        notes.append(
            f"Only {len(selected)} of {meals_count} meals fit your filters and budget "
            "(recipes need prices for every ingredient)."
        )
    return {
        "recipes": [
            {
                "id": r.id,
                "title": r.title,
                "meal_type": r.meal_type,
                "calories_per_serving": r.calories_per_serving,
                "recipe_servings": r.servings,
            }
            for r in selected
        ],
        "grocery_list": lines,
        "unpriced": unpriced,
        "total_cost_bd": total,
        "budget_bd": budget_bd,
        "notes": notes,
    }


def plan_for_user(user, meals_count=3, seed=None):
    pref = UserPreference.objects.get(user=user)
    if pref.preferred_supermarket is None:
        raise ValueError("Choose a preferred supermarket first.")
    tool_ids = [t.id for t in pref.avalibale_tools.all()] or None
    stock = defaultdict(list)
    for item in StockItem.objects.filter(user=user):
        stock[item.ingredient_id].append(item)
    return generate_plan(
        supermarket=pref.preferred_supermarket,
        servings=pref.servings,
        meals_count=meals_count,
        budget_bd=pref.budget_bd,
        diet_tag_ids=[d.id for d in pref.dietary_restrictions.all()],
        excluded_ingredient_ids=[i.id for i in pref.excluded_ingredients.all()],
        tool_ids=tool_ids,
        stock=stock,
        seed=seed,
    )