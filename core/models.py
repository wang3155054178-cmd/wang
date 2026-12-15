import datetime

from django.contrib.auth.models import AbstractUser
from django.db import models


# 1. Пользовательская таблица (User)
class User(AbstractUser):
    nickname = models.CharField('Никнейм', max_length=50, blank=True)
    bio = models.CharField('Профиль', max_length=255, blank=True)
    avatar = models.ImageField('аватар', upload_to='avatars/', blank=True, null=True)
    preferences = models.CharField('диетические предпочтения', max_length=255, blank=True,
                                   help_text='нравиться:Слегка острый, без кориандра')
    allergens = models.CharField('аллергены', max_length=255, blank=True,
                                 help_text='нравиться:Арахис, морепродукты, кратные запятыми.')
    # —— Пищевой профиль (техническое задание 2):тело/деятельность/цель/ограничение)——
    date_of_birth = models.DateField('Дата рождения', null=True, blank=True)
    height = models.PositiveIntegerField('высота(cm)', null=True, blank=True)
    weight = models.DecimalField('масса(kg)', max_digits=5, decimal_places=1,
                                 null=True, blank=True)
    ACTIVITY_LEVELS = [
        ('sedentary', 'Сидячий образ жизни (небольшие упражнения)'),
        ('light', 'Легкая активность (1-3 дня в неделю)'),
        ('moderate', 'Умеренная активность (3-5 дней в неделю)'),
        ('active', 'Высокая интенсивность (6-7 дней в неделю)'),
    ]
    activity_level = models.CharField('Уровень активности', max_length=20, choices=ACTIVITY_LEVELS,
                                      blank=True, default='')
    GOALS = [
        ('lose', 'потеря жира'), ('maintain', 'Держать'), ('gain', 'Наращивание мышечной массы'),
    ]
    goal = models.CharField('цели в области питания', max_length=20, choices=GOALS, blank=True, default='')
    daily_calorie_target = models.PositiveIntegerField('Ежедневная цель по калориям(kcal)', null=True, blank=True)

    class Meta:
        db_table = 'user'

    def __str__(self):
        return self.nickname or self.username

    ACTIVITY_FACTORS = {'sedentary': 1.2, 'light': 1.375, 'moderate': 1.55, 'active': 1.725}

    def bmr(self):
        """Базальный уровень метаболизма (формула Mifflin-St Jeor, нейтральное среднее значение, когда пол неизвестен).
        Возвращает None, если отсутствуют рост/вес/возраст."""
        if not (self.height and self.weight and self.date_of_birth):
            return None
        age = (datetime.date.today() - self.date_of_birth).days // 365
        # 10*kg + 6.25*cm - 5*age + 5(Нейтральная константа, среднее значение мужчин и женщин составляет 5/-161, а 5 – это компромисс, который смещается в сторону мужчин.
        # Здесь используется общее приближение, когда пол неизвестен.:+5)
        return 10 * float(self.weight) + 6.25 * self.height - 5 * age + 5

    def tdee(self):
        """Общее ежедневное потребление = основной обмен × Коэффициент активности; недостающие данные возвращают None."""
        base = self.bmr()
        if base is None:
            return None
        return round(base * self.ACTIVITY_FACTORS.get(self.activity_level, 1.2))

    def recommended_calories(self):
        """Рекомендовать ежедневную калорийность в соответствии с целями питания; отдавать приоритет целям, установленным пользователем вручную."""
        if self.daily_calorie_target:
            return self.daily_calorie_target
        tdee = self.tdee()
        if tdee is None:
            return None
        delta = {'lose': -400, 'maintain': 0, 'gain': 300}.get(self.goal, 0)
        return max(1200, tdee + delta)


# 2. Таблица классификации (Category)
class Category(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='categories', verbose_name='Пользователь')
    name = models.CharField('Название категории', max_length=50)
    is_system = models.BooleanField('Системные настройки', default=False)

    class Meta:
        db_table = 'category'
        verbose_name = verbose_name_plural = 'Классификация'

    def __str__(self):
        return self.name


