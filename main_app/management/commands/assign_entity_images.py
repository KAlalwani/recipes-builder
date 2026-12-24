import re
import unicodedata
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from main_app.models import DietTag, Ingredient, SuperMarket, Tool


IMAGE_GROUPS = (
    (
        Ingredient,
        Path(settings.BASE_DIR) / "main_app" / "static" / "images" / "ingredients",
        "images/ingredients",
        {},
    ),
    (
        DietTag,
        Path(settings.BASE_DIR) / "main_app" / "static" / "images" / "diet_tags",
        "images/diet_tags",
        {
            "Dairy-free": "dairy_free_tag.png",
            "Gluten-free": "gluten_free_tag.png",
            "Halal": "halal_tag.png",
            "Pescatarian": "pascatrarian.png",
            "Vegan": "vegan_tag.png",
            "Vegetarian": "vegetarian_tag.png",
        },
    ),
    (
        Tool,
        Path(settings.BASE_DIR) / "main_app" / "static" / "images" / "tools",
        "images/tools",
        {
            "Refrigerator": "fridge.png",
            "Potato masher": "potato_smasher.png",
        },
    ),
    (
        SuperMarket,
        Path(settings.BASE_DIR) / "main_app" / "static" / "images" / "supermarkets",
        "images/supermarkets",
        {
            "Al Helli": "alhelli.png",
            "LuLu Hypermarket": "lulu.png",
            "Talabat Mart": "talabat_mart.png",
        },
    ),
)


def normalize_name(value):
    ascii_name = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]", "", ascii_name.casefold())


class Command(BaseCommand):
    help = "Assign matching local images to ingredients, diet tags, tools, and supermarkets."

    def handle(self, *args, **options):
        assigned = 0
        preserved = 0
        missing = []

        for name in ("Al Helli", "Talabat Mart"):
            SuperMarket.objects.get_or_create(name=name, defaults={"country": "BH"})

        for model, image_dir, static_prefix, aliases in IMAGE_GROUPS:
            if not image_dir.is_dir():
                raise CommandError(f"Image directory does not exist: {image_dir}")

            files_by_name = {
                normalize_name(path.stem): path.name
                for path in image_dir.iterdir()
                if path.is_file()
            }
            for item in model.objects.order_by("name"):
                filename = aliases.get(item.name)
                if filename is None:
                    filename = files_by_name.get(normalize_name(item.name))
                if filename is None:
                    missing.append(f"{model.__name__}: {item.name}")
                    continue

                if not (image_dir / filename).is_file():
                    raise CommandError(f"Expected image file does not exist: {image_dir / filename}")

                image_path = f"{static_prefix}/{filename}"
                if item.image_url:
                    preserved += 1
                    continue

                item.image_url = image_path
                item.save(update_fields=["image_url"])
                assigned += 1

        self.stdout.write(self.style.SUCCESS(
            f"Assigned images to {assigned} entities; preserved {preserved} existing image assignments."
        ))
        if missing:
            self.stdout.write(self.style.WARNING(
                f"No matching local image for {len(missing)} entities: {'; '.join(missing)}"
            ))
