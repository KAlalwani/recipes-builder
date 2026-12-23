from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from main_app.categories import normalize_category
from main_app.models import Ingredient, Recipe, RecipeIngredient, RecipeStep

UNIT_MAP = {"piece": "pc"}
ALIASES = {
    "carrots": "Carrot",
    "eggs": "Egg",
    "flour": "All-purpose flour",
    "fresh banana": "Banana",
    "garlic cloves": "Garlic",
    "potatoes": "Potato",
    "ripe avocado": "Avocado",
}

RECIPES = [
    {
        "title": "Avocado Toast",
        "meal_type": "breakfast",
        "servings": 2,
        "ingredients": [
            ("bread slices", "2", "piece"),
            ("ripe avocado", "1", "piece"),
            ("lemon juice", "2", "tsp"),
            ("salt", "0.25", "tsp"),
            ("chili flakes", "0.25", "tsp"),
        ],
        "steps": [
            "Toast the bread.",
            "Mash the avocado with lemon juice and salt.",
            "Spread on the toast and top with chili flakes.",
        ],
    },
    {
        "title": "Chicken Katsu Curry",
        "meal_type": "dinner",
        "servings": 4,
        "ingredients": [
            ("chicken breast", "500", "g"),
            ("flour", "50", "g"),
            ("eggs", "2", "piece"),
            ("panko breadcrumbs", "100", "g"),
            ("oil for frying", "250", "ml"),
            ("onion", "1", "piece"),
            ("carrots", "2", "piece"),
            ("potatoes", "2", "piece"),
            ("Japanese curry roux (check label for pork or alcohol)", "100", "g"),
            ("water", "700", "ml"),
            ("short-grain rice", "300", "g"),
        ],
        "steps": [
            "Cook the rice.",
            "Fry the chopped onion in a little oil, add carrots, potatoes and water, and simmer 20 minutes until tender.",
            "Take off the heat, stir in the roux, then simmer 5 minutes until thick.",
            "Halve the chicken to thin it, then coat in flour, beaten egg and panko.",
            "Fry at 170°C until golden and 74°C inside.",
            "Slice and serve with rice and curry.",
        ],
    },
    {
        "title": "Beef Stew with Mashed Potatoes",
        "meal_type": "dinner",
        "servings": 4,
        "ingredients": [
            ("beef chuck cubes", "600", "g"),
            ("oil", "2", "tbsp"),
            ("onion", "1", "piece"),
            ("carrots", "2", "piece"),
            ("garlic cloves", "2", "piece"),
            ("tomato paste", "2", "tbsp"),
            ("flour", "2", "tbsp"),
            ("beef stock", "700", "ml"),
            ("potatoes", "800", "g"),
            ("butter", "50", "g"),
            ("milk", "150", "ml"),
            ("salt", "1", "tsp"),
        ],
        "steps": [
            "Brown the beef in oil, then set aside.",
            "Cook onion, carrots and garlic; stir in tomato paste and flour.",
            "Return the beef, add stock, cover and simmer about 2 hours until tender.",
            "Boil the potatoes until soft, then mash with butter, milk and salt.",
            "Serve the stew over the mash.",
        ],
    },
    {
        "title": "Margherita Pizza",
        "meal_type": "dinner",
        "servings": 2,
        "ingredients": [
            ("flour", "300", "g"),
            ("instant yeast", "1", "tsp"),
            ("salt", "1", "tsp"),
            ("warm water", "190", "ml"),
            ("olive oil", "1", "tbsp"),
            ("crushed tomatoes", "150", "g"),
            ("fresh mozzarella", "200", "g"),
            ("basil leaves", "8", "piece"),
        ],
        "steps": [
            "Knead flour, yeast, salt, water and oil for 8 minutes.",
            "Cover and let rise 1 hour.",
            "Heat the oven and a tray to 250°C.",
            "Stretch into 2 rounds; top with tomatoes and mozzarella.",
            "Bake 8-10 minutes, then add basil.",
        ],
    },
    {
        "title": "Smash Burger",
        "meal_type": "lunch",
        "servings": 4,
        "ingredients": [
            ("ground beef (20% fat)", "500", "g"),
            ("burger buns", "4", "piece"),
            ("cheese slices", "4", "piece"),
            ("onion", "1", "piece"),
            ("pickle slices", "8", "piece"),
            ("burger sauce", "4", "tbsp"),
            ("salt", "1", "tsp"),
            ("black pepper", "0.5", "tsp"),
        ],
        "steps": [
            "Split the beef into 4 balls.",
            "Smash each thin on a very hot pan and season.",
            "Cook 2 minutes, flip, add cheese and cook until 71°C inside.",
            "Toast the buns and assemble with sauce, onion and pickles.",
        ],
    },
    {
        "title": "Egg Tart",
        "meal_type": "dessert",
        "servings": 12,
        "ingredients": [
            ("flour", "200", "g"),
            ("cold butter", "100", "g"),
            ("powdered sugar", "30", "g"),
            ("eggs", "3", "piece"),
            ("sugar", "80", "g"),
            ("hot water", "200", "ml"),
            ("evaporated milk", "80", "ml"),
            ("vanilla (alcohol-free)", "0.5", "tsp"),
        ],
        "steps": [
            "Mix flour, butter, powdered sugar and 1 egg into a dough; chill 30 minutes.",
            "Press into 12 tart moulds.",
            "Dissolve sugar in hot water and cool.",
            "Whisk in 2 eggs, milk and vanilla, then strain into the shells.",
            "Bake at 200°C for 10 minutes, then 180°C for 10-15 minutes until just set.",
        ],
    },
    {
        "title": "Acai Bowl",
        "meal_type": "breakfast",
        "servings": 2,
        "ingredients": [
            ("frozen unsweetened acai", "200", "g"),
            ("frozen banana", "1", "piece"),
            ("frozen berries", "100", "g"),
            ("milk", "80", "ml"),
            ("granola", "40", "g"),
            ("fresh banana", "1", "piece"),
            ("honey", "1", "tbsp"),
        ],
        "steps": [
            "Blend the acai, frozen banana, berries and milk until thick.",
            "Top with granola, sliced banana and honey.",
        ],
    },
]


