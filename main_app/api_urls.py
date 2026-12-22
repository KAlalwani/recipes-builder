from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import api_views as views

router = DefaultRouter()
router.register("ingredients", views.IngredientViewSet, basename="ingredient")
router.register("diet-tags", views.DietTagViewSet, basename="diettag")
router.register("tools", views.ToolViewSet, basename="tool")
router.register("supermarkets", views.SuperMarketViewSet, basename="supermarket")
router.register("recipes", views.RecipeViewSet, basename="recipe")
router.register("store-products", views.StoreProductViewSet, basename="storeproduct")
router.register("prices", views.PriceViewSet, basename="price")
router.register("stock", views.StockItemViewSet, basename="stockitem")
router.register("plans", views.SavedPlanViewSet, basename="savedplan")
router.register("reviews", views.ReviewViewSet, basename="review")

urlpatterns = [
    path("plan/", views.PlanView.as_view(), name="plan"),
    path("plan/swap/", views.SwapView.as_view(), name="plan-swap"),
    path("me/preferences/", views.MyPreferenceView.as_view(), name="my-preferences"),
    path("me/account/", views.MyAccountView.as_view(), name="my-account"),
    path("retailer-inquiries/", views.RetailerInquiryView.as_view(), name="retailer-inquiry"),
    path("", include(router.urls)),
]