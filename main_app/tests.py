import csv
from pathlib import Path
from tempfile import TemporaryDirectory
from decimal import Decimal
from io import StringIO
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.contrib.staticfiles.finders import find
from django.test import TestCase
from django.templatetags.static import static

from .models import (
    DietTag,
    Ingredient,
    Price,
    Recipe,
    RecipeIngredient,
    RecipeStep,
    SavedPlan,
    StockItem,
    StoreProduct,
    SuperMarket,
    UserPreference,
    Tool,
)
from .recipe_images import CUSTOM_RECIPE_IMAGE_PATHS, SPOONACULAR_RECIPE_IMAGE_PATHS
from .management.commands.enrich_recipe_metadata import RECIPE_METADATA
from .serializers import (
    DietTagSerializer,
    IngredientSerializer,
    PlanRequestSerializer,
    RecipeIngredientSerializer,
    RecipeSerializer,
    SavedPlanListSerializer,
    SavedPlanSerializer,
    SuperMarketSerializer,
    ToolSerializer,
    UserPreferenceSerializer,
)
from .services import build_grocery_list, candidate_recipes, generate_plan, load_prices, swap_recipe


class GeneratedPlanPageTests(TestCase):
    def test_dashboard_and_generated_plan_have_separate_templates(self):
        user = get_user_model().objects.create_user(username="planner", password="test-password")
        self.client.force_login(user)

        form_response = self.client.get("/dashboard/")
        result_response = self.client.get("/plan-generated/")

        self.assertTemplateUsed(form_response, "dashboard.html")
        self.assertContains(form_response, 'id="plan-form"')
        self.assertContains(form_response, 'name="allow_unpriced" checked')
        self.assertNotContains(form_response, 'id="plan-result"')
        self.assertTemplateUsed(result_response, "plan_generated.html")
        self.assertContains(result_response, 'id="plan-result"')
        self.assertNotContains(result_response, 'id="plan-form"')


class RecipeDietMetadataTests(TestCase):
    def test_halal_vegetarian_filters_include_verified_recipes_and_exclude_flagged_ingredients(self):
        meal_types = {
            "Acai Bowl": "breakfast",
            "Autumn Apple Pie": "lunch",
            "Avocado Toast": "breakfast",
            "Balaleet": "breakfast",
            "Best Chocolate Chip Cookies": "lunch",
            "Easy Tabouleh": "dinner",
            "Egg Tart": "dessert",
            "Foul Medames": "breakfast",
            "Hummus": "snack",
            "Loaded Veggie Omelet": "breakfast",
            "Margherita Pizza": "dinner",
            "Mujaddara": "dinner",
            "Overnight Oatmeal": "breakfast",
            "Pancakes": "breakfast",
            "Ratatouille": "dinner",
            "Winter Fattoush Salad": "dinner",
        }
        recipes = {
            title: Recipe.objects.create(
                title=title,
                meal_type=meal_types.get(title, "lunch"),
                image_url="images/example.png",
            )
            for title in RECIPE_METADATA
        }
        call_command("enrich_recipe_metadata", stdout=StringIO())

        halal = DietTag.objects.get(name="Halal")
        vegetarian = DietTag.objects.get(name="Vegetarian")
        candidates = {
            candidate.title
            for candidate in candidate_recipes([halal.id, vegetarian.id], [], None, None)
        }

        self.assertIn("Acai Bowl", candidates)
        self.assertIn("Foul Medames", candidates)
        self.assertIn("Ratatouille", candidates)
        self.assertNotIn("Chicken Katsu Curry", candidates)
        self.assertNotIn("Lebanese Lentil Soup", candidates)
        self.assertNotIn("Mango Fried Rice", candidates)
        self.assertNotIn("Mom's Mushroom Soup", candidates)
        self.assertFalse(
            recipes["Lebanese Lentil Soup"].diet_tags.filter(
                name__in=["Halal", "Vegetarian", "Vegan"],
            ).exists()
        )
        plan = generate_plan(
            supermarket=SuperMarket.objects.create(name="Halal vegetarian plan store"),
            days=3,
            servings=2,
            meal_types=["breakfast", "lunch", "dinner"],
            diet_tag_ids=[halal.id, vegetarian.id],
            seed=1,
        )
        chosen = [
            meal["recipe"]
            for day in plan["days"]
            for meal in day["meals"]
        ]
        self.assertEqual(len(chosen), 9)
        self.assertTrue(all(recipe and recipe["image_url"] for recipe in chosen), chosen)


