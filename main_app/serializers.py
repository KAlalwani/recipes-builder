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
        return static(value)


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

    class Meta:
        model = RecipeIngredient
        fields = ["ingredient_id", "ingredient_name", "quantity", "unit", "preparation"]


class RecipeStepSerializer(serializers.ModelSerializer):
    class Meta:
        model = RecipeStep
        fields = ["order", "text"]


class RecipeSerializer(serializers.ModelSerializer):
    image_url = ImageUrlField(max_length=1000, read_only=True)
    diet_tags = serializers.SlugRelatedField(many=True, read_only=True, slug_field="name")
    required_tools = serializers.SlugRelatedField(many=True, read_only=True, slug_field="name")
    ingredients = RecipeIngredientSerializer(source="recipe_ingredients", many=True, read_only=True)
    steps = RecipeStepSerializer(many=True, read_only=True)
    avg_rating = serializers.SerializerMethodField()
    review_count = serializers.SerializerMethodField()

    class Meta:
        model = Recipe
        fields = [
            "id", "title", "source", "image_url", "meal_type", "servings",
            "prep_time_min", "calories_per_serving", "nutrition",
            "diet_tags", "required_tools", "avg_rating", "review_count", "ingredients", "steps",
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
            "id", "preferred_supermarket", "budget_bd", "servings",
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
    allow_unpriced = serializers.BooleanField(default=False)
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

    class Meta:
        model = SavedPlan
        fields = [
            "id", "name", "supermarket", "supermarket_name", "servings", "days",
            "meal_types", "total_cost_bd", "created_at",
        ]
        read_only_fields = ["total_cost_bd", "created_at"]


class SavedPlanSerializer(SavedPlanListSerializer):
    """Full plan as saved, the filters used to make it (for swapping) and the tick-off state."""

    class Meta(SavedPlanListSerializer.Meta):
        fields = SavedPlanListSerializer.Meta.fields + ["plan", "filters", "list_state"]

    def validate_plan(self, value):
        return _check_plan(value)


class RetailerInquirySerializer(serializers.ModelSerializer):
    class Meta:
        model = RetailerInquiry
        fields = ["name", "store_name", "email", "message"]