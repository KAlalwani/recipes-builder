import os
from decimal import Decimal
from main_app.categories import normalize_category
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

API_URL = "https://api.spoonacular.com/recipes/complexSearch"

# Spoonacular boolean flag -> our DietTag name (Spoonacular has no halal flag)
DIET_FLAGS = {
    "vegetarian": "Vegetarian",
    "vegan": "Vegan",
    "glutenFree": "Gluten-free",
    "dairyFree": "Dairy-free",
}

# Spoonacular metric unit -> (our unit, multiplier)
UNIT_MAP = {
    "g": ("g", 1), "gram": ("g", 1), "grams": ("g", 1),
    "kg": ("g", 1000),
    "ml": ("ml", 1), "milliliter": ("ml", 1), "milliliters": ("ml", 1),
    "l": ("ml", 1000), "liter": ("ml", 1000), "liters": ("ml", 1000),
    "tsp": ("tsp", 1), "tbsp": ("tbsp", 1),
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


class Command(BaseCommand):
    help = "Import recipes from Spoonacular into the database (safe to re-run)."

    def add_arguments(self, parser):
        parser.add_argument("--cuisine", default="Middle Eastern")
        parser.add_argument("--query", default="")
        parser.add_argument("--diet", default="")
        parser.add_argument("--number", type=int, default=10, help="Recipes to fetch (default 10)")
        parser.add_argument("--offset", type=int, default=0, help="Skip this many results (for paging)")

    def handle(self, *args, **opts):
        api_key = os.environ.get("SPOONACULAR_API_KEY")
        if not api_key:
            raise CommandError("Set SPOONACULAR_API_KEY in your .env file.")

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

        quota_left = resp.headers.get("X-API-Quota-Left")
        results = resp.json().get("results", [])

        count = 0
        for item in results:
            self.save_recipe(item)
            count += 1

        msg = f"Imported {count} recipes."
        if quota_left:
            msg += f" Quota left today: {quota_left}."
        self.stdout.write(self.style.SUCCESS(msg))

    @transaction.atomic
    def save_recipe(self, item):
        nutrients = {n["name"]: n["amount"] for n in item.get("nutrition", {}).get("nutrients", [])}
        calories = nutrients.get("Calories")

        recipe, _ = Recipe.objects.update_or_create(
            source="spoonacular",
            external_id=str(item["id"]),
            defaults={
                "title": item["title"][:200],
                "image_url": item.get("image", ""),
                "servings": item.get("servings") or 1,
                "prep_time_min": item.get("readyInMinutes") or 0,
                "calories_per_serving": round(calories) if calories is not None else None,
                "nutrition": {
                    "protein_g": nutrients.get("Protein"),
                    "carbs_g": nutrients.get("Carbohydrates"),
                    "fat_g": nutrients.get("Fat"),
                },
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

        for ing in item.get("extendedIngredients", []):
            name = (ing.get("nameClean") or ing.get("name") or "").strip()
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
                recipe=recipe, ingredient=ingredient, defaults={"quantity": qty, "unit": unit}
            )
            if not created and ri.unit == unit:  # same ingredient listed twice
                ri.quantity += qty
                ri.save()

        order = 1
        for instruction in item.get("analyzedInstructions", []):
            for step in instruction.get("steps", []):
                RecipeStep.objects.create(recipe=recipe, order=order, text=step["step"])
                order += 1