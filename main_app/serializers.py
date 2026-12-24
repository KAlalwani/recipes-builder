from copy import deepcopy

from django.contrib.auth import get_user_model
from django.templatetags.static import static
from rest_framework import serializers

from .models import (
    DietTag,
    Ingredient,
    Meal,
    Price,
    Recipe,
    RecipeIngredient,
    RecipeStep,
    RetailerInquiry,
    Review,
    SavedPlan,
    StockItem,
    StoreProduct,
    SuperMarket,
    Tool,
    UserPreference,
)


class ImageUrlField(serializers.CharField):
    def to_representation(self, value):
        if not value:
            return ""
        if value.startswith(("/", "//")) or "://" in value:
            return value
        url = static(value)
        if value == "images/diet_tags/vegetarian_tag.png":
            return f"{url}?v=2"
        return url


class IngredientSerializer(serializers.ModelSerializer):
    image_url = ImageUrlField(max_length=1000, required=False, allow_blank=True)

    class Meta:
        model = Ingredient
        fields = ["id", "name", "description", "category", "base_unit", "image_url"]


class DietTagSerializer(serializers.ModelSerializer):
    image_url = ImageUrlField(max_length=1000, required=False, allow_blank=True)

    class Meta:
        model = DietTag
        fields = ["id", "name", "description", "image_url"]


class ToolSerializer(serializers.ModelSerializer):
    image_url = ImageUrlField(max_length=1000, required=False, allow_blank=True)

    class Meta:
        model = Tool
        fields = ["id", "name", "image_url"]


class RecipeIngredientSerializer(serializers.ModelSerializer):
    ingredient_id = serializers.IntegerField(read_only=True)
    ingredient_name = serializers.CharField(source="ingredient.name", read_only=True)
    ingredient_image_url = ImageUrlField(source="ingredient.image_url", read_only=True)

    class Meta:
        model = RecipeIngredient
        fields = [
            "ingredient_id",
            "ingredient_name",
            "ingredient_image_url",
            "quantity",
            "unit",
            "preparation",
        ]


class RecipeStepSerializer(serializers.ModelSerializer):
    class Meta:
        model = RecipeStep
        fields = ["order", "text"]


class RecipeSerializer(serializers.ModelSerializer):
    image_url = ImageUrlField(max_length=1000, read_only=True)
    diet_tags = serializers.SlugRelatedField(many=True, read_only=True, slug_field="name")
    required_tools = serializers.SlugRelatedField(many=True, read_only=True, slug_field="name")
    diet_tag_details = DietTagSerializer(source="diet_tags", many=True, read_only=True)
    required_tool_details = ToolSerializer(source="required_tools", many=True, read_only=True)
    ingredients = RecipeIngredientSerializer(source="recipe_ingredients", many=True, read_only=True)
    steps = RecipeStepSerializer(many=True, read_only=True)
    avg_rating = serializers.SerializerMethodField()
    review_count = serializers.SerializerMethodField()

    class Meta:
        model = Recipe
        fields = [
            "id", "title", "source", "image_url", "meal_type", "servings",
            "prep_time_min", "calories_per_serving", "nutrition",
            "diet_tags", "required_tools", "diet_tag_details", "required_tool_details",
            "avg_rating", "review_count", "ingredients", "steps",
        ]

    def get_avg_rating(self, obj):
        value = getattr(obj, "avg_rating", None)
        return round(value, 1) if value is not None else None

    def get_review_count(self, obj):
        return getattr(obj, "review_count", None) or 0


class ReviewSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    recipe_title = serializers.CharField(source="recipe.title", read_only=True)
    mine = serializers.SerializerMethodField()
    stars = serializers.IntegerField(min_value=1, max_value=5)
    comment = serializers.CharField(max_length=1000, allow_blank=True, required=False)

    class Meta:
        model = Review
        fields = ["id", "recipe", "recipe_title", "username", "mine", "stars", "comment", "created_at", "updated_at"]
        read_only_fields = ["created_at", "updated_at"]

    def get_mine(self, obj):
        request = self.context.get("request")
        return bool(request and request.user.is_authenticated and obj.user_id == request.user.id)


