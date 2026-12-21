import csv
import time
from decimal import Decimal, InvalidOperation
from urllib.parse import urlparse

import requests
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from protego import Protego  # robots.txt parser that supports * and $ wildcards

from main_app.models import Ingredient, Price, StoreProduct, SuperMarket
from main_app.scraper import parse_pack, parse_product_page

USER_AGENT = "RecipeBuilderStudentProject/1.0 (personal, low-rate price lookup)"
VALID_UNITS = {"g", "ml", "pc"}


class Command(BaseCommand):
    help = "Fetch current Bahrain supermarket prices for the product URLs listed in a CSV file."

    def add_arguments(self, parser):
        parser.add_argument("targets", nargs="?", default="scrape_targets.csv")
        parser.add_argument("--supermarket", default="LuLu Hypermarket")
        parser.add_argument("--delay", type=float, default=2.0, help="Seconds between requests")
        parser.add_argument("--dry-run", action="store_true", help="Print what would be saved, save nothing")

    def handle(self, *args, **opts):
        try:
            f = open(opts["targets"], newline="", encoding="utf-8-sig")
        except FileNotFoundError:
            raise CommandError(f"File not found: {opts['targets']}")

        store = None
        if not opts["dry_run"]:
            store, _ = SuperMarket.objects.get_or_create(
                name=opts["supermarket"], defaults={"website": "https://gcc.luluhypermarket.com"}
            )

        robots_cache = {}
        saved = unchanged = failed = 0
        with f:
            rows = list(csv.DictReader(f))

        for number, row in enumerate(rows, start=2):
            url = (row.get("url") or "").strip()
            name = (row.get("ingredient") or "").strip()
            if not url or not name:
                continue

            ingredient = Ingredient.objects.filter(name__iexact=name).first()
            if ingredient is None:
                self.warn(number, f"unknown ingredient '{name}'")
                failed += 1
                continue
            if "-bh/" not in url:
                self.warn(number, "not a Bahrain page (URL must contain /en-bh/ or /ar-bh/)")
                failed += 1
                continue
            allowed, reason = self.allowed(url, robots_cache)
            if not allowed:
                self.warn(number, reason)
                failed += 1
                continue

            try:
                response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=30)
            except requests.RequestException as error:
                self.warn(number, f"request failed: {error}")
                failed += 1
                continue
            if response.status_code != 200:
                self.warn(number, f"HTTP {response.status_code}")
                failed += 1
                continue

            parsed = parse_product_page(response.text)
            if parsed is None:
                self.warn(number, "no price found on the page")
                failed += 1
                continue

            pack = self.pack_from_row(row) or parse_pack(parsed["name"])
            if pack is None:
                self.warn(number, f"could not read the pack size from '{parsed['name']}'; "
                                  "fill pack_size and pack_unit in the CSV")
                failed += 1
                continue
            size, unit = pack
            product_name = (parsed["name"] or name)[:255]

            self.stdout.write(f"{product_name}: BD {parsed['price']} for {size} {unit} ({parsed['source']})")
            if not opts["dry_run"]:
                result = self.save(store, ingredient, product_name, size, unit, url, parsed["price"])
                saved += result == "saved"
                unchanged += result == "unchanged"

            time.sleep(opts["delay"])

        summary = f"Saved: {saved}, unchanged: {unchanged}, failed: {failed}."
        if opts["dry_run"]:
            summary = f"Dry run, nothing saved. Failed: {failed}."
        self.stdout.write(self.style.SUCCESS(summary))

    def warn(self, row_number, message):
        self.stderr.write(f"Row {row_number}: {message}")

    def allowed(self, url, cache):
        """Check robots.txt for this URL. Returns (allowed, reason if not allowed)."""
        parts = urlparse(url)
        base = f"{parts.scheme}://{parts.netloc}"
        if base not in cache:
            try:
                response = requests.get(f"{base}/robots.txt", headers={"User-Agent": USER_AGENT}, timeout=30)
            except requests.RequestException as error:
                cache[base] = f"could not read robots.txt ({error}), skipped to be safe"
            else:
                if response.status_code == 200:
                    cache[base] = Protego.parse(response.text)
                elif response.status_code == 404:
                    cache[base] = True  # no robots.txt means no crawl rules
                else:
                    cache[base] = f"could not read robots.txt (HTTP {response.status_code}), skipped to be safe"
        rules = cache[base]
        if rules is True:
            return True, ""
        if isinstance(rules, str):
            return False, rules
        if rules.can_fetch(url, USER_AGENT):
            return True, ""
        return False, "disallowed by the site's robots.txt, skipped"

    @staticmethod
    def pack_from_row(row):
        size, unit = (row.get("pack_size") or "").strip(), (row.get("pack_unit") or "").strip().lower()
        if not size or unit not in VALID_UNITS:
            return None
        try:
            return Decimal(size), unit
        except InvalidOperation:
            return None

    @transaction.atomic
    def save(self, store, ingredient, product_name, size, unit, url, price):
        product, _ = StoreProduct.objects.get_or_create(
            supermarket=store, product_name=product_name, pack_size=size, pack_unit=unit,
            defaults={"ingredient": ingredient, "url": url},
        )
        latest = product.prices.first()  # newest first
        if latest and latest.prices_bd == price:
            return "unchanged"
        Price.objects.create(store_product=product, prices_bd=price)
        return "saved"