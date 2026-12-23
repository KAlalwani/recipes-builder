import os
import re
from decimal import Decimal
from main_app.categories import normalize_category
from main_app.ingredient_aliases import ingredient_details, is_water_ingredient
import requests
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from main_app.models import (
    DietTag,
    Ingredient,
    Recipe,
    RecipeIngredient,
    RecipeStep,
)
from main_app.recipe_images import SPOONACULAR_RECIPE_IMAGE_PATHS

API_URL = "https://api.spoonacular.com/recipes/complexSearch"
RECIPE_INFO_URL = "https://api.spoonacular.com/recipes/{recipe_id}/information"

RESTRICTED_INGREDIENT_RE = re.compile(
    r"\b(?:pork|ham|bacon|lard|pancetta|prosciutto|pepperoni|sausage|salami|"
    r"rum|wine|sherry|brandy|cognac|beer|ale|vodka|whisk(?:e?y)|bourbon|"
    r"tequila|sake|mirin|marsala|vermouth|liqueur|liquor|alcohol|grand marnier|"
    r"triple sec|amaretto|cointreau|kahlua|curacao)\b",
    re.IGNORECASE,
)

# These Spoonacular entries have ambiguous ingredients that should be left out
# rather than assumed to be pork- or alcohol-free.
RECIPE_INGREDIENTS_TO_EXCLUDE = {
    "716311": ("seasoning cube",),
    "634898": ("vanilla",),
}

# Spoonacular boolean flag -> our DietTag name (Spoonacular has no halal flag)
DIET_FLAGS = {
    "vegetarian": "Vegetarian",
    "vegan": "Vegan",
    "glutenFree": "Gluten-free",
    "dairyFree": "Dairy-free",
}

# Spoonacular nutrient name -> the complete nutrition schema used by Recipe.nutrition.
NUTRIENT_FIELDS = {
    "total_fat_g": "Fat",
    "saturated_fat_g": "Saturated Fat",
    "trans_fat_g": "Trans Fat",
    "cholesterol_mg": "Cholesterol",
    "sodium_mg": "Sodium",
    "total_carbohydrates_g": "Carbohydrates",
    "dietary_fiber_g": "Fiber",
    "total_sugars_g": "Sugar",
    "added_sugars_g": "Added Sugar",
    "protein_g": "Protein",
}

# Spoonacular metric unit -> (our unit, multiplier)
UNIT_MAP = {
    "g": ("g", 1), "gram": ("g", 1), "grams": ("g", 1),
    "kg": ("g", 1000),
    "ml": ("ml", 1), "milliliter": ("ml", 1), "milliliters": ("ml", 1),
    "l": ("ml", 1000), "liter": ("ml", 1000), "liters": ("ml", 1000),
    "tsp": ("tsp", 1), "tbsp": ("tbsp", 1),
    "cup": ("cup", 1), "cups": ("cup", 1),
    "": ("pc", 1),
}


def pick_meal_type(dish_types):
    types = {t.lower() for t in dish_types}
    if types & {"breakfast", "morning meal", "brunch"}:
        return "breakfast"
    if types & {"snack", "appetizer", "antipasti", "starter", "fingerfood", "antipasto", "hor d'oeuvre"}:
        return "snack"
    if "dinner" in types:
        return "dinner"
    return "lunch"


def convert_unit(ing):
    """Return (quantity, unit) using Spoonacular's metric measure when available."""
    metric = (ing.get("measures") or {}).get("metric") or {}
    amount = metric.get("amount", ing.get("amount", 0))
    unit_raw = (metric.get("unitShort") or "").strip().lower()
    unit, factor = UNIT_MAP.get(unit_raw, ("pc", 1))
    return Decimal(str(round(amount * factor, 2))), unit


def ingredient_labels(ingredient):
    return " ".join(
        str(ingredient.get(key) or "")
        for key in ("name", "nameClean", "original", "originalName")
    ).strip()


def is_restricted_ingredient(ingredient, recipe_id):
    labels = ingredient_labels(ingredient)
    if RESTRICTED_INGREDIENT_RE.search(labels):
        return True
    return any(term in labels.lower() for term in RECIPE_INGREDIENTS_TO_EXCLUDE.get(str(recipe_id), ()))


