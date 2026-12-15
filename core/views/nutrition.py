"""Профиль питания, ежедневная статистика питания, история просмотров (требования технического задания 2/3/4/5/11)."""
import datetime

from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from core.models import Plan


@login_required
def nutrition_view(request):
    """Персональный дашборд по питанию:BMR / TDEE / Рекомендуемые калории + оценка запланированного потребления на сегодня."""
    user = request.user
    today = datetime.date.today()

    # Для всех запланированных на сегодня рецептов (несколько блюд за один прием пищи) нажмите recipe, чтобы подсчитать калории после сброса веса.
    today_recipes = {}
    plans = Plan.objects.filter(user=user, plan_date=today) \
                        .exclude(status='Отменено') \
                        .prefetch_related('items__recipe')
    for plan in plans:
        for item in plan.items.all():
            if item.recipe:
                today_recipes[item.recipe.pk] = item.recipe
    recipes = list(today_recipes.values())
    consumed = sum((r.calories or 0) for r in recipes)

    bmr = user.bmr()
    tdee = user.tdee()
    target = user.recommended_calories()
    return render(request, 'nutrition.html', {
        'today': today,
        'recipes': recipes,
        'consumed': consumed,
        'bmr': bmr,
        'tdee': tdee,
        'target': target,
        'remaining': (target - consumed) if target is not None else None,
        'profile_complete': bool(user.height and user.weight and user.date_of_birth),
    })


@login_required
def history_view(request):
    """Просмотреть историю:Рецепты, которые пользователь недавно просматривал."""
    recipes = [h.recipe for h in request.user.view_history.select_related('recipe__user')]
    return render(request, 'history.html', {'recipes': recipes})
