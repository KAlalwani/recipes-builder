from django.core.management.base import BaseCommand

from main_app.models import Ingredient

# (name, category, base unit). Existing ingredients are left untouched.
COMMON = [
    # spices & seasonings
    *[(n, "spice", "g") for n in [
        "Salt", "Black pepper", "Ground cumin", "Ground coriander", "Ground turmeric", "Paprika",
        "Cinnamon stick", "Ground cinnamon", "Cardamom", "Cloves", "Nutmeg", "Saffron", "Chili powder",
        "Cayenne pepper", "Garam masala", "Baharat (Arabic seven spice)", "Sumac", "Za'atar", "Curry powder",
        "Dried oregano", "Dried thyme", "Bay leaves", "Dried mint", "Ground ginger", "Garlic powder",
        "Onion powder", "Cumin seeds", "Coriander seeds", "Fenugreek",
    ]],
    ("Dried lime (loomi)", "spice", "pc"),
    # herbs
    *[(n, "herb", "g") for n in [
        "Fresh parsley", "Fresh coriander", "Fresh mint", "Basil", "Dill", "Rosemary", "Thyme", "Chives",
    ]],
    # vegetables
    *[(n, "vegetable", "g") for n in [
        "Onion", "Garlic", "Ginger", "Tomato", "Potato", "Sweet potato", "Carrot", "Cucumber", "Bell pepper",
        "Zucchini", "Eggplant", "Cabbage", "Lettuce", "Spinach", "Cauliflower", "Broccoli", "Okra",
        "Mushrooms", "Green chili", "Pumpkin", "Corn", "Green beans", "Spring onions", "Celery", "Beetroot",
    ]],
    # fruits
    *[(n, "fruit", "g") for n in ["Apple", "Banana", "Dates", "Grapes", "Watermelon", "Raisins", "Strawberries",
                                  "Dried apricots"]],
    *[(n, "fruit", "pc") for n in ["Lemon", "Lime", "Orange", "Avocado", "Pomegranate", "Mango"]],
    # meat & seafood
    *[(n, "meat", "g") for n in [
        "Chicken thighs, boneless", "Chicken breast", "Whole chicken", "Chicken drumsticks", "Minced beef",
        "Beef cubes", "Lamb shoulder", "Lamb chops", "Minced lamb",
    ]],
    *[(n, "seafood", "g") for n in ["Shrimp", "Salmon fillet", "Hammour (grouper) fillet", "White fish fillet",
                                    "Canned tuna", "Canned sardines"]],
    # dairy & eggs
    ("Milk", "dairy", "ml"), ("Heavy cream", "dairy", "ml"), ("Egg", "dairy", "pc"),
    *[(n, "dairy", "g") for n in ["Butter", "Plain yogurt", "Labneh", "Cream cheese", "Feta cheese",
                                  "Halloumi", "Ghee", "Cheddar cheese"]],
    # grains, legumes
    *[(n, "grain", "g") for n in ["Basmati rice", "Short-grain rice", "Spaghetti", "Vermicelli", "Couscous",
                                  "Bulgur", "Freekeh", "Rolled oats", "Quinoa"]],
    *[(n, "legume", "g") for n in ["Brown lentils", "Red lentils", "Canned chickpeas, drained", "Dried chickpeas",
                                   "Canned fava beans", "Kidney beans", "White beans", "Black-eyed peas"]],
    # oils, baking, nuts
    *[(n, "oil", "ml") for n in ["Vegetable oil", "Olive oil", "Sunflower oil", "Coconut oil", "Sesame oil"]],
    *[(n, "baking", "g") for n in ["All-purpose flour", "Sugar", "Brown sugar", "Baking powder", "Baking soda",
                                   "Yeast", "Cornstarch", "Honey", "Date syrup", "Cocoa powder"]],
    ("Vanilla extract", "baking", "ml"),
    *[(n, "nuts", "g") for n in ["Almonds", "Walnuts", "Pistachios", "Cashews", "Pine nuts", "Sesame seeds",
                                 "Peanuts"]],
    # condiments, bakery, pantry
    *[(n, "condiment", "g") for n in ["Tahini", "Tomato paste", "Mustard", "Mayonnaise", "Ketchup"]],
    *[(n, "condiment", "ml") for n in ["Soy sauce", "Vinegar", "Pomegranate molasses", "Hot sauce"]],
    *[(n, "bakery", "pc") for n in ["Pita bread", "Khubz (Arabic bread)", "Bread loaf", "Tortilla wraps"]],
    ("Lemon juice", "pantry", "ml"), ("Rose water", "pantry", "ml"), ("Coconut milk", "pantry", "ml"),
    ("Chicken stock", "pantry", "ml"), ("Canned tomatoes", "pantry", "g"), ("Tomato sauce", "pantry", "g"),
]


class Command(BaseCommand):
    help = "Add a catalogue of common ingredients, grouped by category (safe to re-run)."

    def handle(self, *args, **options):
        created = 0
        for name, category, unit in COMMON:
            _, was_created = Ingredient.objects.get_or_create(
                name__iexact=name, defaults={"name": name, "category": category, "base_unit": unit}
            )
            created += was_created
        self.stdout.write(self.style.SUCCESS(
            f"Added {created} new ingredients ({len(COMMON) - created} already existed)."
        ))
