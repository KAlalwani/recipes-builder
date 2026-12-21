from decimal import Decimal, InvalidOperation

from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    DietTag,
    Ingredient,
    Price,
    Recipe,
    SavedPlan,
    StockItem,
    StoreProduct,
    SuperMarket,
    Tool,
    UserPreference,
)
from .serializers import (
    DietTagSerializer,
    IngredientSerializer,
    PlanRequestSerializer,
    PriceSerializer,
    RecipeSerializer,
    SavedPlanListSerializer,
    SavedPlanSerializer,
    StockItemSerializer,
    StoreProductSerializer,
    SuperMarketSerializer,
    ToolSerializer,
    UserPreferenceSerializer,
)
from .services import generate_plan, plan_for_user


# ---------- Public, read-only reference data ----------
class IngredientViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Ingredient.objects.all()
    serializer_class = IngredientSerializer


class DietTagViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = DietTag.objects.all()
    serializer_class = DietTagSerializer


class ToolViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Tool.objects.all()
    serializer_class = ToolSerializer


class SuperMarketViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = SuperMarket.objects.all()
    serializer_class = SuperMarketSerializer


class RecipeViewSet(viewsets.ReadOnlyModelViewSet):
    """Filters: ?meal_type=lunch  ?diet=Vegetarian&diet=Vegan  ?search=chicken"""
    serializer_class = RecipeSerializer

    def get_queryset(self):
        qs = Recipe.objects.prefetch_related(
            "recipe_ingredients__ingredient", "steps", "diet_tags", "required_tools"
        )
        params = self.request.query_params
        if params.get("meal_type"):
            qs = qs.filter(meal_type=params["meal_type"])
        if params.get("search"):
            qs = qs.filter(title__icontains=params["search"])
        for diet in params.getlist("diet"):
            qs = qs.filter(diet_tags__name__iexact=diet)
        return qs


class StoreProductViewSet(viewsets.ReadOnlyModelViewSet):
    """Filters: ?supermarket=<id>  ?ingredient=<id>"""
    serializer_class = StoreProductSerializer

    def get_queryset(self):
        qs = StoreProduct.objects.prefetch_related("prices")
        params = self.request.query_params
        if params.get("supermarket"):
            qs = qs.filter(supermarket_id=params["supermarket"])
        if params.get("ingredient"):
            qs = qs.filter(ingredient_id=params["ingredient"])
        return qs


class PriceViewSet(viewsets.ReadOnlyModelViewSet):
    """Filter: ?store_product=<id> (newest first)"""
    serializer_class = PriceSerializer

    def get_queryset(self):
        qs = Price.objects.all()
        if self.request.query_params.get("store_product"):
            qs = qs.filter(store_product_id=self.request.query_params["store_product"])
        return qs


# ---------- Per-user data (login required) ----------
class StockItemViewSet(viewsets.ModelViewSet):
    serializer_class = StockItemSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return StockItem.objects.filter(user=self.request.user).select_related("ingredient")

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class MyPreferenceView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        pref, _ = UserPreference.objects.get_or_create(user=request.user)
        return Response(UserPreferenceSerializer(pref).data)

    def put(self, request):
        pref, _ = UserPreference.objects.get_or_create(user=request.user)
        serializer = UserPreferenceSerializer(pref, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


# ---------- Planner ----------
class PlanView(APIView):
    """POST a plan request. Either send filters, or {"use_preferences": true} while logged in."""
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = PlanRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data

        if d["use_preferences"]:
            if not request.user.is_authenticated:
                return Response({"detail": "Log in to use saved preferences."}, status=status.HTTP_401_UNAUTHORIZED)
            try:
                plan = plan_for_user(
                    request.user, days=d["days"], meal_types=d["meal_types"],
                    seed=d.get("seed"), allow_unpriced=d["allow_unpriced"],
                )
            except UserPreference.DoesNotExist:
                return Response({"detail": "Save your preferences first."}, status=status.HTTP_400_BAD_REQUEST)
            except ValueError as e:
                return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        else:
            plan = generate_plan(
                supermarket=d["supermarket"],
                servings=d["servings"],
                days=d["days"],
                meal_types=d["meal_types"],
                budget_bd=d.get("budget_bd"),
                diet_tag_ids=d["diet_tag_ids"],
                excluded_ingredient_ids=d["excluded_ingredient_ids"],
                tool_ids=d.get("tool_ids"),
                seed=d.get("seed"),
                allow_unpriced=d["allow_unpriced"],
                estimate_missing=d["estimate_missing"],
            )
        return Response(plan)


class SavedPlanViewSet(viewsets.ModelViewSet):
    """The logged-in user's saved plans. The list is light; open one to get the full plan."""
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        return SavedPlan.objects.filter(user=self.request.user).select_related("supermarket")

    def get_serializer_class(self):
        return SavedPlanListSerializer if self.action == "list" else SavedPlanSerializer

    def perform_create(self, serializer):
        plan = serializer.validated_data["plan"]
        try:
            total = Decimal(str(plan.get("total_cost_bd", 0))).quantize(Decimal("0.001"))
        except InvalidOperation:
            total = Decimal("0")
        name = serializer.validated_data.get("name") or timezone.now().strftime("Plan %d %b %Y")
        serializer.save(user=self.request.user, total_cost_bd=total, name=name)