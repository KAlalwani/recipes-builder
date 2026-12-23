from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from main_app.models import (
    DietTag,
    Ingredient,
    Recipe,
    RecipeIngredient,
    RecipeStep,
    Tool,
)
from main_app.recipe_images import CUSTOM_RECIPE_IMAGE_PATHS

# (name, category, base_unit, approx. kcal per 100 g/ml, or per piece for "pc")
# kcal = None: ingredient is only seeded for the price table, not used in recipes yet.
INGREDIENTS = [
    ("Chicken thighs, boneless", "meat", "g", 120),
    ("Basmati rice", "grain", "g", 350),
    ("Brown lentils", "legume", "g", 352),
    ("Vermicelli", "grain", "g", 370),
    ("Canned chickpeas, drained", "legume", "g", 140),
    ("Canned fava beans", "legume", "g", 100),
    ("Onion", "vegetable", "g", 40),
    ("Tomato", "vegetable", "g", 18),
    ("Garlic", "vegetable", "g", 149),
    ("Ginger", "vegetable", "g", 80),
    ("Fresh parsley", "herb", "g", 36),
    ("Tomato paste", "pantry", "g", 82),
    ("Tahini", "pantry", "g", 595),
    ("Lemon juice", "pantry", "ml", 22),
    ("Vegetable oil", "oil", "ml", 810),
    ("Olive oil", "oil", "ml", 805),
    ("Sugar", "pantry", "g", 387),
    ("Salt", "spice", "g", 0),
    ("Rose water", "pantry", "ml", 0),
    ("Egg", "eggs", "pc", 72),
    ("Dried lime (loomi)", "spice", "pc", 5),
    ("Ground cumin", "spice", "g", 375),
    ("Ground coriander", "spice", "g", 298),
    ("Ground turmeric", "spice", "g", 312),
    ("Cinnamon stick", "spice", "g", 247),
    ("Cardamom", "spice", "g", 311),
    ("Black pepper", "spice", "g", 251),
    # Extra staples for the price table
    ("Milk", "dairy", "ml", None),
    ("Butter", "dairy", "g", None),
    ("Plain yogurt", "dairy", "g", None),
    ("All-purpose flour", "pantry", "g", None),
    ("Pita bread", "bakery", "pc", None),
    ("Cucumber", "vegetable", "g", None),
    ("Potato", "vegetable", "g", None),
    ("Carrot", "vegetable", "g", None),
    ("Lemon", "fruit", "pc", None),
    ("Lamb shoulder", "meat", "g", None),
    ("Minced beef", "meat", "g", None),
    ("Chicken breast", "meat", "g", None),
    ("Dates", "fruit", "g", None),
]

DIET_TAGS = ["Halal", "Vegetarian", "Vegan", "Gluten-free", "Dairy-free"]
TOOLS = ["Stove", "Large pot", "Frying pan", "Food processor"]

