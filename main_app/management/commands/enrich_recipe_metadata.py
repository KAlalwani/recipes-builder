from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from main_app.models import DietTag, Recipe, Tool


NUTRITION_KEYS = (
    "total_fat_g",
    "saturated_fat_g",
    "trans_fat_g",
    "cholesterol_mg",
    "sodium_mg",
    "total_carbohydrates_g",
    "dietary_fiber_g",
    "total_sugars_g",
    "added_sugars_g",
    "protein_g",
)


def nutrition(
    total_fat_g, saturated_fat_g, trans_fat_g, cholesterol_mg, sodium_mg,
    total_carbohydrates_g, dietary_fiber_g, total_sugars_g, added_sugars_g, protein_g,
):
    """Return one complete, per-serving nutrition profile."""
    return dict(zip(NUTRITION_KEYS, (
        total_fat_g, saturated_fat_g, trans_fat_g, cholesterol_mg, sodium_mg,
        total_carbohydrates_g, dietary_fiber_g, total_sugars_g, added_sugars_g, protein_g,
    )))


# Values are practical per-serving estimates for the ingredients and portions in this project.
RECIPE_METADATA = {
    "Acai Bowl": {
        "prep": 10, "calories": 370,
        "nutrition": nutrition(12, 3, 0, 10, 80, 61, 9, 35, 17, 7),
        "tags": ["Halal", "Vegetarian", "Gluten-free"],
        "tools": ["Blender", "Mixing bowl"],
    },
    "Autumn Apple Pie": {
        "prep": 75, "calories": 370,
        "nutrition": nutrition(16, 7, 0.3, 25, 240, 57, 3, 33, 22, 4),
        "tags": ["Halal", "Vegetarian"],
        "tools": ["Oven", "Mixing bowl", "Rolling pin", "Pie dish"],
    },
    "Avocado Toast": {
        "prep": 10, "calories": 390,
        "nutrition": nutrition(22, 3, 0, 0, 370, 42, 10, 3, 0, 9),
        "tags": ["Halal", "Vegan", "Vegetarian", "Dairy-free"],
        "tools": ["Toaster", "Mixing bowl"],
    },
    "Baked Sirloin Steak": {
        "prep": 30, "calories": 450,
        "nutrition": nutrition(26, 10, 0.8, 145, 610, 8, 2, 3, 0, 48),
        "tags": ["Halal", "Gluten-free", "Dairy-free"],
        "tools": ["Oven", "Frying pan"],
    },
    "Balaleet": {
        "prep": 25, "calories": 430,
        "nutrition": nutrition(17, 4.5, 0.1, 190, 320, 61, 2, 23, 21, 11),
        "tags": ["Halal", "Vegetarian", "Dairy-free"],
        "tools": ["Stove", "Saucepan", "Frying pan"],
    },
    "Beef Stew with Mashed Potatoes": {
        "prep": 150, "calories": 720,
        "nutrition": nutrition(35, 15, 1, 145, 920, 57, 7, 8, 2, 42),
        "tags": ["Halal"],
        "tools": ["Stove", "Dutch oven", "Large pot", "Potato masher"],
    },
    "Best Chocolate Chip Cookies": {
        "prep": 30, "calories": 180,
        "nutrition": nutrition(8, 4, 0.1, 20, 120, 25, 1, 16, 14, 2),
        "tags": ["Halal", "Vegetarian"],
        "tools": ["Oven", "Mixing bowl", "Baking sheet"],
    },
    "Chicken Caesar Salad": {
        "prep": 25, "calories": 440,
        "nutrition": nutrition(29, 7, 0.1, 95, 980, 17, 4, 4, 1, 30),
        "tags": ["Halal"],
        "tools": ["Chef's knife", "Mixing bowl", "Frying pan"],
    },
    "Chicken Katsu Curry": {
        "prep": 50, "calories": 680,
        "nutrition": nutrition(25, 5, 0.2, 135, 980, 77, 5, 7, 1, 34),
        "tags": [],
        "tools": ["Stove", "Frying pan", "Large pot"],
    },
    "Chicken Machboos": {
        "prep": 75, "calories": 760,
        "nutrition": nutrition(29, 7, 0.1, 110, 740, 82, 4, 6, 2, 39),
        "tags": ["Halal", "Gluten-free", "Dairy-free"],
        "tools": ["Stove", "Large pot"],
    },
    "Colorful Red Quinoa Not So Tabbouleh Salad": {
        "prep": 30, "calories": 320,
        "nutrition": nutrition(13, 1.7, 0, 0, 380, 42, 7, 4, 0, 9),
        "tags": ["Halal", "Vegan", "Vegetarian", "Gluten-free", "Dairy-free"],
        "tools": ["Stove", "Saucepan", "Chef's knife", "Mixing bowl"],
    },
    "Easy Baked Spaghetti": {
        "prep": 70, "calories": 620,
        "nutrition": nutrition(24, 9, 0.3, 80, 850, 68, 5, 10, 4, 30),
        "tags": ["Halal"],
        "tools": ["Stove", "Large pot", "Baking dish", "Oven"],
    },
    "Easy Tabouleh": {
        "prep": 20, "calories": 280,
        "nutrition": nutrition(14, 2, 0, 0, 420, 32, 7, 4, 0, 6),
        "tags": ["Halal", "Vegan", "Vegetarian", "Dairy-free"],
        "tools": ["Chef's knife", "Mixing bowl"],
    },
    "Egg Tart": {
        "prep": 55, "calories": 200,
        "nutrition": nutrition(11, 6, 0.2, 90, 120, 22, 1, 14, 13, 4),
        "tags": ["Halal", "Vegetarian"],
        "tools": ["Oven", "Mixing bowl", "Whisk", "Tart tins"],
    },
    "Foul Medames": {
        "prep": 15, "calories": 330,
        "nutrition": nutrition(14, 2, 0, 0, 470, 40, 10, 4, 0, 13),
        "tags": ["Halal", "Vegan", "Vegetarian", "Gluten-free", "Dairy-free"],
        "tools": ["Stove", "Saucepan"],
    },
    "Hummus": {
        "prep": 15, "calories": 240,
        "nutrition": nutrition(15, 2.1, 0, 0, 330, 20, 5, 1.5, 0, 7),
        "tags": ["Halal", "Vegan", "Vegetarian", "Gluten-free", "Dairy-free"],
        "tools": ["Food processor"],
    },
    "Lebanese Lentil Soup": {
        "prep": 45, "calories": 330,
        "nutrition": nutrition(9, 1.2, 0, 0, 680, 48, 13, 7, 0, 17),
        "tags": ["Gluten-free", "Dairy-free"],
        "tools": ["Stove", "Large pot", "Blender"],
    },
    "Loaded Veggie Omelet": {
        "prep": 20, "calories": 340,
        "nutrition": nutrition(22, 8, 0.5, 360, 720, 10, 3, 5, 0, 23),
        "tags": ["Halal", "Vegetarian", "Gluten-free"],
        "tools": ["Stove", "Frying pan", "Mixing bowl"],
    },
    "Mango Fried Rice": {
        "prep": 30, "calories": 460,
        "nutrition": nutrition(12, 2, 0, 0, 700, 79, 5, 14, 7, 9),
        "tags": ["Halal", "Dairy-free"],
        "tools": ["Stove", "Wok"],
    },
    "Margherita Pizza": {
        "prep": 90, "calories": 680,
        "nutrition": nutrition(28, 12, 0.6, 65, 1040, 75, 5, 6, 2, 31),
        "tags": ["Halal", "Vegetarian"],
        "tools": ["Oven", "Mixing bowl", "Baking sheet"],
    },
    "Mom's Mushroom Soup": {
        "prep": 35, "calories": 270,
        "nutrition": nutrition(17, 10, 0.3, 55, 690, 21, 3, 6, 1, 7),
        "tags": ["Halal"],
        "tools": ["Stove", "Large pot", "Blender"],
    },
    "Mujaddara": {
        "prep": 55, "calories": 520,
        "nutrition": nutrition(18, 2.5, 0, 0, 520, 77, 11, 6, 0, 15),
        "tags": ["Halal", "Vegan", "Vegetarian", "Gluten-free", "Dairy-free"],
        "tools": ["Stove", "Saucepan", "Frying pan"],
    },
    "Overnight Oatmeal": {
        "prep": 10, "calories": 370,
        "nutrition": nutrition(10, 2, 0, 5, 280, 58, 9, 18, 10, 15),
        "tags": ["Halal", "Vegetarian"],
        "tools": ["Mixing bowl", "Refrigerator"],
    },
    "Pancakes": {
        "prep": 25, "calories": 280,
        "nutrition": nutrition(9, 2.5, 0.2, 75, 520, 42, 2, 12, 9, 7),
        "tags": ["Halal", "Vegetarian"],
        "tools": ["Stove", "Frying pan", "Mixing bowl", "Whisk"],
    },
    "Ratatouille": {
        "prep": 60, "calories": 240,
        "nutrition": nutrition(12, 2, 0, 0, 480, 25, 8, 14, 0, 5),
        "tags": ["Halal", "Vegetarian"],
        "tools": ["Oven", "Baking dish", "Chef's knife"],
    },
    "Ridiculously Easy Gourmet Tuna Sandwich": {
        "prep": 15, "calories": 560,
        "nutrition": nutrition(29, 5, 0.1, 65, 980, 44, 4, 6, 4, 28),
        "tags": ["Halal", "Pescatarian", "Dairy-free"],
        "tools": ["Chef's knife", "Mixing bowl"],
    },
    "Shrimp Fried Rice": {
        "prep": 30, "calories": 490,
        "nutrition": nutrition(15, 3, 0, 190, 900, 64, 4, 5, 2, 25),
        "tags": ["Halal", "Pescatarian", "Dairy-free"],
        "tools": ["Stove", "Wok"],
    },
    "Smash Burger": {
        "prep": 25, "calories": 760,
        "nutrition": nutrition(45, 18, 1.5, 135, 1150, 42, 3, 8, 5, 40),
        "tags": ["Halal"],
        "tools": ["Stove", "Skillet", "Toaster"],
    },
    "Sweet-N-Smoky Salmon With Ginger Mahogany Rice": {
        "prep": 40, "calories": 560,
        "nutrition": nutrition(20, 4, 0, 95, 650, 58, 4, 7, 3, 34),
        "tags": ["Halal", "Pescatarian", "Gluten-free", "Dairy-free"],
        "tools": ["Oven", "Baking sheet", "Saucepan"],
    },
    "Winter Fattoush Salad": {
        "prep": 25, "calories": 290,
        "nutrition": nutrition(12, 1.5, 0, 0, 530, 36, 7, 5, 0, 7),
        "tags": ["Halal", "Vegan", "Vegetarian", "Dairy-free"],
        "tools": ["Chef's knife", "Mixing bowl", "Oven"],
    },
}


