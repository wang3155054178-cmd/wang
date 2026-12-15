"""Автоматизированное тестирование основных бизнес-процессов.

крышка:Сертификация, рецепты CRUD и разрешения, взаимодействие с сообществом, планы питания,
Списки покупок, расчеты питания, история посещений и действия, связанные с повышением безопасности.
"""
import datetime

from django.test import TestCase
from django.urls import reverse

from core.models import (Category, Comment, Favorite, Ingredient, Plan,
                         PlanItem, Recipe, Step, User, ViewHistory)


class BaseUserMixin:
    """Вспомогательный метод для создания тестовых пользователей."""

    @classmethod
    def make_user(cls, username, **kwargs):
        defaults = dict(email=f'{username}@example.com', password='TestPass123!')
        defaults.update(kwargs)
        return User.objects.create_user(username=username, **defaults)


# ---------------------------------------------------------------- Сертификация
class AuthTests(BaseUserMixin, TestCase):
    def test_register_creates_user_and_default_categories(self):
        resp = self.client.post(reverse('register'), {
            'username': 'newbie', 'email': 'newbie@example.com',
            'nickname': 'новичок', 'password1': 'Str0ngPass!x', 'password2': 'Str0ngPass!x',
        })
        self.assertEqual(resp.status_code, 302)
        user = User.objects.get(username='newbie')
        self.assertEqual(user.nickname, 'новичок')
        # Регистрация сигналов должна создать 6 категорий системных предустановок.
        self.assertEqual(user.categories.filter(is_system=True).count(), 6)

    def test_login_page_open_to_anonymous(self):
        self.assertEqual(self.client.get(reverse('login')).status_code, 200)

    def test_protected_pages_redirect_anonymous(self):
        for name in ('kitchen', 'calendar', 'favorites', 'nutrition', 'history'):
            with self.subTest(name=name):
                resp = self.client.get(reverse(name))
                self.assertEqual(resp.status_code, 302)
                self.assertIn('/login/', resp.url)

    def test_logout(self):
        user = self.make_user('u1')
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse('logout')).status_code, 302)
        self.assertNotIn('_auth_user_id', self.client.session)


# ---------------------------------------------------------------- рецепт
class RecipeTests(BaseUserMixin, TestCase):
    def setUp(self):
        self.owner = self.make_user('owner')
        self.other = self.make_user('other')
        self.recipe = Recipe.objects.create(
            user=self.owner, name='Томатная яичница', cook_time=15,
            difficulty='легко сделать', is_public=True, status='published', calories=200)
        Ingredient.objects.create(recipe=self.recipe, name='помидор', quantity='2индивидуальный', sort_order=1)
        Step.objects.create(recipe=self.recipe, step_num=1, instruction='Взбить яйца')

    def test_kitchen_only_shows_own_recipes(self):
        self.client.force_login(self.other)
        resp = self.client.get(reverse('kitchen'))
        self.assertNotContains(resp, 'Томатная яичница')

    def test_visible_to(self):
        self.assertTrue(self.recipe.visible_to(self.owner))
        self.assertTrue(self.recipe.visible_to(self.other))  # общественный
        private = Recipe.objects.create(user=self.owner, name='Частное блюдо', is_public=False)
        self.assertFalse(private.visible_to(self.other))

    def test_private_recipe_forbidden_for_other(self):
        private = Recipe.objects.create(user=self.owner, name='Частное блюдо', is_public=False)
        self.client.force_login(self.other)
        resp = self.client.get(reverse('recipe_detail', args=[private.pk]))
        self.assertEqual(resp.status_code, 403)

    def test_edit_foreign_recipe_returns_404(self):
        self.client.force_login(self.other)
        resp = self.client.get(reverse('recipe_edit', args=[self.recipe.pk]))
        self.assertEqual(resp.status_code, 404)

    def test_delete_foreign_recipe_returns_404(self):
        self.client.force_login(self.other)
        resp = self.client.post(reverse('recipe_delete', args=[self.recipe.pk]))
        self.assertEqual(resp.status_code, 404)

    def test_copy_recipe_creates_private_copy(self):
        self.client.force_login(self.other)
        resp = self.client.get(reverse('recipe_copy', args=[self.recipe.pk]))
        self.assertEqual(resp.status_code, 302)
        copy = Recipe.objects.get(name='Томатная яичница (копия)')
        self.assertEqual(copy.user, self.other)
        self.assertFalse(copy.is_public)
        self.assertEqual(copy.ingredients.count(), 1)

    def test_allergen_warning(self):
        self.other.allergens = 'помидор,арахис'
        self.other.save()
        self.assertEqual(self.recipe.allergen_warnings(self.other), ['помидор'])