# Quantities are in each ingredient's base unit (g / ml / pc).
RECIPES = [
    {
        "title": "Chicken Machboos",
        "meal": "lunch",
        "servings": 4,
        "minutes": 75,
        "tags": ["Halal", "Gluten-free", "Dairy-free"],
        "tools": ["Stove", "Large pot"],
        "ingredients": [
            ("Chicken thighs, boneless", 800), ("Basmati rice", 400), ("Onion", 300),
            ("Tomato", 200), ("Tomato paste", 30), ("Garlic", 15), ("Ginger", 10),
            ("Dried lime (loomi)", 2), ("Vegetable oil", 60), ("Ground cumin", 4),
            ("Ground coriander", 4), ("Ground turmeric", 3), ("Cinnamon stick", 3),
            ("Cardamom", 2), ("Black pepper", 2), ("Salt", 8),
        ],
        "steps": [
            "Heat the oil in a large pot over medium heat. Fry the sliced onions until golden, about 10 minutes.",
            "Add the chopped garlic and ginger, cumin, coriander, turmeric, black pepper, cinnamon and cardamom. Stir for 1 minute.",
            "Add the chicken and brown on all sides, 5-7 minutes.",
            "Stir in the chopped tomatoes, tomato paste and the dried limes (pierced with a fork). Cook for 5 minutes.",
            "Add 1.2 litres of hot water and half the salt. Cover and simmer for 25 minutes until the chicken is cooked through.",
            "Remove the chicken. Keep about 800 ml of broth in the pot (top up with water if needed). Rinse the rice, add it with the remaining salt, and bring to a boil.",
            "Cover, reduce to the lowest heat and cook for 15-20 minutes until the rice is tender and the liquid is absorbed.",
            "Rest for 5 minutes, then serve the rice topped with the chicken.",
        ],
    },
    {
        "title": "Balaleet",
        "meal": "breakfast",
        "servings": 4,
        "minutes": 25,
        "tags": ["Halal", "Vegetarian", "Dairy-free"],
        "tools": ["Stove", "Frying pan"],
        "ingredients": [
            ("Vermicelli", 200), ("Sugar", 80), ("Vegetable oil", 30), ("Egg", 4),
            ("Cardamom", 2), ("Rose water", 15), ("Salt", 2),
        ],
        "steps": [
            "Heat 20 ml of the oil in a pan over medium heat. Fry the vermicelli, stirring, until golden brown, 3-4 minutes.",
            "Mix 500 ml hot water with the sugar, cardamom, rose water and a pinch of salt. Pour it over the vermicelli.",
            "Simmer on low heat for 10-12 minutes until the liquid is absorbed and the vermicelli is soft. Add a splash of hot water if it dries out too early.",
            "Beat the eggs with a pinch of salt. Cook as a thin omelette in a lightly oiled pan using the remaining oil.",
            "Serve the sweet vermicelli topped with the omelette.",
        ],
    },
    {
        "title": "Hummus",
        "meal": "snack",
        "servings": 6,
        "minutes": 15,
        "tags": ["Halal", "Vegetarian", "Vegan", "Gluten-free", "Dairy-free"],
        "tools": ["Food processor"],
        "ingredients": [
            ("Canned chickpeas, drained", 400), ("Tahini", 90), ("Lemon juice", 45),
            ("Garlic", 10), ("Olive oil", 30), ("Ground cumin", 2), ("Salt", 3),
        ],
        "steps": [
            "Drain and rinse the chickpeas.",
            "Blend the tahini and lemon juice in a food processor for 1 minute until pale and creamy.",
            "Add the garlic, cumin and salt. Blend for 30 seconds.",
            "Add the chickpeas and blend for 3-4 minutes, adding 30-40 ml cold water at a time, until very smooth.",
            "Serve drizzled with olive oil.",
        ],
    },
    {
        "title": "Foul Medames",
        "meal": "breakfast",
        "servings": 4,
        "minutes": 15,
        "tags": ["Halal", "Vegetarian", "Vegan", "Gluten-free", "Dairy-free"],
        "tools": ["Stove", "Large pot"],
        "ingredients": [
            ("Canned fava beans", 800), ("Olive oil", 40), ("Lemon juice", 45),
            ("Garlic", 10), ("Ground cumin", 3), ("Tomato", 150),
            ("Fresh parsley", 15), ("Salt", 3),
        ],
        "steps": [
            "Warm the fava beans (two 400 g cans) with a splash of their liquid in a pot over medium heat for 5-7 minutes.",
            "Lightly mash about a third of the beans with a fork.",
            "Stir in the crushed garlic, cumin, half the lemon juice and the salt.",
            "Serve topped with chopped tomato and parsley, the olive oil and the remaining lemon juice.",
        ],
    },
    {
        "title": "Mujaddara",
        "meal": "dinner",
        "servings": 4,
        "minutes": 55,
        "tags": ["Halal", "Vegetarian", "Vegan", "Gluten-free", "Dairy-free"],
        "tools": ["Stove", "Large pot", "Frying pan"],
        "ingredients": [
            ("Brown lentils", 200), ("Basmati rice", 150), ("Onion", 450),
            ("Vegetable oil", 90), ("Ground cumin", 5), ("Black pepper", 1), ("Salt", 5),
        ],
        "steps": [
            "Slice the onions thinly. Fry in the oil in a pan over medium heat, stirring often, until deep golden brown, 25-30 minutes.",
            "Meanwhile, rinse the lentils and simmer them in 750 ml water in a large pot for 15 minutes.",
            "Add the rinsed rice, cumin, pepper and salt to the lentils. Cover and cook on low heat for 20 minutes until the water is absorbed.",
            "Stir half of the fried onions into the rice and lentils.",
            "Serve topped with the remaining onions.",
        ],
    },
]


class Command(BaseCommand):
    help = "Seed ingredients, diet tags, tools and 5 Arabic-region recipes (safe to re-run)."

    @transaction.atomic
    def handle(self, *args, **options):
        ingredients, units, kcal = {}, {}, {}
        for name, category, unit, kcal_value in INGREDIENTS:
            obj, _ = Ingredient.objects.get_or_create(
                name=name, defaults={"category": category, "base_unit": unit}
            )
            ingredients[name], units[name], kcal[name] = obj, unit, kcal_value

        tags = {n: DietTag.objects.get_or_create(name=n)[0] for n in DIET_TAGS}
        tools = {n: Tool.objects.get_or_create(name=n)[0] for n in TOOLS}

        for r in RECIPES:
            total = 0
            for name, qty in r["ingredients"]:
                per = kcal[name]
                total += per * qty if units[name] == "pc" else per * qty / 100

            defaults = {
                "servings": r["servings"],
                "prep_time_min": r["minutes"],
                "calories_per_serving": round(total / r["servings"]),
                "meal_type": r["meal"],
            }
            image_path = CUSTOM_RECIPE_IMAGE_PATHS.get(r["title"])
            if image_path:
                defaults["image_url"] = image_path

            recipe, _ = Recipe.objects.update_or_create(
                source="custom",
                title=r["title"],
                defaults=defaults,
            )
            recipe.diet_tags.set([tags[t] for t in r["tags"]])
            recipe.required_tools.set([tools[t] for t in r["tools"]])

            RecipeIngredient.objects.filter(recipe=recipe).delete()
            RecipeStep.objects.filter(recipe=recipe).delete()
            for name, qty in r["ingredients"]:
                RecipeIngredient.objects.create(
                    recipe=recipe,
                    ingredient=ingredients[name],
                    quantity=Decimal(str(qty)),
                    unit=units[name],
                )
            for order, text in enumerate(r["steps"], start=1):
                RecipeStep.objects.create(recipe=recipe, order=order, text=text)

        self.stdout.write(self.style.SUCCESS(
            f"Seeded {len(INGREDIENTS)} ingredients, {len(DIET_TAGS)} diet tags, "
            f"{len(TOOLS)} tools, {len(RECIPES)} recipes."
        ))