# 3. Лист рецептов (Recipe)
class Recipe(models.Model):
    DIFFICULTY = [('легко сделать', 'легко сделать'), ('середина', 'середина'), ('трудность', 'трудность')]
    STATUS = [('draft', 'черновик'), ('published', 'Опубликовано'), ('offline', 'Удаленный')]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='recipes', verbose_name='Создатель')
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True,
                                 related_name='recipes', verbose_name='Категория')
    name = models.CharField('Название рецепта', max_length=100)
    description = models.TextField('Введение', blank=True)
    cover = models.ImageField('обложка', upload_to='covers/', blank=True, null=True)
    cook_time = models.PositiveIntegerField('время(минута)', default=15)
    difficulty = models.CharField('трудность', max_length=20, choices=DIFFICULTY, default='легко сделать')
    servings = models.PositiveIntegerField('размер базовой порции(доля человека)', default=2)
    calories = models.PositiveIntegerField('нагревать(kcal)', null=True, blank=True)
    tips = models.TextField('Советы', blank=True)
    is_public = models.BooleanField('Это публично?', default=False)
    status = models.CharField('состояние', max_length=20, choices=STATUS, default='published')
    view_count = models.PositiveIntegerField('Просмотры', default=0)
    like_count = models.PositiveIntegerField('Количество лайков', default=0)
    favorite_count = models.PositiveIntegerField('Количество коллекций', default=0)
    create_time = models.DateTimeField('время создания', auto_now_add=True)
    update_time = models.DateTimeField('Время обновления', auto_now=True)

    class Meta:
        db_table = 'recipe'
        ordering = ['-create_time']
        verbose_name = verbose_name_plural = 'рецепт'

    def __str__(self):
        return self.name

    def visible_to(self, user):
        """Частные рецепты видны только автору"""
        return self.is_public or (user.is_authenticated and user == self.user)

    def allergen_warnings(self, user):
        """Проверяет, влияют ли ингредиенты рецепта на аллергены пользователя, и возвращает список таких аллергенов."""
        if not (user.is_authenticated and user.allergens):
            return []
        tokens = [a.strip() for a in
                  user.allergens.replace(', ', ',').replace(', ', ',').split(',') if a.strip()]
        names = ''.join(i.name for i in self.ingredients.all())
        return [t for t in tokens if t in names]


# 4. Список ингредиентов (Ingredient)
class Ingredient(models.Model):
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, related_name='ingredients', verbose_name='Рецепт')
    name = models.CharField('Название ингредиента', max_length=50)
    quantity = models.CharField('количество', max_length=50, blank=True)
    sort_order = models.PositiveIntegerField('сортировать', default=0)

    class Meta:
        db_table = 'ingredient'
        ordering = ['sort_order', 'id']
        verbose_name = verbose_name_plural = 'Ингредиенты'


# 5. Составьте список шагов (Step)
class Step(models.Model):
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, related_name='steps', verbose_name='Рецепт')
    step_num = models.PositiveIntegerField('Номер шага', default=1)
    instruction = models.TextField('Инструкция по эксплуатации')
    photo = models.ImageField('Шаг диаграммы', upload_to='steps/', blank=True, null=True)

    class Meta:
        db_table = 'step'
        ordering = ['step_num', 'id']
        verbose_name = verbose_name_plural = 'Этапы производства'


# 6. планировщик приготовления пищи (Plan)
class Plan(models.Model):
    MEAL_TYPE = [('завтрак', 'завтрак'), ('Обед', 'Обед'), ('ужин', 'ужин'), ('Дополнительное питание', 'Дополнительное питание')]
    STATUS = [('Что нужно сделать', 'Что нужно сделать'), ('Кулинария', 'Кулинария'), ('Завершенный', 'Завершенный'), ('Отменено', 'Отменено')]
    REPEAT = [('Не повторяется', 'Не повторяется'), ('каждый день', 'каждый день'), ('еженедельно', 'еженедельно'), ('каждые две недели', 'каждые две недели')]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='plans', verbose_name='Пользователь')
    plan_date = models.DateField('Планируемая дата')
    meal_type = models.CharField('Тип питания', max_length=30, choices=MEAL_TYPE, default='Обед')
    meal_time = models.TimeField('Время еды', null=True, blank=True)
    people_num = models.PositiveIntegerField('Количество человек, обедающих', default=2)
    weather = models.CharField('записи погоды', max_length=50, blank=True)
    status = models.CharField('состояние', max_length=20, choices=STATUS, default='Что нужно сделать')
    remark = models.TextField('Примечание', blank=True)
    repeat_rule = models.CharField('Повторить правила', max_length=50, choices=REPEAT, default='Не повторяется')
    remind_time = models.TimeField('время напоминания', null=True, blank=True)
    create_time = models.DateTimeField('время создания', auto_now_add=True)

    class Meta:
        db_table = 'plan'
        ordering = ['plan_date', 'meal_time', 'id']
        verbose_name = verbose_name_plural = 'план приготовления'

    def __str__(self):
        return f'{self.plan_date} {self.meal_type}({self.user})'


# 7. Детали плана (PlanItem) —— Реализуйте «один прием пищи из нескольких блюд»
class PlanItem(models.Model):
    plan = models.ForeignKey(Plan, on_delete=models.CASCADE, related_name='items', verbose_name='Проект')
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, related_name='plan_items', verbose_name='Похожие рецепты')
    servings = models.PositiveIntegerField('На сколько человек рассчитано это блюдо?', default=2)

    class Meta:
        db_table = 'plan_item'
        unique_together = [('plan', 'recipe')]
        verbose_name = verbose_name_plural = 'Детали плана'


