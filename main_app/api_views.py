from decimal import Decimal, InvalidOperation

from django.db.models import Avg, Count, Exists, F, FloatField, OuterRef, Q, Subquery
from django.utils import timezone
from rest_framework import generics, status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from .models import (
    DietTag,
    Ingredient,
    Price,
    Recipe,
    RecipeIngredient,
    Review,
    SavedPlan,
    StockItem,
    StoreProduct,
    SuperMarket,
    Tool,
    UserPreference,
)
from .serializers import (
    AccountSerializer,
    DietTagSerializer,
    IngredientSerializer,
    PlanRequestSerializer,
    PriceSerializer,
    RecipeSerializer,
    RetailerInquirySerializer,
    ReviewSerializer,
    SavedPlanListSerializer,
    SavedPlanSerializer,
    StockItemSerializer,
    StoreProductSerializer,
    SuperMarketSerializer,
    SwapRequestSerializer,
    ToolSerializer,
    UserPreferenceSerializer,
)
from .services import (
    generate_plan,
    plan_for_user,
    swap_recipe,
    user_ratings,
    user_stock,
)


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


SORTS = {
    "title": F("title").asc(),
    "time": F("prep_time_min").asc(),
    "calories": F("calories_per_serving").asc(nulls_last=True),
    "rating": F("avg_rating").desc(nulls_last=True),
}


class RecipeViewSet(viewsets.ReadOnlyModelViewSet):
    """Filters: ?search=chicken rice (every word must match the title or an ingredient)
    ?exclude=peanut,egg or ?exclude_ingredient_ids=1&exclude_ingredient_ids=2
    (ingredients to avoid)  ?meal_type=lunch  ?diet=Vegetarian&diet=Vegan
    ?max_time=30 (minutes)  ?max_calories=600  ?min_rating=4  ?sort=title|time|calories|rating"""
    serializer_class = RecipeSerializer

    def get_queryset(self):
        reviews = Review.objects.filter(recipe=OuterRef("pk")).order_by().values("recipe")
        qs = Recipe.objects.annotate(
            avg_rating=Subquery(reviews.annotate(a=Avg("stars")).values("a"), output_field=FloatField()),
            review_count=Subquery(reviews.annotate(c=Count("id")).values("c")),
        ).prefetch_related("recipe_ingredients__ingredient", "steps", "diet_tags", "required_tools")

        params = self.request.query_params
        if params.get("meal_type"):
            qs = qs.filter(meal_type=params["meal_type"])
        for word in params.get("search", "").split():
            qs = qs.filter(
                Q(title__icontains=word)
                | Exists(RecipeIngredient.objects.filter(recipe=OuterRef("pk"), ingredient__name__icontains=word))
            )
        for word in (w.strip() for w in params.get("exclude", "").split(",")):
            if word:
                qs = qs.exclude(
                    Exists(RecipeIngredient.objects.filter(recipe=OuterRef("pk"), ingredient__name__icontains=word))
                )
        raw_excluded_ids = params.getlist("exclude_ingredient_ids")
        try:
            excluded_ids = [int(value) for value in raw_excluded_ids]
        except ValueError as exc:
            raise ValidationError({"exclude_ingredient_ids": "Enter valid ingredient IDs."}) from exc
        if excluded_ids:
            qs = qs.exclude(
                Exists(RecipeIngredient.objects.filter(recipe=OuterRef("pk"), ingredient_id__in=excluded_ids))
            )
        for diet in params.getlist("diet"):
            qs = qs.filter(diet_tags__name__iexact=diet)
        for param, lookup in (("max_time", "prep_time_min__lte"), ("max_calories", "calories_per_serving__lte"),
                              ("min_rating", "avg_rating__gte")):
            try:
                if params.get(param):
                    qs = qs.filter(**{lookup: float(params[param])})
            except ValueError:
                pass
        return qs.order_by(SORTS.get(params.get("sort"), F("title").asc()), "id")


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


# ---------- Reviews: public to read, login to write, only the author can edit or delete ----------
class IsOwner(BasePermission):
    def has_object_permission(self, request, view, obj):
        return obj.user_id == request.user.id


