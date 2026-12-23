from decimal import Decimal
from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.test import TestCase

from .models import Ingredient, Recipe, RecipeIngredient, StoreProduct, SuperMarket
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