# 8. таблица тегов (Tag)
class Tag(models.Model):
    name = models.CharField('имя тега', max_length=50, unique=True)

    class Meta:
        db_table = 'tag'
        verbose_name = verbose_name_plural = 'Этикетка'

    def __str__(self):
        return self.name


# 9. Табличка с рецептами (RecipeTag) многие ко многим
class RecipeTag(models.Model):
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, related_name='recipe_tags')
    tag = models.ForeignKey(Tag, on_delete=models.CASCADE, related_name='recipe_tags')

    class Meta:
        db_table = 'recipe_tag'
        unique_together = [('recipe', 'tag')]


# 10. Таблица сбора (Favorite)
class Favorite(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='favorites')
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, related_name='favorites')
    create_time = models.DateTimeField('Время сбора', auto_now_add=True)

    class Meta:
        db_table = 'favorite'
        unique_together = [('user', 'recipe')]


# 11. Нравится форма (Like)
class Like(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='likes')
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, related_name='likes')
    create_time = models.DateTimeField('Как время', auto_now_add=True)

    class Meta:
        db_table = 'recipe_like'
        unique_together = [('user', 'recipe')]


# 12. Форма комментариев (Comment)
class Comment(models.Model):
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, related_name='comments')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='comments')
    content = models.TextField('Содержание комментария')
    create_time = models.DateTimeField('Время комментирования', auto_now_add=True)

    class Meta:
        db_table = 'comment'
        ordering = ['create_time']


# 13. форма внимания (UserFollow)
class UserFollow(models.Model):
    follower = models.ForeignKey(User, on_delete=models.CASCADE,
                                 related_name='followings', verbose_name='Последователи (поклонники)')
    following = models.ForeignKey(User, on_delete=models.CASCADE,
                                  related_name='followers', verbose_name='Следуемый человек (автор)')
    create_time = models.DateTimeField('время внимания', auto_now_add=True)

    class Meta:
        db_table = 'user_follow'
        unique_together = [('follower', 'following')]


# 14. список покупок (ShoppingList)
class ShoppingList(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='shopping_lists')
    plan = models.ForeignKey(Plan, on_delete=models.SET_NULL, null=True, blank=True,
                             related_name='shopping_lists', help_text='Исходный план (может быть пустым в сводке периода)')
    title = models.CharField('Название списка', max_length=100, blank=True)
    create_time = models.DateTimeField('время создания', auto_now_add=True)

    class Meta:
        db_table = 'shopping_list'
        ordering = ['-create_time']


# 15. Подробности покупок (ShoppingItem)
class ShoppingItem(models.Model):
    shopping_list = models.ForeignKey(ShoppingList, on_delete=models.CASCADE, related_name='items')
    ingredient_name = models.CharField('Название ингредиента', max_length=50)
    quantity = models.CharField('количество', max_length=50, blank=True)
    unit = models.CharField('единица', max_length=20, blank=True)
    is_bought = models.BooleanField('Куплено', default=False)

    class Meta:
        db_table = 'shopping_item'
        ordering = ['id']


# 16. Ингредиенты (Inventory)
class Inventory(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='inventory')
    ingredient_name = models.CharField('Название ингредиента', max_length=50)
    quantity = models.CharField('количество', max_length=50, blank=True)
    unit = models.CharField('единица', max_length=20, blank=True)
    expire_date = models.DateField('Дата окончания срока', null=True, blank=True)
    create_time = models.DateTimeField('время создания', auto_now_add=True)

    class Meta:
        db_table = 'inventory'
        ordering = ['-create_time']


# 17. Фотографии меню календаря (DayPhoto) —— Соответствует миграции 0002_dayphoto.
class DayPhoto(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE,
                             related_name='day_photos', verbose_name='пользователь')
    date = models.DateField('дата', db_index=True)
    photo = models.ImageField('Фотографии блюд', upload_to='day_photos/%Y/%m/')
    note = models.CharField('иллюстрировать', max_length=100, blank=True)
    recipe = models.ForeignKey(Recipe, on_delete=models.SET_NULL, null=True, blank=True,
                               related_name='day_photos', verbose_name='Похожие рецепты')
    create_time = models.DateTimeField('время создания', auto_now_add=True)

    class Meta:
        db_table = 'day_photo'
        ordering = ['create_time']
        verbose_name = verbose_name_plural = 'Фотографии меню календаря'


# 18. Просмотреть историю (ViewHistory) —— Требования к заявлению о технической миссии 11
class ViewHistory(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='view_history')
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, related_name='view_history')
    view_time = models.DateTimeField('Посмотреть время', auto_now=True)

    class Meta:
        db_table = 'view_history'
        ordering = ['-view_time']
        unique_together = [('user', 'recipe')]
