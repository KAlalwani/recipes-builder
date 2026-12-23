"""Print the top 3 Spoonacular matches for each dish.

Run:  pip install requests
      set SPOONACULAR_API_KEY in your environment
      python find_recipes.py
"""
import os
import time

import requests

API_KEY = os.environ["SPOONACULAR_API_KEY"]
URL = "https://api.spoonacular.com/recipes/complexSearch"

DISHES = [
    "avocado toast", "oatmeal", "omelet", "pancakes", "tuna sandwich",
    "katsu curry", "fried rice", "salmon rice", "shrimp rice",
    "beef stew mashed potatoes", "margherita pizza", "ratatouille",
    "smash burger", "spaghetti", "steak", "apple pie",
    "chocolate chip cookies", "egg tart", "acai bowl", "caesar salad",
    "mushroom soup",
]

for dish in DISHES:
    response = requests.get(
        URL,
        headers={"x-api-key": API_KEY},
        params={
            "query": dish,
            "number": 3,
            "instructionsRequired": True,
            "addRecipeInformation": True,
        },
        timeout=20,
    )
    if response.status_code == 402:
        print("Daily quota used up. Try again after midnight UTC.")
        break
    response.raise_for_status()

    print(f"\n{dish.upper()}")
    results = response.json()["results"]
    if not results:
        print("  No match. Add it to your own recipe table.")
    for r in results:
        print(f"  {r['id']}  {r['title']}  {r.get('sourceUrl', '')}")

    time.sleep(1.1)  # free plan allows 1 request per second
