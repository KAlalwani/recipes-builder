from rest_framework import serializers

from .models import (
    DietTag,
    Ingredient,
    Meal,
    Price,
    Recipe,
    RecipeIngredient,
    RecipeStep,
    StockItem,
    StoreProduct,
    SuperMarket,
    Tool,
    UserPreference,
)


class IngredientSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ingredient
        fields = ["id", "name", "description", "category", "base_unit"]


class DietTagSerializer(serializers.ModelSerializer):
    class Meta:
        model = DietTag
        fields = ["id", "name", "description"]


class ToolSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tool
        fields = ["id", "name"]


class RecipeIngredientSerializer(serializers.ModelSerializer):
    ingredient_id = serializers.IntegerField(read_only=True)
    ingredient_name = serializers.CharField(source="ingredient.name", read_only=True)

    class Meta:
        model = RecipeIngredient
        fields = ["ingredient_id", "ingredient_name", "quantity", "unit"]


class RecipeStepSerializer(serializers.ModelSerializer):
    class Meta:
        model = RecipeStep
        fields = ["order", "text"]


class RecipeSerializer(serializers.ModelSerializer):
    diet_tags = serializers.SlugRelatedField(many=True, read_only=True, slug_field="name")
    required_tools = serializers.SlugRelatedField(many=True, read_only=True, slug_field="name")
    ingredients = RecipeIngredientSerializer(source="recipe_ingredients", many=True, read_only=True)
    steps = RecipeStepSerializer(many=True, read_only=True)

    class Meta:
        model = Recipe
        fields = [
            "id", "title", "source", "image_url", "meal_type", "servings",
            "prep_time_min", "calories_per_serving", "nutrition",
            "diet_tags", "required_tools", "ingredients", "steps",
        ]


class SuperMarketSerializer(serializers.ModelSerializer):
    class Meta:
        model = SuperMarket
        fields = ["id", "name", "country", "website"]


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


class StockItemSerializer(serializers.ModelSerializer):
    ingredient_name = serializers.CharField(source="ingredient.name", read_only=True)

    class Meta:
        model = StockItem
        fields = ["id", "ingredient", "ingredient_name", "packs", "pack_size", "pack_unit"]


class PlanRequestSerializer(serializers.Serializer):
    use_preferences = serializers.BooleanField(default=False)
    supermarket = serializers.PrimaryKeyRelatedField(queryset=SuperMarket.objects.all(), required=False)
    servings = serializers.IntegerField(default=1, min_value=1)
    meals_count = serializers.IntegerField(default=3, min_value=1, max_value=14)
    budget_bd = serializers.DecimalField(max_digits=8, decimal_places=3, required=False, allow_null=True)
    diet_tag_ids = serializers.ListField(child=serializers.IntegerField(), default=list)
    excluded_ingredient_ids = serializers.ListField(child=serializers.IntegerField(), default=list)
    tool_ids = serializers.ListField(child=serializers.IntegerField(), required=False, allow_null=True)
    meal_types = serializers.ListField(child=serializers.ChoiceField(choices=Meal.choices), required=False)
    seed = serializers.IntegerField(required=False, allow_null=True)

    def validate(self, data):
        if not data["use_preferences"] and "supermarket" not in data:
            raise serializers.ValidationError({"supermarket": "Required unless use_preferences is true."})
        return data