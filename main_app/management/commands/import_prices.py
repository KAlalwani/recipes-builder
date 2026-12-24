import csv
from decimal import Decimal, InvalidOperation

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from main_app.ingredient_aliases import canonical_ingredient_name
from main_app.models import Ingredient, Price, StoreProduct, SuperMarket

VALID_UNITS = {"g", "ml", "pc", "tsp", "tbsp"}


class Command(BaseCommand):
    help = "Import supermarket prices (BD) from a CSV file. Rows with an empty price are skipped."

    def add_arguments(self, parser):
        parser.add_argument("csv_path", nargs="?", default="prices.csv")

    @transaction.atomic
    def handle(self, *args, **opts):
        try:
            f = open(opts["csv_path"], newline="", encoding="utf-8-sig")
        except FileNotFoundError:
            raise CommandError(f"File not found: {opts['csv_path']}")

        added = unchanged = skipped = 0
        with f:
            for line_no, row in enumerate(csv.DictReader(f), start=2):
                price_raw = (row.get("price_bd") or "").strip()
                if not price_raw:
                    skipped += 1
                    continue

                ingredient_name = row["ingredient"].strip()
                canonical_name = canonical_ingredient_name(ingredient_name)
                ingredient = Ingredient.objects.filter(name__iexact=canonical_name).first()
                if ingredient is None and canonical_name.casefold() != ingredient_name.casefold():
                    ingredient = Ingredient.objects.filter(name__iexact=ingredient_name).first()
                if ingredient is None:
                    self.stderr.write(f"Line {line_no}: unknown ingredient '{ingredient_name}', skipped")
                    skipped += 1
                    continue

                unit = row["pack_unit"].strip().lower()
                try:
                    price = Decimal(price_raw)
                    pack_size = Decimal(row["pack_size"].strip())
                except InvalidOperation:
                    self.stderr.write(f"Line {line_no}: bad number, skipped")
                    skipped += 1
                    continue
                if unit not in VALID_UNITS or pack_size <= 0:
                    self.stderr.write(f"Line {line_no}: bad pack unit/size, skipped")
                    skipped += 1
                    continue

                store, _ = SuperMarket.objects.get_or_create(name=row["supermarket"].strip())
                product, created = StoreProduct.objects.get_or_create(
                    supermarket=store,
                    product_name=row["product_name"].strip(),
                    pack_size=pack_size,
                    pack_unit=unit,
                    defaults={"ingredient": ingredient, "url": (row.get("url") or "").strip()},
                )
                if not created and product.ingredient_id != ingredient.id:
                    product.ingredient = ingredient
                    product.save(update_fields=["ingredient"])

                latest = product.prices.first()  # newest first
                if latest and latest.prices_bd == price:
                    unchanged += 1
                else:
                    Price.objects.create(store_product=product, prices_bd=price)
                    added += 1

        self.stdout.write(self.style.SUCCESS(
            f"Prices added: {added}, unchanged: {unchanged}, skipped: {skipped}."
        ))