class SuperMarketSerializer(serializers.ModelSerializer):
    image_url = ImageUrlField(max_length=1000, required=False, allow_blank=True)

    class Meta:
        model = SuperMarket
        fields = ["id", "name", "country", "website", "image_url"]


class StoreProductSerializer(serializers.ModelSerializer):
    latest_price_bd = serializers.SerializerMethodField()

    class Meta:
        model = StoreProduct
        fields = [
            "id", "supermarket", "ingredient", "product_name",
            "pack_size", "pack_unit", "url", "latest_price_bd",
        ]

    def get_latest_price_bd(self, obj):
        price = obj.latest_price()
        return str(price.prices_bd) if price else None


class PriceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Price
        fields = ["id", "store_product", "prices_bd", "scraped_at"]


class UserPreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserPreference
        fields = [
            "id", "profile_icon", "preferred_supermarket", "budget_bd", "servings",
            "avalibale_tools", "dietary_restrictions", "excluded_ingredients",
        ]


class AccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = get_user_model()
        fields = ["username", "email", "first_name", "date_joined"]
        read_only_fields = ["username", "date_joined"]


class StockItemSerializer(serializers.ModelSerializer):
    ingredient_name = serializers.CharField(source="ingredient.name", read_only=True)

    class Meta:
        model = StockItem
        fields = ["id", "ingredient", "ingredient_name", "packs", "pack_size", "pack_unit"]


class PlanRequestSerializer(serializers.Serializer):
    use_preferences = serializers.BooleanField(default=False)
    supermarket = serializers.PrimaryKeyRelatedField(queryset=SuperMarket.objects.all(), required=False)
    servings = serializers.IntegerField(default=1, min_value=1)
    days = serializers.IntegerField(default=1, min_value=1, max_value=14)
    meal_types = serializers.ListField(
        child=serializers.ChoiceField(choices=Meal.choices),
        default=lambda: ["breakfast", "lunch", "dinner"],
        allow_empty=False,
    )
    budget_bd = serializers.DecimalField(max_digits=8, decimal_places=3, required=False, allow_null=True)
    max_calories_per_day = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    diet_tag_ids = serializers.ListField(child=serializers.IntegerField(), default=list)
    excluded_ingredient_ids = serializers.ListField(child=serializers.IntegerField(), default=list)
    tool_ids = serializers.ListField(child=serializers.IntegerField(), required=False, allow_null=True)
    seed = serializers.IntegerField(required=False, allow_null=True)
    allow_unpriced = serializers.BooleanField(default=True)
    estimate_missing = serializers.BooleanField(default=True)
    use_stock = serializers.BooleanField(default=True)

    def validate(self, data):
        if not data["use_preferences"] and "supermarket" not in data:
            raise serializers.ValidationError({"supermarket": "Required unless use_preferences is true."})
        return data


def _check_plan(value):
    if not isinstance(value, dict) or "days" not in value or "grocery_list" not in value:
        raise serializers.ValidationError("Not a meal plan.")
    return value


class SwapRequestSerializer(PlanRequestSerializer):
    """The same filters used to make the plan, plus the plan and the meal to replace."""
    plan = serializers.DictField()
    day = serializers.IntegerField(min_value=1)
    slot = serializers.ChoiceField(choices=Meal.choices)

    def validate_plan(self, value):
        return _check_plan(value)


class SavedPlanListSerializer(serializers.ModelSerializer):
    supermarket_name = serializers.CharField(source="supermarket.name", read_only=True, default=None)
    supermarket_image_url = ImageUrlField(source="supermarket.image_url", read_only=True, default="")
    preview_image_url = serializers.SerializerMethodField()

    class Meta:
        model = SavedPlan
        fields = [
            "id", "name", "supermarket", "supermarket_name", "supermarket_image_url", "servings", "days",
            "meal_types", "total_cost_bd", "preview_image_url", "created_at",
        ]
        read_only_fields = ["total_cost_bd", "created_at"]

    def get_preview_image_url(self, obj):
        for day in (obj.plan or {}).get("days", []):
            for meal in day.get("meals", []):
                recipe = meal.get("recipe") if isinstance(meal, dict) else None
                if not isinstance(recipe, dict):
                    continue
                image_url = recipe.get("image_url")
                if image_url:
                    return image_url
                recipe_id = recipe.get("id")
                if recipe_id:
                    path = Recipe.objects.filter(id=recipe_id).values_list("image_url", flat=True).first()
                    if path:
                        return ImageUrlField().to_representation(path)
        return ""


