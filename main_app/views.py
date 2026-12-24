from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.shortcuts import redirect, render, get_object_or_404
from .models import DietTag, PROFILE_ICON_CHOICES, Recipe, SavedPlan, SuperMarket, Tool, UserPreference


def home(request):
    return render(request, 'home.html')


def signup(request):
    if request.user.is_authenticated:
        return redirect('/dashboard')

    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            supermarket_id = request.POST.get("supermarket")
            preference = UserPreference.objects.create(
                user=user,
                profile_icon=request.POST.get("profile_icon", ""),
                preferred_supermarket=(
                    SuperMarket.objects.filter(id=supermarket_id).first()
                    if supermarket_id
                    else None
                ),
                budget_bd=request.POST.get("budget") or None,
                servings=request.POST.get("servings") or 1,
            )
            preference.dietary_restrictions.set(request.POST.getlist("diet"))
            preference.avalibale_tools.set(request.POST.getlist("tool"))
            login(request, user)
            return redirect('/dashboard/')
    else:
        form = UserCreationForm()

    return render(request, 'registration/signup.html', {
        'form': form,
        'profile_icons': PROFILE_ICON_CHOICES,
        'supermarkets': sorted(
            SuperMarket.objects.all(),
            key=lambda store: (store.name != "Estimated (placeholder)", store.name.casefold()),
        ),
        'diet_tags': DietTag.objects.order_by("name"),
        'tools': Tool.objects.order_by("name"),
    })

def recipes(request):
    return render(request, 'recipes.html')

def recipe_detail(request, recipe_id):
    get_object_or_404(Recipe, pk=recipe_id)
    return render(request, 'recipe_detail.html', {'recipe_id': recipe_id})

@login_required
def dashboard(request):
    return render(request, 'dashboard.html')

@login_required
def plan_generated(request):
    return render(request, 'plan_generated.html')

@login_required
def stock(request):
    return render(request, 'stock.html')

@login_required
def plans(request):
    return render(request, 'plans.html')

@login_required
def plan_detail(request, plan_id):
    get_object_or_404(SavedPlan, pk=plan_id, user=request.user)
    return render(request, 'plan_detail.html', {'plan_id': plan_id})

@login_required
def profile(request):
    return render(request, 'profile.html')

def retailers(request):
    return render(request, 'retailers.html')