# ---------------------------------------------------------------- взаимодействие с сообществом
class CommunityTests(BaseUserMixin, TestCase):
    def setUp(self):
        self.owner = self.make_user('owner')
        self.actor = self.make_user('actor')
        self.recipe = Recipe.objects.create(
            user=self.owner, name='общественное блюдо', is_public=True, status='published')

    def test_like_toggle_and_counter(self):
        self.client.force_login(self.actor)
        url = reverse('like_toggle', args=[self.recipe.pk])
        r1 = self.client.post(url)
        self.assertTrue(r1.json()['liked'])
        r2 = self.client.post(url)
        self.assertFalse(r2.json()['liked'])
        self.recipe.refresh_from_db()
        self.assertEqual(self.recipe.like_count, 0)

    def test_favorite_toggle(self):
        self.client.force_login(self.actor)
        url = reverse('favorite_toggle', args=[self.recipe.pk])
        self.assertTrue(self.client.post(url).json()['favorited'])
        self.assertTrue(Favorite.objects.filter(recipe=self.recipe, user=self.actor).exists())

    def test_interaction_requires_post(self):
        self.client.force_login(self.actor)
        for name in ('like_toggle', 'favorite_toggle'):
            with self.subTest(name=name):
                resp = self.client.get(reverse(name, args=[self.recipe.pk]))
                self.assertEqual(resp.status_code, 405)

    def test_private_recipe_interaction_forbidden(self):
        private = Recipe.objects.create(user=self.owner, name='частный', is_public=False)
        self.client.force_login(self.actor)
        resp = self.client.post(reverse('like_toggle', args=[private.pk]))
        self.assertEqual(resp.status_code, 403)

    def test_comment_create_and_delete(self):
        self.client.force_login(self.actor)
        resp = self.client.post(reverse('add_comment', args=[self.recipe.pk]),
                                {'content': 'вкусный!'})
        self.assertEqual(resp.status_code, 302)
        comment = Comment.objects.get(recipe=self.recipe, user=self.actor)
        resp = self.client.post(reverse('comment_delete', args=[comment.pk]))
        self.assertEqual(resp.status_code, 302)
        self.assertFalse(Comment.objects.filter(pk=comment.pk).exists())

    def test_comment_delete_requires_post(self):
        comment = Comment.objects.create(recipe=self.recipe, user=self.actor, content='x')
        self.client.force_login(self.actor)
        self.assertEqual(self.client.get(reverse('comment_delete', args=[comment.pk])).status_code, 405)

    def test_cannot_delete_others_comment(self):
        comment = Comment.objects.create(recipe=self.recipe, user=self.owner, content='x')
        self.client.force_login(self.actor)
        resp = self.client.post(reverse('comment_delete', args=[comment.pk]))
        self.assertEqual(resp.status_code, 403)

    def test_discover_search_and_filter(self):
        self.client.force_login(self.actor)
        resp = self.client.get(reverse('discover'), {'q': 'блюдо'})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'общественное блюдо')


