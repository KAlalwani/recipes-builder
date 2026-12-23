from decimal import Decimal
from io import StringIO
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

from .models import Ingredient, Recipe, RecipeIngredient, RecipeStep, StoreProduct, SuperMarket
from .services import build_grocery_list, generate_plan, swap_recipe


class GeneratedPlanPageTests(TestCase):
    def test_dashboard_and_generated_plan_have_separate_templates(self):
        user = get_user_model().objects.create_user(username="planner", password="test-password")
        self.client.force_login(user)

        form_response = self.client.get("/dashboard/")
        result_response = self.client.get("/plan-generated/")

        self.assertTemplateUsed(form_response, "dashboard.html")
        self.assertContains(form_response, 'id="plan-form"')
        self.assertNotContains(form_response, 'id="plan-result"')
        self.assertTemplateUsed(result_response, "plan_generated.html")
        self.assertContains(result_response, 'id="plan-result"')
        self.assertNotContains(result_response, 'id="plan-form"')


class DailyCaloriesPlanTests(TestCase):
    def setUp(self):
        self.supermarket = SuperMarket.objects.create(name="Test Market")

    def create_recipe(self, title, meal_type, calories):
        return Recipe.objects.create(
            title=title,
            meal_type=meal_type,
            servings=1,
            calories_per_serving=calories,
        )

    def test_generation_caps_total_calories_per_day_and_skips_unknown_calories(self):
        breakfast = self.create_recipe("Known breakfast", "breakfast", 300)
        self.create_recipe("Unknown breakfast", "breakfast", None)
        self.create_recipe("Lunch", "lunch", 250)

        plan = generate_plan(
            supermarket=self.supermarket,
            meal_types=["breakfast", "lunch"],
            max_calories_per_day=500,
            seed=1,
        )

        meals = {meal["slot"]: meal["recipe"] for meal in plan["days"][0]["meals"]}
        self.assertEqual(meals["breakfast"]["id"], breakfast.id)
        self.assertIsNone(meals["lunch"])
        self.assertTrue(any("daily calorie maximum" in note for note in plan["notes"]))
        self.assertIn(
            "Recipes without calorie information are excluded when a daily maximum is set.",
            plan["notes"],
        )

    def test_swap_respects_remaining_daily_calories(self):
        current = self.create_recipe("Current breakfast", "breakfast", 200)
        lunch = self.create_recipe("Lunch", "lunch", 250)
        allowed = self.create_recipe("Allowed replacement", "breakfast", 200)
        self.create_recipe("Over-limit replacement", "breakfast", 300)
        plan = {
            "days": [{
                "day": 1,
                "calories_per_serving": 450,
                "meals": [
                    {"slot": "breakfast", "recipe": {"id": current.id, "calories_per_serving": 200}},
                    {"slot": "lunch", "recipe": {"id": lunch.id, "calories_per_serving": 250}},
                ],
            }],
            "grocery_list": [],
            "unpriced": [],
            "notes": [],
        }

        updated = swap_recipe(
            plan=plan,
            day=1,
            slot="breakfast",
            supermarket=self.supermarket,
            max_calories_per_day=500,
            seed=1,
        )

        self.assertEqual(updated["days"][0]["meals"][0]["recipe"]["id"], allowed.id)


