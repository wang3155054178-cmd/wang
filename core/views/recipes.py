from django import forms as dj_forms
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from core.forms import CategoryForm, CommentForm, IngredientForm, RecipeForm, StepForm
from core.models import Ingredient, Recipe, RecipeTag, Step, Tag, ViewHistory


def _split_tags(raw):
    return [t.strip() for t in raw.replace(', ', ',').replace(', ', ',').split(',') if t.strip()]


def _save_tags(recipe, raw):
    RecipeTag.objects.filter(recipe=recipe).delete()
    for name in _split_tags(raw):
        tag, _ = Tag.objects.get_or_create(name=name)
        RecipeTag.objects.create(recipe=recipe, tag=tag)


IngredientFormSet = dj_forms.modelformset_factory(
    Ingredient, form=IngredientForm, extra=4, can_delete=True)
StepFormSet = dj_forms.modelformset_factory(
    Step, form=StepForm, extra=4, can_delete=True)


@login_required
def kitchen_view(request):
    """моя кухня:Мой список рецептов поддерживает фильтрацию по категории и названию."""
    recipes = Recipe.objects.filter(user=request.user).select_related('category')
    cat = request.GET.get('cat', '')
    q = request.GET.get('q', '')
    if cat:
        recipes = recipes.filter(category_id=cat)
    if q:
        recipes = recipes.filter(name__icontains=q)
    return render(request, 'kitchen.html', {
        'recipes': recipes,
        'categories': request.user.categories.all(),
        'current_cat': cat,
        'q': q,
    })


@login_required
def categories_view(request):
    if request.method == 'POST':
        if 'delete_id' in request.POST:
            Category.objects.filter(id=request.POST['delete_id'],
                                    user=request.user, is_system=False).delete()
            return redirect('categories')
        form = CategoryForm(request.POST)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.user = request.user
            obj.save()
            return redirect('categories')
    else:
        form = CategoryForm()
    return render(request, 'categories.html', {
        'form': form,
        'categories': request.user.categories.all(),
    })


@login_required
def recipe_create_view(request):
    if request.method == 'POST':
        form = RecipeForm(request.POST, request.FILES, user=request.user)
        ing_formset = IngredientFormSet(request.POST, request.FILES,
                                        queryset=Ingredient.objects.none(), prefix='ing')
        step_formset = StepFormSet(request.POST, request.FILES,
                                   queryset=Step.objects.none(), prefix='step')
        if form.is_valid() and ing_formset.is_valid() and step_formset.is_valid():
            with transaction.atomic():
                recipe = form.save(commit=False)
                recipe.user = request.user
                recipe.save()
                for f in ing_formset:
                    if f.has_changed() and not f.cleaned_data.get('DELETE'):
                        obj = f.save(commit=False)
                        obj.recipe = recipe
                        if obj.sort_order is None:
                            obj.sort_order = recipe.ingredients.count()
                        obj.save()
                for f in step_formset:
                    if f.has_changed() and not f.cleaned_data.get('DELETE'):
                        obj = f.save(commit=False)
                        obj.recipe = recipe
                        if obj.step_num is None:
                            obj.step_num = recipe.steps.count() + 1
                        obj.save()
                _save_tags(recipe, request.POST.get('tags', ''))
            return redirect('recipe_detail', pk=recipe.pk)
    else:
        form = RecipeForm(user=request.user)
        ing_formset = IngredientFormSet(queryset=Ingredient.objects.none(), prefix='ing')
        step_formset = StepFormSet(queryset=Step.objects.none(), prefix='step')
    return render(request, 'recipe_form.html', {
        'form': form, 'ing_formset': ing_formset, 'step_formset': step_formset,
        'tags_raw': '', 'is_create': True,
    })


def _recipe_detail_ctx(request, recipe):
    user = request.user
    comments = recipe.comments.select_related('user')
    liked = favorited = False
    if user.is_authenticated:
        liked = recipe.likes.filter(user=user).exists()
        favorited = recipe.favorites.filter(user=user).exists()
    return {
        'recipe': recipe,
        'comments': comments,
        'comment_form': CommentForm(),
        'liked': liked,
        'favorited': favorited,
        'warnings': recipe.allergen_warnings(user) if user.is_authenticated else [],
        'is_owner': user.is_authenticated and user == recipe.user,
        'tag_names': [rt.tag.name for rt in recipe.recipe_tags.select_related('tag')],
    }


