from django.core.management.base import BaseCommand

from main_app.categories import normalize_category
from main_app.models import Ingredient


class Command(BaseCommand):
    help = "Map every ingredient's category onto the fixed category list (safe to re-run)."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **opts):
        changed = 0
        for ingredient in Ingredient.objects.all():
            new = normalize_category(ingredient.category, ingredient.name)
            if new != ingredient.category:
                self.stdout.write(f"{ingredient.name}: '{ingredient.category}' -> {new}")
                changed += 1
                if not opts["dry_run"]:
                    ingredient.category = new
                    ingredient.save(update_fields=["category"])
        verb = "Would change" if opts["dry_run"] else "Changed"
        self.stdout.write(self.style.SUCCESS(f"{verb} {changed} ingredient(s)."))
