from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError

from main_app.models import DietTag, SuperMarket
from main_app.services import generate_plan


class Command(BaseCommand):
    help = "Print a sample meal plan and grocery list (for testing the planner)."

    def add_arguments(self, parser):
        parser.add_argument("supermarket", help="Exact supermarket name, e.g. 'Estimated (placeholder)'")
        parser.add_argument("--servings", type=int, default=2)
        parser.add_argument("--meals", type=int, default=3)
        parser.add_argument("--budget", type=Decimal, default=None)
        parser.add_argument("--diet", action="append", default=[], help="Diet tag name; repeatable")
        parser.add_argument("--seed", type=int, default=None)

    def handle(self, *args, **opts):
        try:
            store = SuperMarket.objects.get(name=opts["supermarket"])
        except SuperMarket.DoesNotExist:
            raise CommandError(f"No supermarket named '{opts['supermarket']}'")

        tag_ids = []
        for name in opts["diet"]:
            tag = DietTag.objects.filter(name__iexact=name).first()
            if tag is None:
                raise CommandError(f"Unknown diet tag '{name}'")
            tag_ids.append(tag.id)

        plan = generate_plan(
            supermarket=store, servings=opts["servings"], meals_count=opts["meals"],
            budget_bd=opts["budget"], diet_tag_ids=tag_ids, seed=opts["seed"],
        )

        self.stdout.write("\nRecipes:")
        for r in plan["recipes"]:
            self.stdout.write(f"  - {r['title']} ({r['meal_type']}, ~{r['calories_per_serving']} kcal/serving)")
        self.stdout.write("\nGrocery list:")
        for l in plan["grocery_list"]:
            self.stdout.write(
                f"  {l['packs']} x {l['product']} - BD {l['cost_bd']:.3f} "
                f"(need {l['needed']} {l['unit']}, pack {l['pack_size']} {l['unit']})"
            )
        if plan["unpriced"]:
            self.stdout.write(f"\nNo price for: {', '.join(plan['unpriced'])}")
        self.stdout.write(self.style.SUCCESS(f"\nTotal: BD {plan['total_cost_bd']:.3f}"))
        for n in plan["notes"]:
            self.stdout.write(self.style.WARNING(n))