# ---------------------------------------------------------------- Планирование и покупки
class PlanTests(BaseUserMixin, TestCase):
    def setUp(self):
        self.user = self.make_user('planner')
        self.client.force_login(self.user)
        self.recipe = Recipe.objects.create(user=self.user, name='рис', is_public=False)
        Ingredient.objects.create(recipe=self.recipe, name='Рис', quantity='200грамм')

    def test_calendar_page(self):
        self.assertEqual(self.client.get(reverse('calendar')).status_code, 200)

    def test_plan_create_with_items(self):
        data = {
            'plan_date': datetime.date.today().isoformat(), 'meal_type': 'ужин',
            'people_num': '2', 'repeat_rule': 'Не повторяется', 'status': 'Что нужно сделать',
            'item-TOTAL_FORMS': '1', 'item-INITIAL_FORMS': '0',
            'item-0-recipe': str(self.recipe.pk), 'item-0-servings': '2',
        }
        resp = self.client.post(reverse('plan_create'), data)
        self.assertEqual(resp.status_code, 302)
        plan = Plan.objects.get(user=self.user)
        self.assertEqual(plan.items.count(), 1)

    def test_duplicate_same_day_meal_merges(self):
        """Повторяющиеся создания одного и того же типа еды в один и тот же день должны быть объединены, и второй план не будет создан."""
        data = {
            'plan_date': datetime.date.today().isoformat(), 'meal_type': 'ужин',
            'people_num': '2', 'repeat_rule': 'Не повторяется', 'status': 'Что нужно сделать',
            'item-TOTAL_FORMS': '1', 'item-INITIAL_FORMS': '0',
            'item-0-recipe': str(self.recipe.pk), 'item-0-servings': '2',
        }
        self.client.post(reverse('plan_create'), data)
        self.client.post(reverse('plan_create'), data)
        self.assertEqual(Plan.objects.filter(user=self.user,
                         plan_date=datetime.date.today(), meal_type='ужин').count(), 1)

    def test_shopping_quantity_no_duplicate_unit(self):
        """Количество и единицы списка покупок не должны повторяться (например, миллилитры миллилитры)"""
        plan = Plan.objects.create(user=self.user, plan_date=datetime.date.today())
        PlanItem.objects.create(plan=plan, recipe=self.recipe, servings=2)
        self.client.post(reverse('shopping_generate'), {'plan_id': str(plan.pk)})
        from core.models import ShoppingList
        item = ShoppingList.objects.get(user=self.user).items.get(ingredient_name='Рис')
        self.assertEqual(item.quantity, '200')
        self.assertEqual(item.unit, 'грамм')

    def test_plan_status_and_delete(self):
        plan = Plan.objects.create(user=self.user, plan_date=datetime.date.today())
        resp = self.client.post(reverse('plan_status', args=[plan.pk]), {'status': 'Завершенный'})
        self.assertEqual(resp.status_code, 302)
        plan.refresh_from_db()
        self.assertEqual(plan.status, 'Завершенный')
        resp = self.client.post(reverse('plan_delete', args=[plan.pk]))
        self.assertEqual(resp.status_code, 302)
        self.assertFalse(Plan.objects.filter(pk=plan.pk).exists())

    def test_foreign_plan_forbidden(self):
        other = self.make_user('other')
        plan = Plan.objects.create(user=other, plan_date=datetime.date.today())
        self.assertEqual(self.client.get(reverse('plan_detail', args=[plan.pk])).status_code, 404)

    def test_shopping_generation(self):
        plan = Plan.objects.create(user=self.user, plan_date=datetime.date.today())
        PlanItem.objects.create(plan=plan, recipe=self.recipe, servings=2)
        resp = self.client.post(reverse('shopping_generate'), {'plan_id': str(plan.pk)})
        self.assertEqual(resp.status_code, 302)
        from core.models import ShoppingList
        sl = ShoppingList.objects.get(user=self.user)
        self.assertTrue(sl.items.filter(ingredient_name='Рис').exists())

    def test_weekly_generate_includes_repeats_and_scales_servings(self):
        """Генерировать по неделям:Содержит повторяющиеся плановые проекции, дозировка увеличивается пропорционально количеству копий."""
        from core.models import ShoppingList
        monday = datetime.date(2026, 12, 14)  # в понедельник
        # Один разовый план (понедельник), один еженедельный повторяющийся план (начиная со среды 16 декабря)
        p1 = Plan.objects.create(user=self.user, plan_date=monday, meal_type='Обед')
        PlanItem.objects.create(plan=p1, recipe=self.recipe, servings=2)  # Базовая часть 2 → 200грамм
        p2 = Plan.objects.create(user=self.user,
                                 plan_date=datetime.date(2026, 12, 16),
                                 meal_type='ужин', repeat_rule='еженедельно')
        # 8доля человека = В 4 раза больше стандартной порции на 2 человек → Рис 800г/раз; прогнозировался дважды: 16 декабря и 23 декабря.
        PlanItem.objects.create(plan=p2, recipe=self.recipe, servings=8)
        resp = self.client.post(reverse('shopping_generate'), {
            'start': datetime.date(2026, 12, 14).isoformat(),
            'end': datetime.date(2026, 12, 20).isoformat(),
        })
        self.assertEqual(resp.status_code, 302)
        sl = ShoppingList.objects.get(user=self.user)
        # Интервал 12/14~12/20, В том числе понедельник 200г + среда(12/16)800грамм = 1000грамм
        item = sl.items.get(ingredient_name='Рис')
        self.assertEqual(item.quantity, '1000')
        self.assertEqual(item.unit, 'грамм')

    def test_shopping_custom_date_range(self):
        """Пользовательский диапазон дат начала и окончания:Суммируются только планы внутри диапазона, и их уже не приходится нормировать на всю неделю."""
        from core.models import ShoppingList
        # 12/14 понедельник 200г; Среда 16.12 200г
        for day in (datetime.date(2026, 12, 14), datetime.date(2026, 12, 16)):
            plan = Plan.objects.create(user=self.user, plan_date=day, meal_type='ужин')
            PlanItem.objects.create(plan=plan, recipe=self.recipe, servings=2)
        # Выбирайте только 15.12.~12/15, Должно включать только ничего после 16 декабря и ничего до 14 декабря. → Список пуст
        self.client.post(reverse('shopping_generate'), {
            'start': '2026-12-15', 'end': '2026-12-15',
        })
        sl = ShoppingList.objects.filter(user=self.user).order_by('-id').first()
        self.assertEqual(sl.items.count(), 0)
        # Выберите 14 декабря~12/16 → Два раза, всего по 400 грамм.
        self.client.post(reverse('shopping_generate'), {
            'start': '2026-12-14', 'end': '2026-12-16',
        })
        sl = ShoppingList.objects.filter(user=self.user).order_by('-id').first()
        self.assertEqual(sl.items.get(ingredient_name='Рис').quantity, '400')

    def test_inventory_stat_filter(self):
        """Фильтр карточек статистики запасов:Каждый элемент фильтра возвращает ингредиенты только в соответствующем статусе."""
        from core.models import Inventory
        today = datetime.date.today()
        Inventory.objects.create(user=self.user, ingredient_name='Свежий', expire_date=today + datetime.timedelta(days=3))
        Inventory.objects.create(user=self.user, ingredient_name='Истекший', expire_date=today - datetime.timedelta(days=1))
        r_fresh = self.client.get(reverse('inventory') + '?filter=fresh')
        r_expired = self.client.get(reverse('inventory') + '?filter=expired')
        self.assertContains(r_fresh, 'Свежий')
        self.assertNotContains(r_fresh, '<b>Истекший</b>')
        self.assertContains(r_expired, 'Истекший')
        self.assertNotContains(r_expired, '<b>Свежий</b>')


