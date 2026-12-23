from django.core.management.base import BaseCommand
from django.db import transaction

from main_app.ingredient_aliases import (
    CANONICAL_PREPARATIONS,
    INGREDIENT_ALIASES,
    WATER_INGREDIENT_NAMES,
    preparation_from_name,
)
from main_app.models import (
    Ingredient,
    RecipeIngredient,
    StockItem,
    StoreProduct,
    UserPreference,
)


class Command(BaseCommand):
    help = "Normalize ingredient names, preserve preparations, and remove water ingredients."

    @transaction.atomic
    def handle(self, *args, **options):
        merged = 0
        renamed = 0
        removed_water_rows = 0
        removed_water_ingredients = 0

        for alias, canonical_name in INGREDIENT_ALIASES.items():
            duplicate = Ingredient.objects.filter(name__iexact=alias).first()
            if duplicate is None:
                continue
            canonical = Ingredient.objects.filter(name__iexact=canonical_name).first()
            alias_preparation = preparation_from_name(alias)
            if canonical is None:
                duplicate.name = canonical_name
                duplicate.save(update_fields=["name"])
                if alias_preparation:
                    RecipeIngredient.objects.filter(
                        ingredient=duplicate,
                        preparation="",
                    ).update(preparation=alias_preparation)
                renamed += 1
                continue
            if duplicate.pk == canonical.pk:
                continue

            for item in RecipeIngredient.objects.filter(ingredient=duplicate):
                preparation = item.preparation or alias_preparation
                existing = RecipeIngredient.objects.filter(
                    recipe=item.recipe,
                    ingredient=canonical,
                    unit=item.unit,
                    preparation=preparation,
                ).first()
                if existing:
                    existing.quantity += item.quantity
                    existing.save(update_fields=["quantity"])
                    item.delete()
                else:
                    item.ingredient = canonical
                    item.preparation = preparation
                    item.save(update_fields=["ingredient", "preparation"])

            StockItem.objects.filter(ingredient=duplicate).update(ingredient=canonical)
            StoreProduct.objects.filter(ingredient=duplicate).update(ingredient=canonical)
            for preference in UserPreference.objects.filter(excluded_ingredients=duplicate):
                preference.excluded_ingredients.add(canonical)
                preference.excluded_ingredients.remove(duplicate)

            duplicate.delete()
            merged += 1

        for ingredient_name, preparation in CANONICAL_PREPARATIONS.items():
            RecipeIngredient.objects.filter(
                ingredient__name__iexact=ingredient_name,
                preparation="",
            ).update(preparation=preparation)

        RecipeIngredient.objects.filter(
            ingredient__name__iexact="Garlic",
            unit="pc",
            preparation="",
        ).update(preparation="clove")

        for water_name in WATER_INGREDIENT_NAMES:
            for ingredient in Ingredient.objects.filter(name__iexact=water_name):
                removed_water_rows += RecipeIngredient.objects.filter(ingredient=ingredient).delete()[0]
                StoreProduct.objects.filter(ingredient=ingredient).update(ingredient=None)
                ingredient.delete()
                removed_water_ingredients += 1

        self.stdout.write(self.style.SUCCESS(
            f"Merged {merged} duplicate ingredients and renamed {renamed} canonical ingredients; "
            f"removed {removed_water_rows} water recipe rows and "
            f"{removed_water_ingredients} water ingredients."
        ))
