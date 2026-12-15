import datetime

from django import forms as dj_forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render

from core.forms import DayPhotoForm, PlanForm, PlanItemForm
from core.models import DayPhoto, Inventory, Plan, PlanItem, Recipe


PlanItemFormSet = dj_forms.modelformset_factory(
    PlanItem, form=PlanItemForm, extra=5, can_delete=False)

WEEKDAYS_SHORT = ('Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс')
WEEKDAYS_FULL = ('Понедельник', 'Вторник', 'Среда', 'Четверг',
                 'Пятница', 'Суббота', 'Воскресенье')
MONTHS = ('', 'января', 'февраля', 'марта', 'апреля', 'мая', 'июня',
          'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря')
MONTHS_NOMINATIVE = ('', 'Январь', 'Февраль', 'Март', 'Апрель', 'Май', 'Июнь',
                     'Июль', 'Август', 'Сентябрь', 'Октябрь', 'Ноябрь', 'Декабрь')


@login_required
def calendar_view(request):
    """календарь еды:Календарь с картинками блюд дня; поддерживает загрузку реальных фотографий и отображение их по дням"""
    def parse_date(value, fallback):
        try:
            return datetime.date.fromisoformat(value or '')
        except (TypeError, ValueError):
            return fallback

    anchor = parse_date(request.POST.get('anchor') or request.GET.get('date'),
                        datetime.date.today())
    selected_hint = parse_date(request.POST.get('photo_date') or request.GET.get('day'),
                               anchor)

    # диапазон месяцев:Понедельник — первая строка, воскресенье — последняя строка.
    first_day = anchor.replace(day=1)
    grid_start = first_day - datetime.timedelta(days=first_day.weekday())
    if anchor.month == 12:
        last_day = anchor.replace(year=anchor.year + 1, month=1, day=1) - datetime.timedelta(days=1)
    else:
        last_day = anchor.replace(month=anchor.month + 1, day=1) - datetime.timedelta(days=1)
    grid_end = last_day + datetime.timedelta(days=6 - last_day.weekday())
    days = []
    d = grid_start
    while d <= grid_end:
        days.append(d)
        d += datetime.timedelta(days=1)

    photo_form = DayPhotoForm(user=request.user, initial={'date': selected_hint})
    if request.method == 'POST':
        delete_id = request.POST.get('delete_photo_id')
        if delete_id:
            DayPhoto.objects.filter(id=delete_id, user=request.user).delete()
            messages.success(request, 'Эта фотография календаря была удалена')
        else:
            photo_form = DayPhotoForm(request.POST, request.FILES, user=request.user)
            if photo_form.is_valid():
                photo = photo_form.save(commit=False)
                photo.user = request.user
                photo.save()
                messages.success(request, 'Фотографии блюд размещены в календаре.')
                return HttpResponseRedirect(
            f'{request.path}?date={anchor.isoformat()}&day={selected_hint.isoformat()}')
            messages.error(request, 'Не удалось загрузить фотографию. Проверьте формат файла и обязательные поля.')
        return HttpResponseRedirect(
            f'{request.path}?date={anchor.isoformat()}&day={selected_hint.isoformat()}')

    # данные планирования
    plans = Plan.objects.filter(user=request.user,
                                plan_date__range=(grid_start, grid_end)) \
                        .prefetch_related('items__recipe')
    by_day = {d: [] for d in days}
    for p in plans:
        if p.plan_date in by_day:
            by_day[p.plan_date].append(p)

    repeats = Plan.objects.filter(user=request.user).exclude(repeat_rule='Не повторяется') \
                          .prefetch_related('items__recipe')
    for p in repeats:
        if p.plan_date > grid_end:
            continue
        for d in days:
            if d == p.plan_date:
                continue
            delta = (d - p.plan_date).days
            if delta < 0:
                continue
            hit = (p.repeat_rule == 'каждый день' or
                   (p.repeat_rule == 'еженедельно' and delta % 7 == 0) or
                   (p.repeat_rule == 'каждые две недели' and delta % 14 == 0))
            if hit:
                p.repeat_occurrence = True
                by_day[d].append(p)

    # защита:В один и тот же день сохраняется только один план для одного и того же типа питания, чтобы избежать некорректных исторических данных, показывающих несколько карточек одного и того же типа питания.
    for d, day_plans in by_day.items():
        seen_meals = set()
        deduped = []
        for p in day_plans:
            if p.meal_type in seen_meals:
                continue
            seen_meals.add(p.meal_type)
            deduped.append(p)
        by_day[d] = deduped

    # Фотографии календаря, загруженные пользователями
    photos = DayPhoto.objects.filter(user=request.user,
                                     date__range=(grid_start, grid_end)) \
                             .select_related('recipe')
    photos_by_day = {}
    for ph in photos:
        photos_by_day.setdefault(ph.date, []).append(ph)

    meal_order = {'завтрак': 0, 'Обед': 1, 'ужин': 2, 'Дополнительное питание': 3}
    meal_emoji = {'завтрак': '🥞', 'Обед': '🍱', 'ужин': '🍲', 'Дополнительное питание': '🍪'}

    # Иллюстрированная стена:Размещайте изображение на обложке только на тех датах, где на самом деле расположены блюда/фотографии, а остальные даты оставляйте пустыми.
    # Галерея Doudi используется только для"Комплектация есть, но сама посуда без крышки."date, пустая дата никогда не будет указана.
    gallery = []
    try:
        for rec in Recipe.objects.exclude(cover='').order_by('pk'):
            if rec.cover and rec.cover.url not in gallery:
                gallery.append(rec.cover.url)
    except Exception:
        gallery = []
    if not gallery:
        from django.conf import settings
        gallery = [settings.MEDIA_URL + 'covers/kele_jichi.jpg']

    day_preview = {}
    for day in days:
        covers = []   # Реальные фотографии дня URL (фото + запланированная обложка блюда)
        for ph in photos_by_day.get(day, []):
            if ph.photo:
                covers.append(ph.photo.url)
        sorted_ps = sorted(by_day.get(day, []),
                           key=lambda p: meal_order.get(p.meal_type, 99))
        dish_count = 0
        for p in sorted_ps:
            for item in p.items.all():
                dish_count += 1
                recipe = item.recipe
                if recipe.cover:
                    covers.append(recipe.cover.url)

        photo_count = len(photos_by_day.get(day, []))
        plan_count = len(by_day.get(day, []))
        has_schedule = plan_count > 0 or photo_count > 0
        # Публикуйте фотографии только после согласования:Приоритет будет отдан реальному прикрытию. В противном случае, если композиция есть, но обложка отсутствует, воспользуйтесь фотогалереей; оставьте пустые даты пустыми.
        if covers:
            cover_url = covers[0]
        elif has_schedule:
            cover_url = gallery[(day.day - 1) % len(gallery)]
        else:
            cover_url = ''
        day_preview[day] = {
            'cover_url': cover_url,
            'real': bool(covers),          # Это реальная картина блюда дня?
            'total': max(len(covers), dish_count + photo_count),
            'plans': plan_count,
            'photos': photo_count,
            'has_schedule': has_schedule,
        }

    selected_date = selected_hint if selected_hint in days else anchor
    # Сетка календаря будет выделена только тогда, когда пользователь действительно нажмет на определенный день (URL с параметром day);
    # При простом переключении месяцев ячейки не выделяются, а в сведениях справа по-прежнему отображается первый день месяца.
    explicit_pick = bool(request.GET.get('day') or request.POST.get('photo_date'))
    selected_plans = sorted(by_day.get(selected_date, []),
                            key=lambda p: meal_order.get(p.meal_type, 99))
    selected_day_photos = photos_by_day.get(selected_date, [])

    month_meals = sum(len(v) for v in by_day.values())
    prev_month = (first_day - datetime.timedelta(days=1)).replace(day=1)
    next_month = (first_day + datetime.timedelta(days=32)).replace(day=1)

    return render(request, 'calendar.html', {
        'days': days,
        'by_day': by_day,
        'day_preview': day_preview,
        'prev_period': prev_month.isoformat(),
        'next_period': next_month.isoformat(),
        'anchor': anchor,
        'month_label': f'{MONTHS_NOMINATIVE[anchor.month]} {anchor.year}',
        'month_meals': month_meals,
        'selected_date': selected_date,
        'selected_label': (f'{selected_date.day} {MONTHS[selected_date.month]} '
                           f'{selected_date.year}'),
        'selected_weekday': WEEKDAYS_FULL[selected_date.weekday()],
        'weekday_names': WEEKDAYS_SHORT,
        'explicit_pick': explicit_pick,
        'selected_plans': selected_plans,
        'selected_day_photos': selected_day_photos,
        'day_photos': photos_by_day,
        'photo_form': photo_form,
    })


