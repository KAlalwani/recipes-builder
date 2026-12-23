import re


INGREDIENT_ALIASES = {
    "all purpose flour": "All-purpose flour",
    "asafoetida": "Asafetida",
    "asafetida": "Asafetida",
    "apples": "Apple",
    "apple cider": "Vinegar",
    "apple cider vinegar": "Vinegar",
    "basil leaves": "Basil",
    "black pepper": "Black pepper",
    "black peppercorns": "Black pepper",
    "baby bella mushroom": "Mushrooms",
    "baby bella mushrooms": "Mushrooms",
    "beef chuck cubes": "Beef cubes",
    "beef chuck cube": "Beef cubes",
    "beef stock": "Beef cubes",
    "big of bread": "Loaf of bread",
    "bread loaf": "Loaf of bread",
    "bulb of onions": "Onion",
    "cayenne": "Cayenne pepper",
    "cinnamon stick": "Cinnamon",
    "cold butter": "Butter",
    "cooking spoon of olive oil": "Olive oil",
    "cumin seeds": "Cumin",
    "coriander seed": "Coriander",
    "coriander seeds": "Coriander",
    "crushed tomatoes": "Tomato",
    "cucumbers": "Cucumber",
    "drizzle of olive oil": "Olive oil",
    "eggs": "Egg",
    "eggs whisked": "Egg",
    "extra virgin olive oil": "Olive oil",
    "flat leaf parsley": "Parsley",
    "flat leaf parsley leaves": "Parsley",
    "flour": "All-purpose flour",
    "fresh basil": "Basil",
    "fresh banana": "Banana",
    "fresh coriander": "Coriander",
    "fresh ginger": "Ginger",
    "fresh mint": "Mint",
    "fresh mozzarella": "Mozzarella",
    "fresh parsley": "Parsley",
    "fresh tomatoes": "Tomato",
    "frozen banana": "Banana",
    "frozen berries": "Berries",
    "frozen mango": "Mango",
    "frozen unsweetened acai": "Acai",
    "garlic clove": "Garlic",
    "garlic cloves": "Garlic",
    "garlic powder": "Garlic",
    "ginger root": "Ginger",
    "ground beef (20% fat)": "Ground beef",
    "ground black pepper": "Black pepper",
    "ground cardamom": "Cardamom",
    "ground cinnamon": "Cinnamon",
    "ground cloves": "Cloves",
    "ground coriander": "Coriander",
    "ground cumin": "Cumin",
    "ground ginger": "Ginger",
    "ground nutmeg": "Nutmeg",
    "ground pepper": "Black pepper",
    "ground star anise": "Star anise",
    "ground sumac": "Sumac",
    "ground turmeric": "Turmeric",
    "half & half": "Half-and-half",
    "instant yeast": "Yeast",
    "juice of lemon": "Lemon",
    "lemon juice": "Lemon",
    "lemon juice from a lemon": "Lemon",
    "minced beef": "Ground beef",
    "mushroom": "Mushrooms",
    "mushrooms": "Mushrooms",
    "onions": "Onion",
    "orange zest": "Orange",
    "parsley": "Parsley",
    "pepper": "Black pepper",
    "pita breads": "Pita bread",
    "potatoes": "Potato",
    "red wine vinegar": "Vinegar",
    "ripe avocado": "Avocado",
    "salt & pepper": "Salt and pepper",
    "shrimps": "Shrimp",
    "tomatoes": "Tomato",
    "tumeric": "Turmeric",
    "vanilla (alcohol-free)": "Vanilla",
    "vanilla extract": "Vanilla",
    "vanilla": "Vanilla",
    "vinegar": "Vinegar",
    "yeast": "Yeast",
    "zucchinis": "Zucchini",
    "whole black peppercorns": "Black pepper",
    "hing": "Asafetida",
}

WATER_INGREDIENT_NAMES = {
    "water",
    "boiling water",
    "cold water",
    "hot water",
    "ice water",
    "lukewarm water",
    "room temperature water",
    "warm water",
}