# ---------------------------------------------------------------- Питание и история
class NutritionAndHistoryTests(BaseUserMixin, TestCase):
    def test_nutrition_calculation(self):
        user = self.make_user('healthy', date_of_birth=datetime.date(1995, 1, 1),
                              height=175, weight='70.0',
                              activity_level='moderate', goal='maintain')
        self.assertIsNotNone(user.bmr())
        self.assertIsNotNone(user.tdee())
        self.assertAlmostEqual(user.tdee(), round(user.bmr() * 1.55))
        self.assertEqual(user.recommended_calories(), user.tdee())

    def test_nutrition_without_profile(self):
        user = self.make_user('noinfo')
        self.assertIsNone(user.bmr())
        self.assertIsNone(user.tdee())

    def test_recommended_calories_manual_target(self):
        user = self.make_user('target', daily_calorie_target=1800)
        self.assertEqual(user.recommended_calories(), 1800)

    def test_nutrition_page_and_history(self):
        user = self.make_user('viewer')
        self.client.force_login(user)
        recipe = Recipe.objects.create(user=user, name='Исторические блюда', is_public=True)
        self.assertEqual(self.client.get(reverse('nutrition')).status_code, 200)
        self.client.get(reverse('recipe_detail', args=[recipe.pk]))
        self.assertTrue(ViewHistory.objects.filter(user=user, recipe=recipe).exists())
        resp = self.client.get(reverse('history'))
        self.assertContains(resp, 'Исторические блюда')
