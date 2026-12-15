from django.contrib.auth import login as auth_login, logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm, SetPasswordForm
from django.contrib.auth.views import LoginView
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

import datetime

from django.db.models import Count

from core.forms import ForgotForm, ProfileForm, RegisterForm
from core.models import Favorite, Plan, Recipe, Tag, User, UserFollow


def home(request):
    """Домашняя панель：Мини-календарь на неделю + трехразовое питание на сегодня + уровень завершения на эту неделю + популярные рекомендации"""
    if not request.user.is_authenticated:
        return redirect('login')
    user = request.user
    today = datetime.date.today()
    monday = today - datetime.timedelta(days=today.weekday())
    days = [monday + datetime.timedelta(days=i) for i in range(7)]
    sunday = days[-1]

    plans = (Plan.objects.filter(user=user, plan_date__range=(monday, sunday))
             .prefetch_related('items__recipe'))
    by_day = {d: [] for d in days}
    for p in plans:
        if p.plan_date in by_day:
            by_day[p.plan_date].append(p)

    # мини-календарь на неделю：Ежедневная дата + цветовые точки запланированного типа приема пищи
    week_days = []
    for i, d in enumerate(days):
        week_days.append({
            'date': d,
            'weekday_char': 'Один, два, три, четыре, пять и шесть дней'[i],
            'is_today': d == today,
            'meals': [p.meal_type for p in by_day[d]],
        })

    # Завершение на этой неделе
    total = plans.count()
    done = sum(1 for p in plans if p.status == 'Завершенный')
    progress = round(done / total * 100) if total else 0

    # Трехразовое питание сегодня (завтрак/обед/ужин) → Первое блюдо)
    meals_today = []
    for mt, icon in [('завтрак', '🌅'), ('Обед', '☀️'), ('ужин', '🌙')]:
        ps = [p for p in by_day.get(today, []) if p.meal_type == mt]
        dish = None
        if ps:
            item = ps[0].items.first()
            dish = item.recipe if item else None
        meals_today.append({'meal_type': mt, 'icon': icon,
                            'plan': ps[0] if ps else None, 'dish': dish})

    # Рекомендуется для вас：Публикуйте популярные рецепты (за исключением ваших собственных)
    recos = (Recipe.objects.filter(is_public=True).exclude(user=user)
             .select_related('user').order_by('-like_count', '-favorite_count')[:5])

    hot_tags = Tag.objects.filter(recipe_tags__recipe__is_public=True).distinct()[:6]

    stats = {
        'recipes': user.recipes.count(),
        'plans': Plan.objects.filter(user=user).count(),
        'favorites': Favorite.objects.filter(user=user).count(),
    }

    # Панель рекомендаций справа：Список / Избранные / Популярные авторы / Stock Dots
    rec_list = list(recos[:4])
    feature_recipe = rec_list[0] if rec_list else user.recipes.first()
    if feature_recipe is None:
        feature_recipe = Recipe.objects.filter(is_public=True).first()

    popular_chefs = (User.objects.filter(recipes__is_public=True)
                     .annotate(fans=Count('followers', distinct=True))
                     .order_by('-fans', '-date_joined')[:4])
    chef_count = (User.objects.filter(recipes__is_public=True)
                  .values('id').distinct().count())

    ingredients = list(user.inventory.all()[:6])
    ingredient_count = user.inventory.count()

    # Третий шаг：Отдайте приоритет переходу к запланированному на сегодня режиму приготовления, в противном случае вернитесь к календарному расписанию.
    cook_plan = None
    for m in meals_today:
        if m['plan'] and m['dish']:
            cook_plan = m['plan']
            break

    return render(request, 'dashboard.html', {
        'week_days': week_days,
        'total': total, 'done': done, 'progress': progress,
        'meals_today': meals_today,
        'recos': recos, 'rec_list': rec_list,
        'feature_recipe': feature_recipe,
        'popular_chefs': popular_chefs, 'chef_count': chef_count,
        'hot_tags': hot_tags,
        'ingredients': ingredients, 'ingredient_count': ingredient_count,
        'cook_plan': cook_plan,
        'stats': stats,
    })


def register_view(request):
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            auth_login(request, user)
            return redirect('kitchen')
    else:
        form = RegisterForm()
    return render(request, 'auth/register.html', {'form': form})


class LoginView(LoginView):
    template_name = 'auth/login.html'
    redirect_authenticated_user = True


def logout_view(request):
    auth_logout(request)
    return redirect('login')


@login_required
def password_change_view(request):
    form = PasswordChangeForm(request.user, request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('profile')
    return render(request, 'auth/password_change.html', {'form': form})


def forgot_password_view(request):
    """Демонстрационная среда без службы электронной почты：Имя пользователя + адрес электронной почты. Установите новый пароль сразу после подтверждения личности (входить в систему не требуется)"""
    step = 1
    if request.method == 'POST':
        if 'username' in request.POST:
            form = ForgotForm(request.POST)
            if form.is_valid():
                user = User.objects.filter(
                    username=form.cleaned_data['username'],
                    email=form.cleaned_data['email']).first()
                if user is None:
                    form.add_error(None, 'Имя пользователя или адрес электронной почты не совпадают')
                else:
                    request.session['reset_uid'] = user.pk
                    step = 2
        else:
            user = User.objects.filter(pk=request.session.get('reset_uid', 0)).first()
            if user is None:
                return redirect('forgot')
            form = SetPasswordForm(user, request.POST)
            if form.is_valid():
                form.save()
                request.session.pop('reset_uid', None)
                return redirect('login')
            step = 2
    else:
        form = ForgotForm()
    return render(request, 'auth/forgot.html', {'form': form, 'step': step})


@login_required
def profile_view(request):
    user = request.user
    ctx = {
        'recipes_count': user.recipes.count(),
        'plans_count': user.plans.count(),
        'favorites_count': user.favorites.count(),
        'following_count': user.followings.count(),
        'followers_count': user.followers.count(),
        'public_count': user.recipes.filter(is_public=True).count(),
    }
    tab = request.GET.get('tab')
    if tab == 'following':
        ctx['follow_users'] = [f.following for f in user.followings.select_related('following')]
    elif tab == 'followers':
        ctx['follow_users'] = [f.follower for f in user.followers.select_related('follower')]
    return render(request, 'profile.html', ctx)


@login_required
def profile_edit_view(request):
    form = ProfileForm(request.POST or None, request.FILES or None, instance=request.user)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('profile')
    return render(request, 'profile_edit.html', {'form': form})


@login_required
def user_page_view(request, pk):
    """Просмотр общедоступных страниц других пользователей"""
    target = get_object_or_404(User, pk=pk)
    recipes = target.recipes.filter(is_public=True)
    followed = UserFollow.objects.filter(follower=request.user, following=target).exists()
    return render(request, 'user_page.html', {
        'target': target,
        'recipes': recipes,
        'followed': followed,
        'followers_count': target.followers.count(),
        'following_count': target.followings.count(),
    })


@login_required
@require_POST
def follow_toggle_view(request, pk):
    """Следовать/Отписаться (интерфейс JSON)"""
    target = get_object_or_404(User, pk=pk)
    if target == request.user:
        return JsonResponse({'error': 'Не могу сосредоточиться на себе'}, status=400)
    link, created = UserFollow.objects.get_or_create(follower=request.user, following=target)
    if not created:
        link.delete()
    return JsonResponse({'followed': created, 'followers': target.followers.count()})
