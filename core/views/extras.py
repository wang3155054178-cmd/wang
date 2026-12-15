import datetime
import re

from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from core.forms import InventoryForm
from core.models import Inventory, Plan, PlanItem, ShoppingItem, ShoppingList


@login_required
def favorites_view(request):
    recipes = [f.recipe for f in request.user.favorites.select_related('recipe__user')]
    return render(request, 'favorites.html', {'recipes': recipes})


def _parse_quantity(q):
    """Пучок '200грамм' разделить на (200.0, 'грамм'), Возврат, если синтаксический анализ не удался (None, оригинальный)"""
    m = re.match(r'^\s*([\d.]+)\s*(\S*)\s*$', q or '')
    if not m:
        return None, (q or '').strip()
    return float(m.group(1)), m.group(2)


@login_required
def shopping_view(request):
    lists = request.user.shopping_lists.prefetch_related('items')
    # Выбор даты по умолчанию — понедельник.~В воскресенье пользователи могут самостоятельно менять даты начала и окончания.
    today = datetime.date.today()
    monday = today - datetime.timedelta(days=today.weekday())
    return render(request, 'shopping.html', {
        'lists': lists,
        'default_start': monday.isoformat(),
        'default_end': (monday + datetime.timedelta(days=6)).isoformat(),
    })


def _plans_for_week(user, start, end):
    """Получите реальный план на определенную неделю (включительно):попадает непосредственно в диапазон + дублирующиеся проекты плана.
    В соответствии с правилами повторения для просмотра календаря calendar_view (ежедневно/еженедельно/две недели),
    и нажмите (дата, Тип питания) Удалите дубликаты и убедитесь, что список покупок точно соответствует блюдам, указанным в календаре."""
    week_days = []
    d = start
    while d <= end:
        week_days.append(d)
        d += datetime.timedelta(days=1)

    result = {}  # date -> {meal_type: plan}
    plans = Plan.objects.filter(user=user).exclude(status='Отменено') \
                        .prefetch_related('items__recipe__ingredients')

    for p in plans:
        hits = []
        if start <= p.plan_date <= end:
            hits.append(p.plan_date)
        if p.repeat_rule != 'Не повторяется' and p.plan_date <= end:
            for day in week_days:
                if day <= p.plan_date:
                    continue
                delta = (day - p.plan_date).days
                hit = (p.repeat_rule == 'каждый день' or
                       (p.repeat_rule == 'еженедельно' and delta % 7 == 0) or
                       (p.repeat_rule == 'каждые две недели' and delta % 14 == 0))
                if hit:
                    hits.append(day)
        for day in set(hits):
            by_meal = result.setdefault(day, {})
            by_meal.setdefault(p.meal_type, p)  # Для обеда в тот же день останется только один предмет.
    return result