def _save_items(plan, formset):
    for f in formset:
        if not f.cleaned_data or f.cleaned_data.get('DELETE'):
            continue
        recipe = f.cleaned_data.get('recipe')
        if not recipe:
            continue
        PlanItem.objects.update_or_create(
            plan=plan, recipe=recipe,
            defaults={'servings': f.cleaned_data.get('servings') or 2})


@login_required
def plan_create_view(request):
    if request.method == 'POST':
        form = PlanForm(request.POST)
        formset = PlanItemFormSet(request.POST, queryset=PlanItem.objects.none(),
                                  prefix='item', form_kwargs={'user': request.user})
        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                # Разрешен только один план для одного и того же типа питания в один и тот же день.:Если оно уже существует, объедините с ним это блюдо, чтобы избежать дублирования.
                plan = Plan.objects.filter(
                    user=request.user,
                    plan_date=form.cleaned_data['plan_date'],
                    meal_type=form.cleaned_data['meal_type'],
                ).first()
                if plan is None:
                    plan = form.save(commit=False)
                    plan.user = request.user
                    plan.save()
                    created = True
                else:
                    created = False
                    # Синхронизировать поля, не относящиеся к блюду, такие как время/количество людей.
                    plan.meal_time = form.cleaned_data.get('meal_time')
                    plan.people_num = form.cleaned_data.get('people_num') or plan.people_num
                    plan.save(update_fields=['meal_time', 'people_num'])
                _save_items(plan, formset)
            if created:
                messages.success(request, 'План создан')
            else:
                messages.success(request, 'Включено в план питания в тот же день')
            return redirect('plan_detail', pk=plan.pk)
    else:
        init = {}
        if request.GET.get('date'):
            init['plan_date'] = request.GET['date']
        if request.GET.get('meal'):
            init['meal_type'] = request.GET['meal']
        form = PlanForm(initial=init)
        formset = PlanItemFormSet(queryset=PlanItem.objects.none(), prefix='item',
                                  form_kwargs={'user': request.user})
    return render(request, 'plan_form.html', {
        'form': form, 'formset': formset, 'is_create': True,
    })