@login_required
def recipe_detail_view(request, pk):
    recipe = get_object_or_404(Recipe, pk=pk)
    if not recipe.visible_to(request.user):
        return render(request, '403.html', status=403)
    if request.user != recipe.user:
        # Используйте F() Выражения увеличиваются атомарно, чтобы избежать потери просмотров страниц при параллельном выполнении.
        from django.db.models import F
        Recipe.objects.filter(pk=pk).update(view_count=F('view_count') + 1)
        recipe.view_count += 1
    # Запись истории просмотров (по одному на пользователя + рецепт, только время обновления для повторного просмотра)
    ViewHistory.objects.update_or_create(user=request.user, recipe=recipe)
    return render(request, 'recipe_detail.html', _recipe_detail_ctx(request, recipe))


@login_required
def recipe_edit_view(request, pk):
    recipe = get_object_or_404(Recipe, pk=pk, user=request.user)
    if request.method == 'POST':
        form = RecipeForm(request.POST, request.FILES, instance=recipe, user=request.user)
        ing_formset = IngredientFormSet(request.POST, request.FILES,
                                        queryset=recipe.ingredients.all(), prefix='ing')
        step_formset = StepFormSet(request.POST, request.FILES,
                                   queryset=recipe.steps.all(), prefix='step')
        if form.is_valid() and ing_formset.is_valid() and step_formset.is_valid():
            with transaction.atomic():
                recipe = form.save()
                for f in ing_formset:
                    if f.cleaned_data.get('DELETE'):
                        if f.instance.pk:
                            f.instance.delete()
                    elif f.has_changed() or f.instance.pk:
                        obj = f.save(commit=False)
                        obj.recipe = recipe
                        obj.save()
                for f in step_formset:
                    if f.cleaned_data.get('DELETE'):
                        if f.instance.pk:
                            f.instance.delete()
                    elif f.has_changed() or f.instance.pk:
                        obj = f.save(commit=False)
                        obj.recipe = recipe
                        obj.save()
                _save_tags(recipe, request.POST.get('tags', ''))
            return redirect('recipe_detail', pk=recipe.pk)
    else:
        form = RecipeForm(instance=recipe, user=request.user)
        ing_formset = IngredientFormSet(queryset=recipe.ingredients.all(), prefix='ing')
        step_formset = StepFormSet(queryset=recipe.steps.all(), prefix='step')
    tags_raw = ', '.join(rt.tag.name for rt in recipe.recipe_tags.select_related('tag'))
    return render(request, 'recipe_form.html', {
        'form': form, 'ing_formset': ing_formset, 'step_formset': step_formset,
        'tags_raw': tags_raw, 'is_create': False, 'recipe': recipe,
    })


@login_required
def recipe_delete_view(request, pk):
    recipe = get_object_or_404(Recipe, pk=pk, user=request.user)
    if request.method == 'POST':
        recipe.delete()
        return redirect('kitchen')
    return render(request, 'recipe_confirm_delete.html', {'recipe': recipe})


@login_required
def copy_recipe_view(request, pk):
    """Копируйте рецепты других людей в свою библиотеку рецептов одним щелчком мыши (по умолчанию копии являются личными)."""
    recipe = get_object_or_404(Recipe, pk=pk)
    if not recipe.visible_to(request.user):
        return render(request, '403.html', status=403)
    with transaction.atomic():
        new = Recipe.objects.create(
            user=request.user,
            category=request.user.categories.filter(name=recipe.category.name).first()
            if recipe.category else None,
            name=f'{recipe.name} (копия)',
            description=recipe.description,
            cover=recipe.cover,
            cook_time=recipe.cook_time,
            difficulty=recipe.difficulty,
            servings=recipe.servings,
            calories=recipe.calories,
            tips=recipe.tips,
            is_public=False,
            status='draft',
        )
        for ing in recipe.ingredients.all():
            Ingredient.objects.create(recipe=new, name=ing.name, quantity=ing.quantity,
                                      sort_order=ing.sort_order)
        for step in recipe.steps.all():
            Step.objects.create(recipe=new, step_num=step.step_num,
                                instruction=step.instruction, photo=step.photo)
        for rt in recipe.recipe_tags.select_related('tag'):
            RecipeTag.objects.create(recipe=new, tag=rt.tag)
    return redirect('recipe_edit', pk=new.pk)