@login_required
def shopping_generate_view(request):
    """Автоматически суммируйте ингредиенты в соответствии с планом и создавайте список покупок (по одному приему пищи или по индивидуальному диапазону дат).
    интервальный алгоритм:Пользователь выбирает дату начала и окончания + повтор планового проецирования + пропорциональное преобразование копий + автоматическая проверка, есть ли такая у пользователя дома."""
    plan = None
    if request.POST.get('plan_id'):
        # Поколение с одним приемом пищи:только эта еда
        plan = get_object_or_404(Plan, pk=request.POST['plan_id'], user=request.user)
        start = end = plan.plan_date
        week_plan_map = {plan.plan_date: {plan.meal_type: plan}} if plan.status != 'Отменено' else {}
        title = f'список покупок:{plan.plan_date} {plan.meal_type}'
    else:
        # Создается на основе диапазона дат начала и окончания, выбранного пользователем; по умолчанию используется понедельник этой недели~Воскресенье
        def _parse_date(value, fallback):
            try:
                return datetime.date.fromisoformat(value)
            except (TypeError, ValueError):
                return fallback

        today = datetime.date.today()
        default_start = today - datetime.timedelta(days=today.weekday())
        start = _parse_date(request.POST.get('start', ''), default_start)
        end = _parse_date(request.POST.get('end', ''), start + datetime.timedelta(days=6))
        # Поменяйте конец раньше начала, чтобы избежать пустых интервалов.
        if end < start:
            start, end = end, start
        week_plan_map = _plans_for_week(request.user, start, end)
        title = f'список покупок {start} ~ {end}'

    # Суммируйте ингредиенты:в соответствии с (имя, единица) Группировка; количество пропорционально увеличивается в соответствии с запланированным количеством порций/базовым размером порции
    agg = {}  # (name, unit) -> [total_num, raw_text_set]
    for day in sorted(week_plan_map):
        for meal_plan in week_plan_map[day].values():
            for pi in meal_plan.items.all():
                recipe = pi.recipe
                if not recipe:
                    continue
                ratio = (pi.servings or 0) / (recipe.servings or 1) or 1
                for ing in recipe.ingredients.all():
                    name = (ing.name or '').strip()
                    if not name:
                        continue
                    num, unit = _parse_quantity(ing.quantity)
                    key = (name, unit or '')
                    entry = agg.setdefault(key, [0.0, set()])
                    if num is not None:
                        entry[0] += num * ratio
                    else:
                        entry[1].add((ing.quantity or '').strip() or 'Соответствующая сумма')

    in_stock = set(Inventory.objects.filter(user=request.user)
                   .values_list('ingredient_name', flat=True))

    # Если один и тот же диапазон создается повторно, сначала удалите старый список с тем же именем, чтобы избежать накопления нескольких одинаковых заголовков.
    ShoppingList.objects.filter(user=request.user, title=title).delete()
    shopping_list = ShoppingList.objects.create(user=request.user, title=title, plan=plan)
    ShoppingItem.objects.bulk_create([
        ShoppingItem(
            shopping_list=shopping_list,
            ingredient_name=name,
            # quantity Укажите только числовое значение/исходный текст, а модуль unit поместите отдельно и оставьте в шаблоне для сращивания, чтобы избежать дублирования.
            quantity=(f'{total:g}' if total else ' / '.join(sorted(raws)) or 'Соответствующая сумма'),
            unit=unit if total else '',
            is_bought=name in in_stock,  # По умолчанию отмечены те, которые уже есть дома.
        )
        for (name, unit), (total, raws) in agg.items()
    ])
    return redirect('shopping')


@login_required
def shopping_toggle_view(request, item_id):
    item = get_object_or_404(ShoppingItem, pk=item_id,
                             shopping_list__user=request.user)
    item.is_bought = not item.is_bought
    item.save(update_fields=['is_bought'])
    return JsonResponse({'is_bought': item.is_bought})


@login_required
def shopping_delete_view(request, list_id):
    get_object_or_404(ShoppingList, pk=list_id, user=request.user).delete()
    return redirect('shopping')


@login_required
def inventory_view(request):
    if request.method == 'POST':
        if 'delete_id' in request.POST:
            Inventory.objects.filter(id=request.POST['delete_id'],
                                     user=request.user).delete()
            return redirect('inventory')
        form = InventoryForm(request.POST)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.user = request.user
            obj.save()
            return redirect('inventory')
    else:
        form = InventoryForm()
    all_items = list(request.user.inventory.all())
    today = datetime.date.today()
    expired_count = sum(1 for i in all_items if i.expire_date and i.expire_date < today)
    today_count = sum(1 for i in all_items if i.expire_date == today)
    fresh_count = sum(1 for i in all_items if not i.expire_date or i.expire_date > today)

    # Статистические карточки можно щелкнуть для фильтрации:all/fresh/today/expired
    filt = request.GET.get('filter', 'all')
    if filt == 'fresh':
        items = [i for i in all_items if not i.expire_date or i.expire_date > today]
    elif filt == 'today':
        items = [i for i in all_items if i.expire_date == today]
    elif filt == 'expired':
        items = [i for i in all_items if i.expire_date and i.expire_date < today]
    else:
        filt = 'all'
        items = all_items
    return render(request, 'inventory.html', {
        'form': form,
        'items': items,
        'today': today,
        'active_filter': filt,
        'total_count': len(all_items),
        'expired_count': expired_count,
        'today_count': today_count,
        'fresh_count': fresh_count,
    })