@login_required
def plan_edit_view(request, pk):
    plan = get_object_or_404(Plan, pk=pk, user=request.user)
    if request.method == 'POST':
        form = PlanForm(request.POST, instance=plan)
        formset = PlanItemFormSet(request.POST, queryset=plan.items.all(),
                                  prefix='item', form_kwargs={'user': request.user})
        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                form.save()
                plan.items.all().delete()
                _save_items(plan, formset)
            return redirect('plan_detail', pk=plan.pk)
    else:
        form = PlanForm(instance=plan)
        formset = PlanItemFormSet(queryset=plan.items.all(), prefix='item',
                                  form_kwargs={'user': request.user})
    return render(request, 'plan_form.html', {
        'form': form, 'formset': formset, 'is_create': False, 'plan': plan,
    })


@login_required
def plan_detail_view(request, pk):
    plan = get_object_or_404(Plan, pk=pk, user=request.user)
    items = plan.items.select_related('recipe')
    dish_warnings = {item.recipe_id: item.recipe.allergen_warnings(request.user)
                     for item in items}
    # Советы по инвентарю:Какие ингредиенты, использованные в этом блюде, уже есть у вас дома?
    stock_names = set(Inventory.objects.filter(user=request.user)
                      .values_list('ingredient_name', flat=True))
    return render(request, 'plan_detail.html', {
        'plan': plan,
        'items': items,
        'dish_warnings': dish_warnings,
        'stock_names': stock_names,
    })


@login_required
def plan_status_view(request, pk):
    plan = get_object_or_404(Plan, pk=pk, user=request.user)
    status = request.POST.get('status')
    if status in ('Что нужно сделать', 'Кулинария', 'Завершенный', 'Отменено'):
        plan.status = status
        plan.save(update_fields=['status'])
    return redirect('plan_detail', pk=pk)


@login_required
def plan_delete_view(request, pk):
    plan = get_object_or_404(Plan, pk=pk, user=request.user)
    if request.method == 'POST':
        plan.delete()
        return redirect('calendar')
    return render(request, 'plan_confirm_delete.html', {'plan': plan})


@login_required
def cooking_mode_view(request, pk):
    """режим приготовления:Просмотр пошаговых блюд на весь экран"""
    plan = get_object_or_404(Plan, pk=pk, user=request.user)
    dishes = []
    for item in plan.items.select_related('recipe'):
        dishes.append({
            'recipe': item.recipe,
            'servings': item.servings,
            'ingredients': item.recipe.ingredients.all(),
            'steps': item.recipe.steps.all(),
            'warnings': item.recipe.allergen_warnings(request.user),
        })
    return render(request, 'cooking_mode.html', {'plan': plan, 'dishes': dishes})


@login_required
def add_to_plan_view(request, pk):
    """Подробности из рецепта"Присоединяйтесь к программе напрямую":Выбирайте себе еду дня"""
    recipe = get_object_or_404(Recipe, pk=pk)
    if not recipe.visible_to(request.user):
        return render(request, '403.html', status=403)
    warnings = recipe.allergen_warnings(request.user)
    if request.method == 'POST':
        plan = get_object_or_404(Plan, pk=request.POST.get('plan_id'), user=request.user)
        servings = request.POST.get('servings') or plan.people_num
        PlanItem.objects.update_or_create(plan=plan, recipe=recipe,
                                          defaults={'servings': servings})
        return redirect('plan_detail', pk=plan.pk)
    plans = Plan.objects.filter(user=request.user).exclude(status='Отменено') \
                        .order_by('plan_date', 'meal_time')
    return render(request, 'add_to_plan.html', {
        'recipe': recipe, 'plans': plans, 'warnings': warnings,
    })