def get_ingredient(name):
    alias = ALIASES.get(name)
    if alias:
        ingredient = Ingredient.objects.filter(name__iexact=alias).first()
        if ingredient:
            return ingredient

    ingredient = Ingredient.objects.filter(name__iexact=name).first()
    if ingredient:
        return ingredient
    return Ingredient.objects.create(
        name=name[:1].upper() + name[1:],
        category=normalize_category("", name),
    )


class Command(BaseCommand):
    help = "Seed the seven supplied custom recipes (safe to re-run)."

    @transaction.atomic
    def handle(self, *args, **options):
        for data in RECIPES:
            recipe, _ = Recipe.objects.update_or_create(
                source=Recipe.Source.CUSTOM,
                title=data["title"],
                defaults={
                    "meal_type": data["meal_type"],
                    "servings": data["servings"],
                    "prep_time_min": 0,
                    "calories_per_serving": None,
                    "nutrition": {},
                },
            )
            RecipeIngredient.objects.filter(recipe=recipe).delete()
            RecipeStep.objects.filter(recipe=recipe).delete()

            for name, quantity, raw_unit in data["ingredients"]:
                unit = UNIT_MAP.get(raw_unit, raw_unit)
                if unit not in {choice[0] for choice in RecipeIngredient._meta.get_field("unit").choices}:
                    raise CommandError(f"Unsupported unit {raw_unit!r} for {name!r}.")
                RecipeIngredient.objects.create(
                    recipe=recipe,
                    ingredient=get_ingredient(name),
                    quantity=Decimal(quantity),
                    unit=unit,
                )
            for order, text in enumerate(data["steps"], start=1):
                RecipeStep.objects.create(recipe=recipe, order=order, text=text)

        self.stdout.write(self.style.SUCCESS(f"Seeded {len(RECIPES)} custom recipes."))
