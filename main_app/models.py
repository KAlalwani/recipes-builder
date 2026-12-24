from django.db import models
from django.utils import timezone
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
# ----------- Recipe Models -----------
class Unit(models.TextChoices):
    GRAM = 'g', 'gram'
    ML = 'ml', 'millilitre'
    PIECE = 'pc', 'peice'
    TSP = 'tsp', 'teaspoon'
    TBSP = 'tbsp', 'tablespoon'
    CUP  = 'cup', 'cup'

class Meal(models.TextChoices):
    BREAKFAST = 'breakfast', 'breakfast'
    LUNCH = 'lunch', 'lunch'
    DINNER = 'dinner', 'dinner'
    SNACK = 'snack', 'snack'
    DESSERT = 'dessert', 'dessert'

class Ingredient(models.Model):
    name = models.CharField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    image_url = models.CharField(max_length=1000, blank=True)
    category = models.CharField(max_length=60, blank=True) # e.g. meat, dairy, etc...
    base_unit = models.CharField(max_length=4, choices=Unit.choices, default=Unit.GRAM)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class DietTag(models.Model):
    name = models.CharField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    image_url = models.CharField(max_length=1000, blank=True)

    def __str__(self):
        return self.name

class Tool(models.Model):
    name = models.CharField(max_length=120, unique=True)
    image_url = models.CharField(max_length=1000, blank=True)

    def __str__(self):
        return self.name

class Recipe(models.Model):
    class Source(models.TextChoices):
        SPOONACULAR = 'spoonacular', 'Spoonacular'
        CUSTOM = 'custom', 'Custom'

    title = models.CharField(max_length=200)
    source = models.CharField(choices=Source.choices, default=Source.CUSTOM)
    external_id = models.CharField(max_length=50, null=True, blank=True) #spoonacular id
    image_url = models.CharField(max_length=1000, blank=True)
    meal_type = models.CharField(choices=Meal.choices, default=Meal.LUNCH)
    servings = models.PositiveSmallIntegerField(default=1)
    prep_time_min = models.PositiveSmallIntegerField(default=0)
    calories_per_serving = models.PositiveIntegerField(null=True, blank=True)
    nutrition = models.JSONField(default=dict, blank=True) #protein, carbs, etc...
    Ingredients = models.ManyToManyField(Ingredient, through='RecipeIngredient', related_name='recipes')
    diet_tags = models.ManyToManyField(DietTag, blank=True, related_name='recipes')
    required_tools = models.ManyToManyField(Tool, blank=True, related_name='recipes')

    class Meta:
        ordering = ['title']
        constraints = [
            models.UniqueConstraint(
                fields=['source', 'external_id'],
                name='unique_recipe_source_external_id'
            )
        ]

    def __str__(self):
        return self.title

class RecipeIngredient(models.Model):
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, related_name="recipe_ingredients")
    ingredient = models.ForeignKey(Ingredient, on_delete=models.PROTECT, related_name='recipe_ingredients')
    quantity = models.DecimalField(max_digits=10, decimal_places=2)
    unit = models.CharField(max_length=4, choices=Unit.choices, default=Unit.GRAM)
    preparation = models.CharField(max_length=40, blank=True, default="")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['recipe', 'ingredient', 'unit', 'preparation'],
                name='unique_recipe_ingredient_unit_preparation'
                )
        ]

    def __str__(self):
        preparation = f' ({self.preparation})' if self.preparation else ''
        return f'{self.quantity} {self.unit} {self.ingredient}{preparation}'

class RecipeStep(models.Model):
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, related_name='steps')
    order = models.PositiveSmallIntegerField()
    text = models.TextField()

    class Meta:
        ordering = ['recipe', 'order']
        constraints = [
            models.UniqueConstraint(
                fields=['recipe', 'order'],
                name='unique_step_order'
                )
        ]

    def __str__(self):
        return f'{self.recipe} - step {self.order}'

# ----------- Products Models -----------
class SuperMarket(models.Model):
    name = models.CharField(max_length=100, unique=True)
    country = models.CharField(max_length=3, default='BH')
    website = models.URLField(blank=True)
    image_url = models.CharField(max_length=1000, blank=True)

    def __str__(self):
        return self.name

