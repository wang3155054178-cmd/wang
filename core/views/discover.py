from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core.forms import CommentForm
from core.models import Comment, Favorite, Like, Recipe, UserFollow


@login_required
def discover_view(request):
    """Дискавери Плаза：Каскадное отображение общедоступных рецептов поддерживает поиск/фильтрацию/сортировку."""
    recipes = Recipe.objects.filter(is_public=True, status='published') \
        .select_related('user', 'category')
    q = request.GET.get('q', '').strip()
    tag = request.GET.get('tag', '').strip()
    cat = request.GET.get('cat', '').strip()
    author = request.GET.get('author', '').strip()
    sort = request.GET.get('sort', 'latest')
    if q:
        recipes = recipes.filter(name__icontains=q)
    if tag:
        recipes = recipes.filter(recipe_tags__tag__name=tag)
    if cat:
        recipes = recipes.filter(category__name=cat)
    if author:
        recipes = recipes.filter(user__nickname__icontains=author) | \
                  recipes.filter(user__username__icontains=author)
    recipes = recipes.order_by('-like_count' if sort == 'hot' else '-create_time') \
                      .distinct()

    user = request.user
    liked_ids = set(Like.objects.filter(user=user).values_list('recipe_id', flat=True))
    fav_ids = set(Favorite.objects.filter(user=user).values_list('recipe_id', flat=True))
    from core.models import Tag
    hot_tags = Tag.objects.filter(recipe_tags__recipe__is_public=True).distinct()[:12]
    return render(request, 'discover.html', {
        'recipes': recipes,
        'liked_ids': liked_ids,
        'fav_ids': fav_ids,
        'q': q, 'tag': tag, 'cat': cat, 'author': author, 'sort': sort,
        'hot_tags': hot_tags,
    })


@login_required
@require_POST
def like_toggle_view(request, pk):
    recipe = get_object_or_404(Recipe, pk=pk)
    if not recipe.visible_to(request.user):
        return JsonResponse({'error': 'У вас нет разрешения на доступ к этому рецепту'}, status=403)
    link, created = Like.objects.get_or_create(user=request.user, recipe=recipe)
    if not created:
        link.delete()
    count = Like.objects.filter(recipe=recipe).count()
    Recipe.objects.filter(pk=pk).update(like_count=count)
    return JsonResponse({'liked': created, 'count': count})


@login_required
@require_POST
def favorite_toggle_view(request, pk):
    recipe = get_object_or_404(Recipe, pk=pk)
    if not recipe.visible_to(request.user):
        return JsonResponse({'error': 'У вас нет разрешения на доступ к этому рецепту'}, status=403)
    link, created = Favorite.objects.get_or_create(user=request.user, recipe=recipe)
    if not created:
        link.delete()
    count = Favorite.objects.filter(recipe=recipe).count()
    Recipe.objects.filter(pk=pk).update(favorite_count=count)
    return JsonResponse({'favorited': created, 'count': count})


@login_required
@require_POST
def add_comment_view(request, pk):
    recipe = get_object_or_404(Recipe, pk=pk)
    if not recipe.visible_to(request.user):
        return render(request, '403.html', status=403)
    if request.method == 'POST':
        form = CommentForm(request.POST)
        if form.is_valid():
            Comment.objects.create(recipe=recipe, user=request.user,
                                   content=form.cleaned_data['content'])
    return redirect('recipe_detail', pk=pk)


@login_required
@require_POST
def comment_delete_view(request, pk):
    comment = get_object_or_404(Comment, pk=pk)
    if comment.user == request.user or comment.recipe.user == request.user:
        recipe_pk = comment.recipe_id
        comment.delete()
        return redirect('recipe_detail', pk=recipe_pk)
    return render(request, '403.html', status=403)