class RecipeIngredientFilterTests(TestCase):
    def test_excluded_ingredient_ids_match_exact_ingredients(self):
        peanut = Ingredient.objects.create(name="Peanut")
        peanut_oil = Ingredient.objects.create(name="Peanut oil")
        contains_peanut = Recipe.objects.create(title="Peanut dish", meal_type="snack")
        uses_peanut_oil = Recipe.objects.create(title="Peanut oil dish", meal_type="snack")
        RecipeIngredient.objects.create(recipe=contains_peanut, ingredient=peanut, quantity="1")
        RecipeIngredient.objects.create(recipe=uses_peanut_oil, ingredient=peanut_oil, quantity="1")

        response = self.client.get(
            "/api/recipes/",
            {"exclude_ingredient_ids": str(peanut.id)},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual([recipe["id"] for recipe in response.json()], [uses_peanut_oil.id])

    def test_invalid_excluded_ingredient_id_returns_validation_error(self):
        response = self.client.get("/api/recipes/?exclude_ingredient_ids=not-an-id")

        self.assertEqual(response.status_code, 400)
        self.assertIn("exclude_ingredient_ids", response.json())


class StockAmountComparisonTests(TestCase):
    def test_remaining_stock_amount_is_subtracted_from_grocery_need(self):
        supermarket = SuperMarket.objects.create(name="Stock test market")
        ingredient = Ingredient.objects.create(name="Test flour")
        recipe = Recipe.objects.create(title="Flour recipe", meal_type="breakfast")
        RecipeIngredient.objects.create(recipe=recipe, ingredient=ingredient, quantity="500", unit="g")
        product = StoreProduct.objects.create(
            supermarket=supermarket,
            ingredient=ingredient,
            product_name="Flour pack",
            pack_size="1000",
            pack_unit="g",
        )
        prices = {
            ingredient.id: [(product, Decimal("1.000"), Decimal("1000"), "g", False)],
        }
        for packs, expected_in_stock, expected_to_buy in [
            ("0", 0, 1),
            ("0.25", 250, 1),
            ("1", 1000, 0),
        ]:
            with self.subTest(packs=packs):
                stock = {
                    ingredient.id: [
                        SimpleNamespace(
                            packs=Decimal(packs),
                            pack_size=Decimal("1000"),
                            pack_unit="g",
                        ),
                    ],
                }
                lines, _, _ = build_grocery_list([recipe], 1, prices, stock)

                self.assertEqual(lines[0]["in_stock"], expected_in_stock)
                self.assertEqual(lines[0]["packs"], expected_to_buy)


class SeedCustomRecipesTests(TestCase):
    def test_command_seeds_recipes_idempotently_and_maps_piece_units(self):
        call_command("seed_custom_recipes", stdout=StringIO())
        call_command("seed_custom_recipes", stdout=StringIO())

        recipes = Recipe.objects.filter(source=Recipe.Source.CUSTOM)
        self.assertEqual(recipes.count(), 7)

        avocado_toast = recipes.get(title="Avocado Toast")
        avocado = RecipeIngredient.objects.get(recipe=avocado_toast, quantity=Decimal("1"), unit="pc")
        self.assertEqual(avocado.quantity, Decimal("1"))
        self.assertEqual(avocado.unit, "pc")
        self.assertEqual(RecipeStep.objects.filter(recipe=avocado_toast).count(), 3)

        katsu = recipes.get(title="Chicken Katsu Curry")
        eggs = RecipeIngredient.objects.get(recipe=katsu, ingredient__name__in=["Eggs", "Egg"])
        self.assertEqual(eggs.quantity, Decimal("2"))
        self.assertEqual(eggs.unit, "pc")


class ImportSpoonacularByIdTests(TestCase):
    @patch("main_app.management.commands.import_spoonacular.requests.get")
    def test_exact_id_import_omits_flagged_ingredients_and_steps(self, mock_get):
        def recipe(recipe_id, title, ingredients, steps):
            return {
                "id": recipe_id,
                "title": title,
                "servings": 1,
                "extendedIngredients": [
                    {
                        "id": ingredient_id,
                        "name": name,
                        "nameClean": name,
                        "amount": 1,
                        "measures": {"metric": {"amount": 1, "unitShort": "g"}},
                    }
                    for ingredient_id, name in ingredients
                ],
                "analyzedInstructions": [{
                    "steps": [
                        {"step": text, "ingredients": ingredient_refs}
                        for text, ingredient_refs in steps
                    ],
                }],
            }

        payloads = [
            recipe(633089, "Autumn Apple Pie", [(1, "Grand Marnier"), (2, "rum"), (3, "apples")], [
                ("Mix the rum into the filling.", [{"id": 2}]),
                ("Bake until golden.", []),
            ]),
            recipe(716311, "Mango Fried Rice", [(4, "seasoning cubes"), (5, "rice")], [
                ("Stir in the seasoning cubes.", [{"id": 4}]),
                ("Cook the rice.", []),
            ]),
            recipe(634898, "Best Chocolate Chip Cookies", [(6, "vanilla"), (7, "flour")], [
                ("Add vanilla and mix.", [{"id": 6}]),
                ("Bake the cookies.", []),
            ]),
        ]
        responses = []
        for payload in payloads:
            response = Mock(status_code=200, headers={})
            response.json.return_value = payload
            responses.append(response)
        mock_get.side_effect = responses

        with patch.dict("os.environ", {"SPOONACULAR_API_KEY": "test-key"}):
            call_command(
                "import_spoonacular",
                "--ids", "633089", "716311", "634898",
                stdout=StringIO(),
            )

        apple_pie = Recipe.objects.get(source="spoonacular", external_id="633089")
        self.assertEqual(
            set(apple_pie.recipe_ingredients.values_list("ingredient__name", flat=True)),
            {"Apples"},
        )
        self.assertEqual(
            list(apple_pie.steps.values_list("text", flat=True)),
            ["Bake until golden."],
        )

        fried_rice = Recipe.objects.get(source="spoonacular", external_id="716311")
        self.assertEqual(
            set(fried_rice.recipe_ingredients.values_list("ingredient__name", flat=True)),
            {"Rice"},
        )
        cookies = Recipe.objects.get(source="spoonacular", external_id="634898")
        self.assertEqual(
            set(cookies.recipe_ingredients.values_list("ingredient__name", flat=True)),
            {"Flour"},
        )
