from django.contrib import admin
from .models import(
    DietTag,
    StockItem,
    Ingredient,
    Price,
    Recipe,
    RecipeIngredient,
    RecipeStep,
    StoreProduct,
    SuperMarket,
    Tool,
    UserPreference,
    RetailerInquiry,
    SavedPlan
)
# Register your models here.
class RecipeIngredientInline(admin.TabularInline):
    model = RecipeIngredient
    extra = 3
    autocomplete_fields = ["ingredient"]


class RecipeStepInline(admin.TabularInline):
    model = RecipeStep
    extra = 3


@admin.register(Recipe)
class RecipeAdmin(admin.ModelAdmin):
    list_display = ("title", 'meal_type', "source", "servings", "prep_time_min", "calories_per_serving")
    list_filter = ('meal_type', "source", "diet_tags")
    search_fields = ("title",)
    filter_horizontal = ("diet_tags", "required_tools")
    inlines = [RecipeIngredientInline, RecipeStepInline]


@admin.register(Ingredient)
class IngredientAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "base_unit")
    list_filter = ("category", "base_unit")
    search_fields = ("name",)  # required for autocomplete_fields


class PriceInline(admin.TabularInline):
    model = Price
    extra = 1


@admin.register(StoreProduct)
class StoreProductAdmin(admin.ModelAdmin):
    list_display = ("product_name", "supermarket", "ingredient", "pack_size", "pack_unit")
    list_filter = ("supermarket",)
    search_fields = ("product_name", "ingredient__name")
    inlines = [PriceInline]


admin.site.register(DietTag)
admin.site.register(Tool)
admin.site.register(SuperMarket)
admin.site.register(Price)
admin.site.register(UserPreference)
admin.site.register(StockItem)
admin.site.register(RetailerInquiry)
admin.site.register(SavedPlan)