class StoreProduct(models.Model):
    supermarket = models.ForeignKey('SuperMarket', on_delete=models.CASCADE, related_name='store_products')
    ingredient = models.ForeignKey(Ingredient, on_delete=models.CASCADE, related_name="store_products", null=True)
    product_name = models.CharField(max_length=255)
    pack_size = models.DecimalField(max_digits=10, decimal_places=2)
    pack_unit = models.CharField(max_length=4, choices=Unit.choices, default=Unit.GRAM)
    url = models.URLField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['supermarket', 'product_name', 'pack_size', 'pack_unit'],
                name='unique_store_product',
            )
        ]


    def latest_price(self):
        return self.prices.first()

    def __str__(self):
        return f'{self.product_name} ({self.supermarket})'

class Price(models.Model):
    store_product = models.ForeignKey(StoreProduct, on_delete=models.CASCADE, related_name='prices')
    prices_bd = models.DecimalField(max_digits=8, decimal_places=3)
    scraped_at = models.DateTimeField(default=timezone.now, db_index=True)
    class Meta:
        ordering = ['-scraped_at']

    def __str__(self):
        return f'{self.store_product}: {self.prices_bd} BD'

# ----------- Users -----------
PROFILE_ICON_CHOICES = (
    ("apple", "Apple"),
    ("blueberry", "Blueberry"),
    ("coconut", "Coconut"),
    ("dragon_fruit", "Dragon fruit"),
    ("kiwi", "Kiwi"),
    ("lemon", "Lemon"),
    ("lime", "Lime"),
    ("onion", "Onion"),
    ("papay", "Papaya"),
    ("peach", "Peach"),
    ("pineapple", "Pineapple"),
    ("strawberry", "Strawberry"),
    ("tomato", "Tomato"),
    ("watermelon", "Watermelon"),
)


class UserPreference(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='prefrence')
    profile_icon = models.CharField(max_length=20, choices=PROFILE_ICON_CHOICES, blank=True, default="")
    preferred_supermarket = models.ForeignKey('SuperMarket', on_delete=models.SET_NULL, null=True, blank=True)
    budget_bd = models.DecimalField(max_digits=8, decimal_places=3, null=True, blank=True)
    servings = models.PositiveSmallIntegerField(default=1)
    avalibale_tools = models.ManyToManyField(Tool, blank=True)
    dietary_restrictions = models.ManyToManyField(DietTag, blank=True)
    excluded_ingredients = models.ManyToManyField(Ingredient, blank=True, related_name="excluded_by")

    def __str__(self):
        return f'Preferences of {self.user}'

class StockItem(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="stock_items")
    ingredient = models.ForeignKey(Ingredient, on_delete=models.CASCADE)
    packs = models.DecimalField(max_digits=6, decimal_places=2, default=1)  # 1 bag; 0.5 = half left
    pack_size = models.DecimalField(max_digits=10, decimal_places=2)        # e.g. 1000
    pack_unit = models.CharField(max_length=4, choices=Unit.choices, default=Unit.GRAM)
    

    def __str__(self):
        return f"{self.user}: {self.packs} x {self.pack_size}{self.pack_unit} {self.ingredient}"

class SavedPlan(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="saved_plans")
    filters = models.JSONField(default=dict, blank=True)
    list_state = models.JSONField(default=dict, blank=True)
    name = models.CharField(max_length=120, blank=True)
    supermarket = models.ForeignKey('SuperMarket', on_delete=models.SET_NULL, null=True, blank=True)
    servings = models.PositiveSmallIntegerField(default=1)
    days = models.PositiveSmallIntegerField(default=1)
    meal_types = models.JSONField(default=list)
    plan = models.JSONField()
    total_cost_bd = models.DecimalField(max_digits=8, decimal_places=3, default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
    


class Review(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews")
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, related_name="reviews")
    stars = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        constraints = [models.UniqueConstraint(fields=["user", "recipe"], name="one_review_per_user_recipe")]

class RetailerInquiry(models.Model):
    name = models.CharField(max_length=120)
    store_name = models.CharField(max_length=120)
    email = models.EmailField()
    message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)