INGREDIENT_PREPARATIONS = {
    "apple cider": "cider",
    "apple cider vinegar": "apple cider vinegar",
    "baby bella mushroom": "baby bella",
    "baby bella mushrooms": "baby bella",
    "beef chuck cubes": "chuck, cubed",
    "beef stock": "stock",
    "big of bread": "large loaf",
    "bread loaf": "loaf",
    "cayenne": "ground",
    "cinnamon stick": "whole",
    "cold butter": "cold",
    "coriander seed": "whole",
    "coriander seeds": "whole",
    "crushed tomatoes": "crushed",
    "flat leaf parsley": "fresh",
    "flat leaf parsley leaves": "fresh",
    "fresh basil": "fresh",
    "fresh banana": "fresh",
    "fresh coriander": "fresh",
    "fresh ginger": "fresh",
    "fresh mint": "fresh",
    "fresh mozzarella": "fresh",
    "fresh parsley": "fresh",
    "fresh tomatoes": "fresh",
    "frozen banana": "frozen",
    "frozen berries": "frozen",
    "frozen mango": "frozen",
    "frozen unsweetened acai": "frozen, unsweetened",
    "garlic clove": "clove",
    "garlic cloves": "clove",
    "garlic powder": "powdered",
    "ginger root": "fresh",
    "ground beef (20% fat)": "20% fat",
    "black peppercorns": "whole",
    "ground black pepper": "ground",
    "ground cardamom": "ground",
    "ground cinnamon": "ground",
    "ground cloves": "ground",
    "ground coriander": "ground",
    "ground cumin": "ground",
    "ground ginger": "ground",
    "ground nutmeg": "ground",
    "ground pepper": "ground",
    "ground star anise": "ground",
    "ground sumac": "ground",
    "ground turmeric": "ground",
    "instant yeast": "instant",
    "juice of lemon": "juiced",
    "lemon juice": "juiced",
    "lemon juice from a lemon": "juiced",
    "minced beef": "minced",
    "orange zest": "zested",
    "red wine vinegar": "red wine vinegar",
    "ripe avocado": "ripe",
    "vanilla (alcohol-free)": "alcohol-free",
    "vanilla extract": "extract",
    "whole black peppercorns": "whole",
}

CANONICAL_PREPARATIONS = {
    "Basil": "fresh",
    "Black pepper": "ground",
    "Cayenne pepper": "ground",
    "Cinnamon": "ground",
    "Ground beef": "ground",
    "Ginger": "fresh",
    "Nutmeg": "ground",
    "Parsley": "fresh",
    "Turmeric": "ground",
}


def canonical_ingredient_name(name):
    normalized = name.strip()
    return INGREDIENT_ALIASES.get(normalized.casefold(), normalized)


def preparation_from_name(name):
    normalized = name.strip().casefold()
    if normalized in INGREDIENT_PREPARATIONS:
        return INGREDIENT_PREPARATIONS[normalized]
    canonical_preparation = next(
        (
            preparation
            for ingredient_name, preparation in CANONICAL_PREPARATIONS.items()
            if ingredient_name.casefold() == normalized
        ),
        "",
    )
    if canonical_preparation:
        return canonical_preparation

    if re.search(r"\b\d+(?:\.\d+)?%\s*fat\b", normalized):
        return re.search(r"\b\d+(?:\.\d+)?%\s*fat\b", normalized).group(0)
    if "frozen" in normalized:
        return "frozen, unsweetened" if "unsweetened" in normalized else "frozen"
    if re.search(r"\bzest(?:ed)?\b", normalized):
        return "zested"
    if re.search(r"\bjuice\b", normalized):
        return "juiced"
    if re.search(r"\bground\b", normalized):
        return "ground"
    if re.search(r"\bwhole\b|\bseeds?\b|\bsticks?\b", normalized):
        return "whole"
    if re.search(r"\bfresh\b|\bbasil leaves\b", normalized):
        return "fresh"
    return ""


def is_water_ingredient(name):
    return name.strip().casefold() in WATER_INGREDIENT_NAMES


def ingredient_details(ingredient):
    labels = [
        ingredient.get("nameClean"),
        ingredient.get("name"),
        ingredient.get("originalName"),
        ingredient.get("original"),
    ]
    labels = [str(label).strip() for label in labels if label]
    name = next(
        (label for label in labels if label.casefold() in INGREDIENT_ALIASES),
        labels[0] if labels else "",
    )
    preparation = next(
        (preparation_from_name(label) for label in labels if preparation_from_name(label)),
        "",
    )
    return canonical_ingredient_name(name), preparation
