from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.shortcuts import redirect, render, get_object_or_404
from .models import Recipe, SavedPlan


def home(request):
    return render(request, 'home.html')


def signup(request):
    if request.user.is_authenticated:
        return redirect('/dashboard')

    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('/dashboard')
    else:
        form = UserCreationForm()

    return render(request, 'registration/signup.html', {'form': form})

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