class Command(BaseCommand):
    help = "Add complete per-serving nutrition, preparation time, diet tags, and tools to every recipe."

    @transaction.atomic
    def handle(self, *args, **options):
        recipes_by_title = {recipe.title: recipe for recipe in Recipe.objects.all()}
        missing = sorted(set(recipes_by_title) - set(RECIPE_METADATA))
        stale = sorted(set(RECIPE_METADATA) - set(recipes_by_title))
        if missing or stale:
            messages = []
            if missing:
                messages.append("missing metadata for: " + ", ".join(missing))
            if stale:
                messages.append("recipes not found: " + ", ".join(stale))
            raise CommandError("; ".join(messages))

        tag_names = {tag for data in RECIPE_METADATA.values() for tag in data["tags"]}
        tool_names = {tool for data in RECIPE_METADATA.values() for tool in data["tools"]}
        tags = {name: DietTag.objects.get_or_create(name=name)[0] for name in tag_names}
        tools = {name: Tool.objects.get_or_create(name=name)[0] for name in tool_names}

        for title, data in RECIPE_METADATA.items():
            recipe = recipes_by_title[title]
            profile = data["nutrition"]
            if set(profile) != set(NUTRITION_KEYS):
                raise CommandError(f"{title} does not have every nutrition field.")
            recipe.prep_time_min = data["prep"]
            recipe.calories_per_serving = data["calories"]
            recipe.nutrition = profile
            recipe.save(update_fields=["prep_time_min", "calories_per_serving", "nutrition"])
            recipe.diet_tags.set(tags[name] for name in data["tags"])
            recipe.required_tools.set(tools[name] for name in data["tools"])

        self.stdout.write(self.style.SUCCESS(
            f"Enriched {len(RECIPE_METADATA)} recipes with complete nutrition and cooking metadata."
        ))