class SavedPlanSerializer(SavedPlanListSerializer):
    """Full plan as saved, the filters used to make it (for swapping) and the tick-off state."""

    class Meta(SavedPlanListSerializer.Meta):
        fields = SavedPlanListSerializer.Meta.fields + ["plan", "filters", "list_state"]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        plan = deepcopy(data["plan"])
        if not isinstance(plan, dict):
            return data

        recipes = [
            meal.get("recipe")
            for day in plan.get("days", [])
            if isinstance(day, dict)
            for meal in day.get("meals", [])
            if isinstance(meal, dict) and isinstance(meal.get("recipe"), dict)
        ]
        missing_ids = {
            recipe.get("id")
            for recipe in recipes
            if recipe.get("id") is not None and not recipe.get("image_url")
        }
        if missing_ids:
            image_paths = dict(
                Recipe.objects.filter(id__in=missing_ids).values_list("id", "image_url")
            )
            image_field = ImageUrlField()
            for recipe in recipes:
                path = image_paths.get(recipe.get("id"))
                if path:
                    recipe["image_url"] = image_field.to_representation(path)
        missing_cost_ids = {
            recipe.get("id")
            for recipe in recipes
            if recipe.get("id") is not None
            and recipe.get("estimated_cost_per_serving_bd") is None
        }
        if missing_cost_ids and instance.supermarket_id:
            from .services import estimate_recipe_costs, load_prices

            prices = load_prices(instance.supermarket)
            priced_recipes = Recipe.objects.filter(id__in=missing_cost_ids).prefetch_related(
                "recipe_ingredients__ingredient"
            )
            recipe_costs = {
                recipe.id: estimate_recipe_costs(recipe, prices, instance.servings)
                for recipe in priced_recipes
            }
            for recipe in recipes:
                total, per_serving = recipe_costs.get(recipe.get("id"), (None, None))
                recipe["estimated_total_cost_bd"] = total
                recipe["estimated_cost_per_serving_bd"] = per_serving
        grocery = plan.get("grocery_list", [])
        missing_ingredient_ids = {
            line.get("ingredient_id")
            for line in grocery
            if isinstance(line, dict) and line.get("ingredient_id") is not None
            and not line.get("ingredient_image_url")
        }
        if missing_ingredient_ids:
            ingredient_images = dict(
                Ingredient.objects.filter(id__in=missing_ingredient_ids).values_list("id", "image_url")
            )
            image_field = ImageUrlField()
            for line in grocery:
                path = ingredient_images.get(line.get("ingredient_id"))
                if path:
                    line["ingredient_image_url"] = image_field.to_representation(path)
        if instance.supermarket_id and plan.get("unpriced"):
            from .services import build_grocery_list, load_prices, user_stock

            recipe_ids = [
                meal["recipe"]["id"]
                for day in plan.get("days", [])
                for meal in day.get("meals", [])
                if meal.get("recipe")
            ]
            current_recipes = list(
                Recipe.objects.filter(id__in=recipe_ids).prefetch_related("recipe_ingredients__ingredient")
            )
            if current_recipes:
                refreshed_lines, refreshed_unpriced, refreshed_total = build_grocery_list(
                    current_recipes,
                    instance.servings,
                    load_prices(instance.supermarket),
                    user_stock(instance.user),
                )
                plan["grocery_list"] = refreshed_lines
                plan["unpriced"] = refreshed_unpriced
                plan["total_cost_bd"] = refreshed_total
        data["plan"] = plan
        return data

    def validate_plan(self, value):
        return _check_plan(value)


class RetailerInquirySerializer(serializers.ModelSerializer):
    class Meta:
        model = RetailerInquiry
        fields = ["name", "store_name", "email", "message"]