class Command(BaseCommand):
    help = "Import recipes from Spoonacular into the database (safe to re-run)."

    def add_arguments(self, parser):
        parser.add_argument("--cuisine", default="Middle Eastern")
        parser.add_argument("--query", default="")
        parser.add_argument("--diet", default="")
        parser.add_argument("--number", type=int, default=10, help="Recipes to fetch (default 10)")
        parser.add_argument("--offset", type=int, default=0, help="Skip this many results (for paging)")
        parser.add_argument(
            "--ids",
            nargs="+",
            type=int,
            help="Import exact Spoonacular recipe IDs instead of searching.",
        )

    def handle(self, *args, **opts):
        api_key = os.environ.get("SPOONACULAR_API_KEY")
        if not api_key:
            raise CommandError("Set SPOONACULAR_API_KEY in your .env file.")

        if opts["ids"]:
            recipe_ids = list(dict.fromkeys(opts["ids"]))
            if any(recipe_id <= 0 for recipe_id in recipe_ids):
                raise CommandError("Recipe IDs must be positive integers.")
            results = []
            quota_left = None
            for recipe_id in recipe_ids:
                resp = requests.get(
                    RECIPE_INFO_URL.format(recipe_id=recipe_id),
                    params={"includeNutrition": "true"},
                    headers={"x-api-key": api_key},
                    timeout=30,
                )
                if resp.status_code == 402:
                    raise CommandError("Spoonacular daily quota used up. Try again tomorrow.")
                if resp.status_code in (401, 403):
                    raise CommandError("Spoonacular rejected the API key. Check SPOONACULAR_API_KEY.")
                resp.raise_for_status()
                results.append(resp.json())
                quota_left = resp.headers.get("X-API-Quota-Left", quota_left)
        else:
            results, quota_left = self.search_recipes(opts, api_key)

        for item in results:
            self.save_recipe(item)

        msg = f"Imported {len(results)} recipes."
        if quota_left:
            msg += f" Quota left today: {quota_left}."
        self.stdout.write(self.style.SUCCESS(msg))

    def search_recipes(self, opts, api_key):
        params = {
            "cuisine": opts["cuisine"],
            "number": opts["number"],
            "offset": opts["offset"],
            "addRecipeInformation": "true",
            "addRecipeNutrition": "true",
            "instructionsRequired": "true",
            "fillIngredients": "true",
        }
        if opts["query"]:
            params["query"] = opts["query"]
        if opts["diet"]:
            params["diet"] = opts["diet"]

        resp = requests.get(API_URL, params=params, headers={"x-api-key": api_key}, timeout=30)
        if resp.status_code == 402:
            raise CommandError("Spoonacular daily quota used up. Try again tomorrow.")
        if resp.status_code in (401, 403):
            raise CommandError("Spoonacular rejected the API key. Check SPOONACULAR_API_KEY.")
        resp.raise_for_status()
        return resp.json().get("results", []), resp.headers.get("X-API-Quota-Left")

    @transaction.atomic
    def save_recipe(self, item):
        nutrients = {n["name"]: n["amount"] for n in item.get("nutrition", {}).get("nutrients", [])}
        calories = nutrients.get("Calories")
        nutrition = {
            field: round(amount, 2) if (amount := nutrients.get(source_name)) is not None else 0
            for field, source_name in NUTRIENT_FIELDS.items()
        }

        recipe, _ = Recipe.objects.update_or_create(
            source="spoonacular",
            external_id=str(item["id"]),
            defaults={
                "title": item["title"][:200],
                "image_url": SPOONACULAR_RECIPE_IMAGE_PATHS.get(
                    str(item["id"]),
                    item.get("image", ""),
                ),
                "servings": item.get("servings") or 1,
                "prep_time_min": item.get("readyInMinutes") or 0,
                "calories_per_serving": round(calories) if calories is not None else None,
                "nutrition": nutrition,
                "meal_type": pick_meal_type(item.get("dishTypes", [])),
            },
        )

        tags = [
            DietTag.objects.get_or_create(name=name)[0]
            for flag, name in DIET_FLAGS.items()
            if item.get(flag)
        ]
        recipe.diet_tags.set(tags)

        RecipeIngredient.objects.filter(recipe=recipe).delete()
        RecipeStep.objects.filter(recipe=recipe).delete()

        excluded_ingredient_ids = set()
        recipe_id = str(item["id"])
        for ing in item.get("extendedIngredients", []):
            if is_restricted_ingredient(ing, recipe_id):
                if ing.get("id") is not None:
                    excluded_ingredient_ids.add(ing["id"])
                continue
            if is_water_ingredient(ing.get("nameClean") or ing.get("name") or ""):
                continue
            name, preparation = ingredient_details(ing)
            if not name:
                continue
            qty, unit = convert_unit(ing)
            ingredient = Ingredient.objects.filter(name__iexact=name).first()
            if ingredient is None:
                ingredient = Ingredient.objects.create(
                    name=name.capitalize(),
                    category=normalize_category(ing.get("aisle"), name),
                    base_unit=unit if unit in ("g", "ml", "pc") else "g",
                )
            ri, created = RecipeIngredient.objects.get_or_create(
                recipe=recipe,
                ingredient=ingredient,
                unit=unit,
                preparation=preparation,
                defaults={"quantity": qty},
            )
            if not created:
                ri.quantity += qty
                ri.save(update_fields=["quantity"])

        order = 1
        for instruction in item.get("analyzedInstructions", []):
            for step in instruction.get("steps", []):
                if RESTRICTED_INGREDIENT_RE.search(step.get("step", "")):
                    continue
                step_ingredients = step.get("ingredients", [])
                if any(ingredient.get("id") in excluded_ingredient_ids for ingredient in step_ingredients):
                    continue
                if any(
                    term in step.get("step", "").lower()
                    for term in RECIPE_INGREDIENTS_TO_EXCLUDE.get(recipe_id, ())
                ):
                    continue
                RecipeStep.objects.create(recipe=recipe, order=order, text=step["step"])
                order += 1