class ReviewViewSet(viewsets.ModelViewSet):
    """Filters: ?recipe=<id>  ?mine=1 (your own reviews)"""
    serializer_class = ReviewSerializer
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_permissions(self):
        if self.action in ("partial_update", "destroy"):
            return [IsAuthenticated(), IsOwner()]
        if self.action == "create":
            return [IsAuthenticated()]
        return [AllowAny()]

    def get_queryset(self):
        qs = Review.objects.select_related("user", "recipe")
        params = self.request.query_params
        if params.get("recipe"):
            qs = qs.filter(recipe_id=params["recipe"])
        if params.get("mine") and self.request.user.is_authenticated:
            qs = qs.filter(user=self.request.user)
        return qs

    def create(self, request, *args, **kwargs):
        """One review per user and recipe: posting again updates your review."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        review, created = Review.objects.update_or_create(
            user=request.user, recipe=data["recipe"],
            defaults={"stars": data["stars"], "comment": data.get("comment", "")},
        )
        return Response(self.get_serializer(review).data,
                        status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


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


class MyAccountView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(AccountSerializer(request.user).data)

    def patch(self, request):
        serializer = AccountSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


# ---------- Planner ----------
def _plan_total(plan):
    try:
        return Decimal(str(plan.get("total_cost_bd", 0))).quantize(Decimal("0.001"))
    except InvalidOperation:
        return Decimal("0")


class PlanView(APIView):
    """POST a plan request. Either send filters, or {"use_preferences": true} while logged in.
    Logged-in users' stock and ratings are applied automatically."""
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = PlanRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        user = request.user if request.user.is_authenticated else None

        if d["use_preferences"]:
            if user is None:
                return Response({"detail": "Log in to use saved preferences."}, status=status.HTTP_401_UNAUTHORIZED)
            try:
                plan = plan_for_user(
                    user, days=d["days"], meal_types=d["meal_types"],
                    seed=d.get("seed"), allow_unpriced=d["allow_unpriced"],
                    max_calories_per_day=d.get("max_calories_per_day"),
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
                max_calories_per_day=d.get("max_calories_per_day"),
                diet_tag_ids=d["diet_tag_ids"],
                excluded_ingredient_ids=d["excluded_ingredient_ids"],
                tool_ids=d.get("tool_ids"),
                stock=user_stock(user) if user and d["use_stock"] else None,
                ratings=user_ratings(user) if user else None,
                seed=d.get("seed"),
                allow_unpriced=d["allow_unpriced"],
                estimate_missing=d["estimate_missing"],
            )
        return Response(plan)


class SwapView(APIView):
    """Replace one meal of a plan with a different recipe and recalculate the grocery list."""
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = SwapRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        if "supermarket" not in d:
            return Response({"supermarket": ["Required."]}, status=status.HTTP_400_BAD_REQUEST)
        user = request.user if request.user.is_authenticated else None
        try:
            plan = swap_recipe(
                plan=d["plan"], day=d["day"], slot=d["slot"],
                supermarket=d["supermarket"],
                servings=d["servings"],
                budget_bd=d.get("budget_bd"),
                max_calories_per_day=d.get("max_calories_per_day"),
                diet_tag_ids=d["diet_tag_ids"],
                excluded_ingredient_ids=d["excluded_ingredient_ids"],
                tool_ids=d.get("tool_ids"),
                stock=user_stock(user) if user and d["use_stock"] else None,
                ratings=user_ratings(user) if user else None,
                seed=d.get("seed"),
                allow_unpriced=d["allow_unpriced"],
                estimate_missing=d["estimate_missing"],
            )
        except (ValueError, KeyError, TypeError):
            return Response({"detail": "That meal is not in the plan."}, status=status.HTTP_400_BAD_REQUEST)
        if plan is None:
            if d.get("max_calories_per_day") is not None:
                detail = (
                    "No other recipe fits this meal with your filters, budget, "
                    "and daily calorie maximum."
                )
            else:
                detail = "No other recipe fits this meal with your filters and budget."
            return Response(
                {"detail": detail},
                status=status.HTTP_409_CONFLICT,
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
        name = serializer.validated_data.get("name") or timezone.now().strftime("Plan %d %b %Y")
        serializer.save(user=self.request.user, total_cost_bd=_plan_total(serializer.validated_data["plan"]), name=name)

    def perform_update(self, serializer):
        if "plan" in serializer.validated_data:  # e.g. after swapping a recipe
            serializer.save(total_cost_bd=_plan_total(serializer.validated_data["plan"]))
        else:
            serializer.save()


# ---------- Retailer contact form ----------
class InquiryThrottle(AnonRateThrottle):
    rate = "5/hour"


class RetailerInquiryView(generics.CreateAPIView):
    serializer_class = RetailerInquirySerializer
    permission_classes = [AllowAny]
    throttle_classes = [InquiryThrottle]