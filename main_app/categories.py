"""Ingredient categories: one fixed list, plus a helper that maps messy names/aisles onto it."""
import re

CATEGORIES = [
    ("spice", "Spices & seasonings"),
    ("herb", "Herbs"),
    ("vegetable", "Vegetables"),
    ("fruit", "Fruits"),
    ("meat", "Meat & poultry"),
    ("seafood", "Seafood"),
    ("dairy", "Dairy & eggs"),
    ("grain", "Grains, rice & pasta"),
    ("legume", "Legumes"),
    ("oil", "Oils & fats"),
    ("baking", "Baking & sweeteners"),
    ("nuts", "Nuts & seeds"),
    ("condiment", "Sauces & condiments"),
    ("bakery", "Bread & bakery"),
    ("pantry", "Other pantry"),
]
CODES = {code for code, _ in CATEGORIES}

# Checked in order against the ingredient NAME; the first match wins.
NAME_RULES = [
    ("pantry", r"\b(stock|broth|bouillon|juice|coconut (milk|cream)|rose ?water|water)\b"),
    ("baking", r"\b(baking (powder|soda)|vanilla|yeast|cornstarch|corn ?flour|flour|sugar|honey|syrup|molasses|cocoa|chocolate|gelatin|sweetener)\b"),
    ("nuts", r"\b(nut butter|peanut|almond|walnut|pistachio|cashew|hazelnut|pecan|pine nuts?|sesame|sunflower seeds?|pumpkin seeds?|chia|flax)\b"),
    ("condiment", r"\b(tahini|tomato (paste|sauce|puree)|ketchup|mayonnaise|mustard|soy sauce|vinegar|hot sauce|pesto|pomegranate molasses|dressing|sauce|paste)\b"),
    ("spice", r"\b(cumin|turmeric|paprika|cinnamon|cardamom|cloves?|nutmeg|saffron|black pepper|white pepper|ground pepper|peppercorns?|chil+i (powder|flakes)|cayenne|garam masala|baharat|curry powder|allspice|sumac|za'?atar|fenugreek|mustard seeds?|salt|bay leaf|bay leaves|star anise|dried lime|loomi|ground|powder|seasoning|spice)\b"),
    ("herb", r"\b(parsley|cilantro|mint|basil|dill|rosemary|thyme|oregano|sage|chives|tarragon|fresh coriander|coriander leaves)\b"),
    ("seafood", r"\b(fish|salmon|tuna|shrimps?|prawns?|cod|sardines?|anchov(y|ies)|crab|lobster|squid|hammour|grouper|mackerel|trout)\b"),
    ("meat", r"\b(chicken|beef|lamb|mutton|turkey|veal|sausages?|bacon|mince|minced|steak|ham|ribs|drumsticks?|meatballs?)\b"),
    ("dairy", r"\b(milk|cheese|yogh?urt|butter|cream|ghee|labneh|eggs?|halloumi|feta|paneer)\b"),
    ("vegetable", r"\b(green|string|french|runner) beans?\b"),
    ("legume", r"\b(lentils?|chickpeas?|fava|beans?|black-eyed peas?|hummus)\b"),
    ("grain", r"\b(rice|pasta|vermicelli|noodles?|spaghetti|couscous|bulgur|freekeh|oats?|quinoa|barley|wheat|semolina|macaroni|penne)\b"),
    ("oil", r"\b(oil|shortening)\b"),
    ("bakery", r"\b(bread|pita|tortilla|naan|buns?|flatbread|khubz|pastry|phyllo|filo|dough|wraps?)\b"),
    ("fruit", r"\b(apples?|bananas?|lemons?|limes?|oranges?|grapes?|mango(es)?|dates?|figs?|pomegranates?|berries|strawberr(y|ies)|peach(es)?|pears?|melon|watermelon|pineapple|avocados?|raisins?|apricots?|coconut)\b"),
    ("vegetable", r"\b(onions?|garlic|ginger|tomato(es)?|potato(es)?|carrots?|cucumbers?|peppers?|zucchini|courgettes?|eggplants?|aubergines?|cabbage|lettuce|spinach|broccoli|cauliflower|celery|leeks?|mushrooms?|pumpkin|okra|beet(root)?s?|radish(es)?|corn|peas|chil+i(es)?|scallions?|spring onions?|squash|kale|turnips?)\b"),
]

# Fallback: Spoonacular "aisle" text (lowercase contains), checked in order.
AISLE_RULES = [
    ("spice", "spices"),
    ("meat", "meat"),
    ("seafood", "seafood"),
    ("dairy", "milk"),
    ("dairy", "cheese"),
    ("grain", "pasta"),
    ("grain", "cereal"),
    ("oil", "oil"),
    ("baking", "baking"),
    ("nuts", "nuts"),
    ("bakery", "bread"),
    ("bakery", "bakery"),
    ("condiment", "condiments"),
    ("vegetable", "produce"),
]


def normalize_category(raw, name=""):
    """Return one of CODES. Keeps an already-valid category (except the catch-all 'pantry'),
    otherwise decides from the ingredient name, then from the aisle text, else 'pantry'."""
    raw = (raw or "").strip()
    if raw == "eggs":
        return "dairy"
    if raw in CODES and raw != "pantry":
        return raw
    text = (name or "").lower()
    for code, pattern in NAME_RULES:
        if re.search(pattern, text):
            return code
    aisle = raw.lower()
    for code, needle in AISLE_RULES:
        if needle in aisle:
            return code
    return "pantry"