class PlanRequestDefaultsTests(TestCase):
    def test_api_includes_recipes_with_unpriced_ingredients_by_default(self):
        supermarket = SuperMarket.objects.create(name="Default plan store")
        serializer = PlanRequestSerializer(data={"supermarket": supermarket.id})

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertTrue(serializer.validated_data["allow_unpriced"])


class DailyCaloriesPlanTests(TestCase):
    def setUp(self):
        self.supermarket = SuperMarket.objects.create(name="Test Market")

    def create_recipe(self, title, meal_type, calories):
        return Recipe.objects.create(
            title=title,
            meal_type=meal_type,
            servings=1,
            calories_per_serving=calories,
            image_url="images/plates/snack_plates/acai.png",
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

    def test_generation_skips_recipes_without_images_and_includes_image_url(self):
        Recipe.objects.create(title="No photo", meal_type="breakfast")

        empty_plan = generate_plan(
            supermarket=self.supermarket,
            meal_types=["breakfast"],
            allow_unpriced=True,
            seed=1,
        )
        self.assertIsNone(empty_plan["days"][0]["meals"][0]["recipe"])
        self.assertNotIn("allow recipes with missing prices", empty_plan["notes"][0])

        with_photo = self.create_recipe("Has photo", "breakfast", 250)
        ingredient = Ingredient.objects.create(name="Unpriced breakfast ingredient")
        RecipeIngredient.objects.create(
            recipe=with_photo,
            ingredient=ingredient,
            quantity="1",
            unit="pc",
        )
        plan = generate_plan(
            supermarket=self.supermarket,
            meal_types=["breakfast"],
            seed=1,
        )

        recipe = plan["days"][0]["meals"][0]["recipe"]
        self.assertEqual(recipe["id"], with_photo.id)
        self.assertEqual(recipe["image_url"], static(with_photo.image_url))
        self.assertIn(ingredient.name, plan["unpriced"])

    def test_budget_prefers_lower_cost_meals_to_fill_more_slots(self):
        def create_priced_recipe(title, meal_type, cost):
            ingredient = Ingredient.objects.create(name=f"{title} ingredient")
            recipe = self.create_recipe(title, meal_type, None)
            RecipeIngredient.objects.create(
                recipe=recipe,
                ingredient=ingredient,
                quantity="1",
                unit="pc",
            )
            product = StoreProduct.objects.create(
                supermarket=self.supermarket,
                ingredient=ingredient,
                product_name=f"{title} pack",
                pack_size="1",
                pack_unit="pc",
            )
            Price.objects.create(store_product=product, prices_bd=Decimal(cost))
            return recipe

        expensive_breakfast = create_priced_recipe("Expensive breakfast", "breakfast", "9.000")
        affordable_breakfast = create_priced_recipe("Affordable breakfast", "breakfast", "2.000")
        lunch = create_priced_recipe("Lunch", "lunch", "8.000")

        plan = generate_plan(
            supermarket=self.supermarket,
            servings=1,
            meal_types=["breakfast", "lunch"],
            budget_bd=Decimal("10.000"),
            allow_unpriced=False,
            seed=1,
        )

        meals = {meal["slot"]: meal["recipe"] for meal in plan["days"][0]["meals"]}
        self.assertEqual(meals["breakfast"]["id"], affordable_breakfast.id)
        self.assertEqual(meals["lunch"]["id"], lunch.id)
        self.assertNotEqual(meals["breakfast"]["id"], expensive_breakfast.id)

    def test_plan_meal_includes_estimated_cost_per_serving(self):
        ingredient = Ingredient.objects.create(name="Costed ingredient")
        recipe = self.create_recipe("Costed breakfast", "breakfast", 300)
        recipe.servings = 2
        recipe.save(update_fields=["servings"])
        RecipeIngredient.objects.create(
            recipe=recipe,
            ingredient=ingredient,
            quantity="500",
            unit="g",
        )
        product = StoreProduct.objects.create(
            supermarket=self.supermarket,
            ingredient=ingredient,
            product_name="500g ingredient pack",
            pack_size="1000",
            pack_unit="g",
        )
        Price.objects.create(store_product=product, prices_bd=Decimal("4.000"))

        plan = generate_plan(
            supermarket=self.supermarket,
            servings=2,
            meal_types=["breakfast"],
            allow_unpriced=False,
            seed=1,
        )

        self.assertEqual(
            Decimal(plan["days"][0]["meals"][0]["recipe"]["estimated_cost_per_serving_bd"]),
            Decimal("1.000"),
        )
        self.assertEqual(
            Decimal(plan["days"][0]["meals"][0]["recipe"]["estimated_total_cost_bd"]),
            Decimal("2.000"),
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
    def test_placeholder_prices_remain_available_when_cross_store_estimates_are_disabled(self):
        supermarket = SuperMarket.objects.create(name="Own prices only")
        placeholder = SuperMarket.objects.create(name="Estimated (placeholder)")
        ingredient = Ingredient.objects.create(name="Fallback-priced ingredient")
        product = StoreProduct.objects.create(
            supermarket=placeholder,
            ingredient=ingredient,
            product_name="Estimated pack",
            pack_size="500",
            pack_unit="g",
        )
        Price.objects.create(store_product=product, prices_bd=Decimal("0.500"))

        prices = load_prices(supermarket, estimate_missing=False)

        self.assertIn(ingredient.id, prices)
        self.assertTrue(prices[ingredient.id][0][4])

    def test_remaining_stock_amount_is_subtracted_from_grocery_need(self):
        supermarket = SuperMarket.objects.create(
            name="Stock test market",
            image_url="images/supermarkets/stock-test.png",
        )
        ingredient = Ingredient.objects.create(
            name="Test flour",
            image_url="images/ingredients/test-flour.png",
        )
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
                self.assertEqual(
                    lines[0]["store_image_url"],
                    static("images/supermarkets/stock-test.png"),
                )
                self.assertEqual(
                    lines[0]["ingredient_image_url"],
                    static("images/ingredients/test-flour.png"),
                )


class ImportPricesTests(TestCase):
    def test_import_maps_aliases_and_reimport_does_not_duplicate_prices(self):
        canonical = Ingredient.objects.create(name="Cumin")
        duplicate = Ingredient.objects.create(name="Ground cumin")
        call_command("dedupe_ingredients", stdout=StringIO())
        self.assertFalse(Ingredient.objects.filter(pk=duplicate.pk).exists())

        with TemporaryDirectory() as directory:
            csv_path = Path(directory) / "prices.csv"
            with csv_path.open("w", newline="", encoding="utf-8") as csv_file:
                writer = csv.writer(csv_file)
                writer.writerow([
                    "supermarket", "ingredient", "product_name", "pack_size",
                    "pack_unit", "price_bd", "url",
                ])
                writer.writerow([
                    "Estimated (placeholder)", "Ground cumin", "Ground cumin 100 g",
                    "100", "g", "0.500", "",
                ])

            call_command("import_prices", str(csv_path), stdout=StringIO())
            call_command("import_prices", str(csv_path), stdout=StringIO())

        product = StoreProduct.objects.get(product_name="Ground cumin 100 g")
        self.assertEqual(product.ingredient_id, canonical.id)
        self.assertEqual(Price.objects.filter(store_product=product).count(), 1)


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
        self.assertEqual(
            avocado_toast.image_url,
            CUSTOM_RECIPE_IMAGE_PATHS["Avocado Toast"],
        )
        self.assertFalse(katsu.recipe_ingredients.filter(ingredient__name__iexact="water").exists())

        egg_tart = recipes.get(title="Egg Tart")
        butter = RecipeIngredient.objects.get(recipe=egg_tart, ingredient__name="Butter")
        vanilla = RecipeIngredient.objects.get(recipe=egg_tart, ingredient__name="Vanilla")
        self.assertEqual(butter.preparation, "cold")
        self.assertEqual(vanilla.preparation, "alcohol-free")

        acai_bowl = recipes.get(title="Acai Bowl")
        banana_preparations = set(
            acai_bowl.recipe_ingredients.filter(ingredient__name="Banana")
            .values_list("preparation", flat=True)
        )
        self.assertEqual(banana_preparations, {"frozen", "fresh"})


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
            {"Apple"},
        )
        self.assertEqual(
            apple_pie.image_url,
            SPOONACULAR_RECIPE_IMAGE_PATHS["633089"],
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
            {"All-purpose flour"},
        )

    @patch("main_app.management.commands.import_spoonacular.requests.get")
    def test_import_preserves_ingredient_preparation(self, mock_get):
        payload = {
            "id": 101,
            "title": "Cumin Test",
            "servings": 1,
            "extendedIngredients": [
                {
                    "id": 1,
                    "name": "ground cumin",
                    "nameClean": "cumin",
                    "originalName": "1 tsp ground cumin",
                    "amount": 1,
                    "measures": {"metric": {"amount": 1, "unitShort": "tsp"}},
                },
                {
                    "id": 2,
                    "name": "hot water",
                    "nameClean": "water",
                    "originalName": "1 cup hot water",
                    "amount": 1,
                    "measures": {"metric": {"amount": 1, "unitShort": "ml"}},
                },
            ],
        }
        response = Mock(status_code=200, headers={})
        response.json.return_value = payload
        mock_get.return_value = response

        with patch.dict("os.environ", {"SPOONACULAR_API_KEY": "test-key"}):
            call_command("import_spoonacular", "--ids", "101", stdout=StringIO())

        recipe = Recipe.objects.get(source="spoonacular", external_id="101")
        ingredient = recipe.recipe_ingredients.get()
        self.assertEqual(ingredient.ingredient.name, "Cumin")
        self.assertEqual(ingredient.preparation, "ground")
        self.assertEqual(RecipeIngredientSerializer(ingredient).data["preparation"], "ground")
        self.assertFalse(Ingredient.objects.filter(name__iexact="water").exists())


class DedupeIngredientTests(TestCase):
    def test_merge_updates_recipe_stock_product_and_preference_references(self):
        user = get_user_model().objects.create_user(username="ingredient-dedupe")
        canonical = Ingredient.objects.create(name="All-purpose flour", category="baking")
        duplicate = Ingredient.objects.create(name="Flour", category="baking")
        recipe = Recipe.objects.create(title="Flour test", meal_type="dinner")
        RecipeIngredient.objects.create(recipe=recipe, ingredient=canonical, quantity="100", unit="g")
        RecipeIngredient.objects.create(recipe=recipe, ingredient=duplicate, quantity="30", unit="g")
        RecipeIngredient.objects.create(recipe=recipe, ingredient=duplicate, quantity="1", unit="tsp")
        stock = StockItem.objects.create(
            user=user,
            ingredient=duplicate,
            packs="1",
            pack_size="500",
            pack_unit="g",
        )
        market = SuperMarket.objects.create(name="Ingredient dedupe market")
        product = StoreProduct.objects.create(
            supermarket=market,
            ingredient=duplicate,
            product_name="Flour",
            pack_size="500",
            pack_unit="g",
        )
        preference = UserPreference.objects.create(user=user)
        preference.excluded_ingredients.add(duplicate)

        call_command("dedupe_ingredients", stdout=StringIO())

        self.assertFalse(Ingredient.objects.filter(pk=duplicate.pk).exists())
        self.assertEqual(
            set(recipe.recipe_ingredients.values_list("ingredient_id", "quantity", "unit")),
            {
                (canonical.pk, Decimal("130"), "g"),
                (canonical.pk, Decimal("1"), "tsp"),
            },
        )
        stock.refresh_from_db()
        product.refresh_from_db()
        self.assertEqual(stock.ingredient_id, canonical.pk)
        self.assertEqual(product.ingredient_id, canonical.pk)
        self.assertEqual(list(preference.excluded_ingredients.all()), [canonical])

    def test_command_groups_spice_forms_preserves_status_and_removes_water(self):
        cumin = Ingredient.objects.create(name="Cumin")
        ground_cumin = Ingredient.objects.create(name="Ground cumin")
        cumin_seeds = Ingredient.objects.create(name="Cumin seeds")
        water = Ingredient.objects.create(name="Water")
        hot_water = Ingredient.objects.create(name="Hot water")
        recipe = Recipe.objects.create(title="Ingredient forms", meal_type="dinner")
        RecipeIngredient.objects.create(
            recipe=recipe, ingredient=cumin, quantity="1", unit="tsp",
        )
        RecipeIngredient.objects.create(
            recipe=recipe, ingredient=ground_cumin, quantity="2", unit="tsp",
        )
        RecipeIngredient.objects.create(
            recipe=recipe, ingredient=cumin_seeds, quantity="3", unit="tsp",
        )
        RecipeIngredient.objects.create(recipe=recipe, ingredient=water, quantity="1", unit="ml")
        RecipeIngredient.objects.create(recipe=recipe, ingredient=hot_water, quantity="2", unit="ml")

        call_command("dedupe_ingredients", stdout=StringIO())

        self.assertEqual(
            set(recipe.recipe_ingredients.values_list("ingredient__name", "preparation")),
            {("Cumin", ""), ("Cumin", "ground"), ("Cumin", "whole")},
        )
        self.assertFalse(Ingredient.objects.filter(name__in=["Water", "Hot water"]).exists())
        self.assertFalse(RecipeIngredient.objects.filter(ingredient__name__icontains="water").exists())


class RecipeImageTests(TestCase):
    def test_command_assigns_local_images_and_serializer_resolves_static_path(self):
        spoonacular_recipe = Recipe.objects.create(
            title="Oatmeal",
            source=Recipe.Source.SPOONACULAR,
            external_id="654271",
        )
        custom_recipe = Recipe.objects.create(title="Avocado Toast")
        machboos = Recipe.objects.create(title="Chicken Machboos")
        pancakes = Recipe.objects.create(
            title="Pancakes",
            source=Recipe.Source.SPOONACULAR,
            external_id="654495",
        )
        added_spoonacular_recipes = {
            external_id: Recipe.objects.create(
                title=title,
                source=Recipe.Source.SPOONACULAR,
                external_id=external_id,
            )
            for external_id, title in (
                ("639950", "Colorful Red Quinoa Not So Tabbouleh Salad"),
                ("642121", "Easy Tabouleh"),
                ("649405", "Lebanese Lentil Soup"),
                ("665378", "Winter Fattoush Salad"),
            )
        }
        smash_burger = Recipe.objects.create(title="Smash Burger")

        call_command("assign_recipe_images", stdout=StringIO())

        spoonacular_recipe.refresh_from_db()
        custom_recipe.refresh_from_db()
        machboos.refresh_from_db()
        pancakes.refresh_from_db()
        self.assertEqual(
            spoonacular_recipe.image_url,
            SPOONACULAR_RECIPE_IMAGE_PATHS["654271"],
        )
        self.assertEqual(
            RecipeSerializer(spoonacular_recipe).data["image_url"],
            static(SPOONACULAR_RECIPE_IMAGE_PATHS["654271"]),
        )
        self.assertEqual(
            custom_recipe.image_url,
            CUSTOM_RECIPE_IMAGE_PATHS["Avocado Toast"],
        )
        self.assertEqual(
            machboos.image_url,
            CUSTOM_RECIPE_IMAGE_PATHS["Chicken Machboos"],
        )
        self.assertEqual(pancakes.image_url, SPOONACULAR_RECIPE_IMAGE_PATHS["654495"])
        smash_burger.refresh_from_db()
        self.assertEqual(smash_burger.image_url, CUSTOM_RECIPE_IMAGE_PATHS["Smash Burger"])
        for external_id, recipe in added_spoonacular_recipes.items():
            with self.subTest(recipe=recipe.title):
                recipe.refresh_from_db()
                expected_image = SPOONACULAR_RECIPE_IMAGE_PATHS[external_id]
                self.assertEqual(recipe.image_url, expected_image)
                self.assertIsNotNone(find(expected_image))


class RecipeIngredientImageTests(TestCase):
    def test_recipe_details_include_static_ingredient_image_url(self):
        recipe = Recipe.objects.create(title="Onion recipe")
        ingredient = Ingredient.objects.create(
            name="Onion",
            image_url="images/ingredients/onion.png",
        )
        RecipeIngredient.objects.create(
            recipe=recipe,
            ingredient=ingredient,
            quantity=Decimal("1"),
            unit="pc",
        )

        data = RecipeSerializer(recipe).data

        self.assertEqual(
            data["ingredients"][0]["ingredient_image_url"],
            static("images/ingredients/onion.png"),
        )

    def test_recipe_details_include_diet_tag_and_tool_images(self):
        recipe = Recipe.objects.create(title="Tagged recipe")
        tag = DietTag.objects.create(name="Vegan", image_url="images/diet-tags/vegan.png")
        tool = Tool.objects.create(name="Blender", image_url="images/tools/blender.png")
        recipe.diet_tags.add(tag)
        recipe.required_tools.add(tool)

        data = RecipeSerializer(recipe).data

        self.assertEqual(data["diet_tag_details"][0]["image_url"], static(tag.image_url))
        self.assertEqual(data["required_tool_details"][0]["image_url"], static(tool.image_url))


class EntityImageFieldTests(TestCase):
    def test_image_paths_are_available_on_ingredients_tags_tools_and_markets(self):
        path = "images/entities/example.png"
        entities = [
            (Ingredient.objects.create(name="Image ingredient", image_url=path), IngredientSerializer),
            (DietTag.objects.create(name="Image diet", image_url=path), DietTagSerializer),
            (Tool.objects.create(name="Image tool", image_url=path), ToolSerializer),
            (SuperMarket.objects.create(name="Image market", image_url=path), SuperMarketSerializer),
        ]

        for entity, serializer_class in entities:
            with self.subTest(entity=entity.__class__.__name__):
                self.assertEqual(serializer_class(entity).data["image_url"], static(path))

    def test_saved_plan_serializes_selected_supermarket_logo(self):
        user = get_user_model().objects.create_user(username="plan-image-user")
        supermarket = SuperMarket.objects.create(
            name="Image market",
            image_url="images/supermarkets/image-market.png",
        )
        plan = SavedPlan.objects.create(
            user=user,
            supermarket=supermarket,
            plan={"days": [], "grocery_list": []},
        )

        data = SavedPlanListSerializer(plan).data

        self.assertEqual(data["supermarket_image_url"], static(supermarket.image_url))

    def test_command_assigns_matching_local_images_without_overwriting_existing_values(self):
        flour = Ingredient.objects.create(name="All-purpose flour")
        unpictured = Ingredient.objects.create(name="Ingredient without a local image")
        diet_tag = DietTag.objects.create(name="Dairy-free")
        tool = Tool.objects.create(name="Refrigerator")
        masher = Tool.objects.create(name="Potato masher")
        supermarket = SuperMarket.objects.create(name="LuLu Hypermarket")
        custom_image = "https://example.com/custom.png"
        Ingredient.objects.create(name="Custom image", image_url=custom_image)

        call_command("assign_entity_images", stdout=StringIO())

        flour.refresh_from_db()
        unpictured.refresh_from_db()
        diet_tag.refresh_from_db()
        tool.refresh_from_db()
        masher.refresh_from_db()
        supermarket.refresh_from_db()
        self.assertEqual(flour.image_url, "images/ingredients/all-purpose-flour.png")
        self.assertIsNotNone(find(flour.image_url))
        self.assertEqual(unpictured.image_url, "")
        self.assertEqual(diet_tag.image_url, "images/diet_tags/dairy_free_tag.png")
        self.assertEqual(tool.image_url, "images/tools/fridge.png")
        self.assertEqual(masher.image_url, "images/tools/potato_smasher.png")
        self.assertEqual(supermarket.image_url, "images/supermarkets/lulu.png")
        self.assertEqual(Ingredient.objects.get(name="Custom image").image_url, custom_image)
        self.assertEqual(
            SuperMarket.objects.get(name="Al Helli").image_url,
            "images/supermarkets/alhelli.png",
        )
        self.assertEqual(
            SuperMarket.objects.get(name="Talabat Mart").image_url,
            "images/supermarkets/talabat_mart.png",
        )


class SavedPlanImageTests(TestCase):
    def test_legacy_saved_plans_resolve_recipe_images_without_mutating_saved_data(self):
        user = get_user_model().objects.create_user(username="saved-plan-image-user")
        recipe = Recipe.objects.create(
            title="Legacy plan recipe",
            image_url="images/plates/snack_plates/acai.png",
        )
        saved_recipe = {"id": recipe.id, "title": recipe.title}
        saved_plan = SavedPlan.objects.create(
            user=user,
            plan={
                "days": [{"day": 1, "meals": [{"slot": "breakfast", "recipe": saved_recipe}]}],
                "grocery_list": [],
            },
        )

        data = SavedPlanSerializer(saved_plan).data

        self.assertEqual(
            data["plan"]["days"][0]["meals"][0]["recipe"]["image_url"],
            static(recipe.image_url),
        )
        self.assertNotIn("image_url", saved_plan.plan["days"][0]["meals"][0]["recipe"])

    def test_legacy_grocery_lists_resolve_ingredient_images_without_mutating_saved_data(self):
        user = get_user_model().objects.create_user(username="saved-list-image-user")
        ingredient = Ingredient.objects.create(
            name="Legacy list ingredient",
            image_url="images/ingredients/legacy-list.png",
        )
        saved_line = {"ingredient_id": ingredient.id, "ingredient": ingredient.name}
        saved_plan = SavedPlan.objects.create(
            user=user,
            plan={"days": [], "grocery_list": [saved_line]},
        )

        data = SavedPlanSerializer(saved_plan).data

        self.assertEqual(
            data["plan"]["grocery_list"][0]["ingredient_image_url"],
            static(ingredient.image_url),
        )
        self.assertNotIn("ingredient_image_url", saved_plan.plan["grocery_list"][0])

    def test_saved_plan_list_includes_first_available_meal_preview(self):
        user = get_user_model().objects.create_user(username="saved-plan-preview-user")
        recipe = Recipe.objects.create(
            title="Plan preview recipe",
            image_url="images/plates/lunch_plates/preview.png",
        )
        saved_plan = SavedPlan.objects.create(
            user=user,
            plan={
                "days": [
                    {"day": 1, "meals": [{"slot": "lunch", "recipe": {"id": recipe.id}}]},
                ],
                "grocery_list": [],
            },
        )

        data = SavedPlanListSerializer(saved_plan).data

        self.assertEqual(data["preview_image_url"], static(recipe.image_url))

    def test_legacy_saved_plan_refreshes_unpriced_items_from_current_catalog(self):
        user = get_user_model().objects.create_user(username="saved-plan-price-refresh-user")
        supermarket = SuperMarket.objects.create(name="Refresh price store")
        ingredient = Ingredient.objects.create(name="Newly priced ingredient")
        recipe = Recipe.objects.create(
            title="Newly priced plan recipe",
            servings=1,
            image_url="images/plates/snack_plates/acai.png",
        )
        RecipeIngredient.objects.create(
            recipe=recipe,
            ingredient=ingredient,
            quantity="1",
            unit="pc",
        )
        product = StoreProduct.objects.create(
            supermarket=supermarket,
            ingredient=ingredient,
            product_name="Newly priced pack",
            pack_size="1",
            pack_unit="pc",
        )
        Price.objects.create(store_product=product, prices_bd=Decimal("0.500"))
        saved_plan = SavedPlan.objects.create(
            user=user,
            supermarket=supermarket,
            servings=1,
            plan={
                "days": [
                    {"day": 1, "meals": [{"slot": "snack", "recipe": {"id": recipe.id}}]},
                ],
                "grocery_list": [],
                "unpriced": [ingredient.name],
            },
        )

        data = SavedPlanSerializer(saved_plan).data

        self.assertEqual(data["plan"]["unpriced"], [])
        self.assertEqual(data["plan"]["grocery_list"][0]["ingredient"], ingredient.name)


class ProfileIconTests(TestCase):
    def test_signup_allows_no_supermarket_preference(self):
        response = self.client.post("/signup/", {
            "username": "no-store-user",
            "password1": "Strong-test-password-2026",
            "password2": "Strong-test-password-2026",
            "profile_icon": "",
            "supermarket": "",
            "servings": "1",
            "budget": "",
        })

        self.assertRedirects(response, "/dashboard/")
        user = get_user_model().objects.get(username="no-store-user")
        self.assertIsNone(user.prefrence.preferred_supermarket)

    def test_signup_creates_user_and_initial_preferences(self):
        supermarket = SuperMarket.objects.create(name="Signup store")
        diet = DietTag.objects.create(name="Signup diet")
        tool = Tool.objects.create(name="Signup tool")

        response = self.client.post("/signup/", {
            "username": "new-preference-user",
            "password1": "Strong-test-password-2026",
            "password2": "Strong-test-password-2026",
            "profile_icon": "peach",
            "supermarket": supermarket.id,
            "servings": "2",
            "budget": "12.500",
            "diet": [diet.id],
            "tool": [tool.id],
        })

        self.assertRedirects(response, "/dashboard/")
        user = get_user_model().objects.get(username="new-preference-user")
        self.assertEqual(user.prefrence.profile_icon, "peach")
        self.assertEqual(user.prefrence.preferred_supermarket, supermarket)
        self.assertEqual(user.prefrence.servings, 2)
        self.assertEqual(list(user.prefrence.dietary_restrictions.all()), [diet])
        self.assertEqual(list(user.prefrence.avalibale_tools.all()), [tool])

    def test_profile_icon_preference_is_saved_and_shown_in_navigation(self):
        user = get_user_model().objects.create_user(username="profile-icon-user")
        preference = UserPreference.objects.create(user=user)
        serializer = UserPreferenceSerializer(
            preference,
            data={"profile_icon": "dragon_fruit"},
            partial=True,
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        preference = serializer.save()
        self.assertEqual(preference.profile_icon, "dragon_fruit")

        self.client.force_login(user)
        response = self.client.get("/recipes/")
        self.assertContains(response, f'src="{static("images/profile_icons/dragon_fruit.png")}"')

    def test_profile_icon_can_be_unset(self):
        user = get_user_model().objects.create_user(username="profile-icon-empty-user")
        preference = UserPreference.objects.create(user=user, profile_icon="apple")
        serializer = UserPreferenceSerializer(
            preference,
            data={"profile_icon": ""},
            partial=True,
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.save().profile_icon, "")
