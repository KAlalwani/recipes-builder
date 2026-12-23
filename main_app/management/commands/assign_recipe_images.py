from django.core.management.base import BaseCommand

from main_app.models import Recipe
from main_app.recipe_images import CUSTOM_RECIPE_IMAGE_PATHS, SPOONACULAR_RECIPE_IMAGE_PATHS


class Command(BaseCommand):
    help = "Assign the repository's local images to matching recipes."

    def handle(self, *args, **options):
        updated = 0
        for external_id, image_path in SPOONACULAR_RECIPE_IMAGE_PATHS.items():
            updated += Recipe.objects.filter(
                source=Recipe.Source.SPOONACULAR,
                external_id=external_id,
            ).exclude(image_url=image_path).update(image_url=image_path)

        for title, image_path in CUSTOM_RECIPE_IMAGE_PATHS.items():
            updated += Recipe.objects.filter(
                source=Recipe.Source.CUSTOM,
                title=title,
            ).exclude(image_url=image_path).update(image_url=image_path)

        self.stdout.write(self.style.SUCCESS(f"Assigned local images to {updated} recipes."))
