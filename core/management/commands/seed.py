"""Инициализируйте демонстрационные данные:python manage.py seed"""
import datetime

from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model

from core.models import (Category, Comment, Favorite, Ingredient, Inventory, Like,
                         Plan, PlanItem, Recipe, RecipeTag, ShoppingItem, ShoppingList,
                         Step, Tag, UserFollow)

User = get_user_model()


class Command(BaseCommand):
    help = 'Создайте демонстрационные данные (Пользователи/Рецепты/Планы/Взаимодействие с сообществом/Инвентарь/Список покупок)'

    def handle(self, *args, **options):
        def user(username, nickname, bio='', allergens='', prefs=''):
            u, created = User.objects.get_or_create(
                username=username,
                defaults=dict(nickname=nickname, bio=bio,
                              allergens=allergens, preferences=prefs))
            if created:
                u.set_password('abc12345')
                u.save()
            return u

        onebite = user('onebite', 'OneBite чиновник', 'Делитесь простыми и вкусными домашними блюдами.',
                       prefs='свет')
        xiaobai = user('xiaobai', 'Кухонный новичок', 'Только начал учиться готовить', allergens='морепродукты,кориандр')
        meimei = user('meimei', 'Обеденный стол Мэймэй', 'мать двоих детей', allergens='арахис')

        def tag(name):
            return Tag.objects.get_or_create(name=name)[0]

        def make_recipe(owner, name, cat_name, desc, time, diff, servings, cal,
                        tips, public, ings, steps, tags=()):
            r, created = Recipe.objects.get_or_create(
                user=owner, name=name,
                defaults=dict(
                    description=desc, cook_time=time, difficulty=diff,
                    servings=servings, calories=cal, tips=tips,
                    is_public=public, status='published' if public else 'draft'))
            if not created:
                return r
            cat = Category.objects.filter(user=owner, name=cat_name).first()
            r.category = cat
            r.save()
            for i, (n, q) in enumerate(ings):
                Ingredient.objects.create(recipe=r, name=n, quantity=q, sort_order=i)
            for i, ins in enumerate(steps):
                Step.objects.create(recipe=r, step_num=i + 1, instruction=ins)
            for t in tags:
                RecipeTag.objects.create(recipe=r, tag=tag(t))
            return r

        hld = make_recipe(
            onebite, 'Жареная колбаса со снежным горошком', 'мясные блюда',
            'Сладкий и хрустящий горошек в сочетании с соленой колбасой — это быстрое блюдо, которое можно приготовить всего за десять минут.',
            15, 'легко сделать', 2, 380,
            'Удалите два конца и старые сухожилия из снежного горошка и добавьте несколько капель масла при бланшировании, чтобы цвет стал более зеленым.',
            True,
            [('снежный горошек', '200грамм'), ('колбаса', '2корень'), ('чеснок', '3клапан'), ('Соль', 'Соответствующая сумма'), ('пищевое масло', '10мл')],
            ['Оторвите оба конца снежного горошка, оторвите старые сухожилия, промойте и осушите.',
             'Нарежьте колбасу тонкими ломтиками, нарежьте чеснок и отложите в сторону.',
             'Вскипятите воду в кастрюле, после закипания воды добавьте несколько капель масла, бланшируйте снежный горошек 30 секунд, достаньте и остудите.',
             'Нагрейте сковороду с меньшим количеством масла и обжарьте колбасу на слабом огне, пока масло слегка не выделится.',
             'Добавьте ломтики чеснока и обжарьте до появления аромата, добавьте снежный горошек и обжаривайте, помешивая, на сильном огне 1 минуту, посолите по вкусу и подавайте.'],
            tags=('Быстрые блюда', 'домашняя кухня'))

        make_recipe(
            onebite, 'Суп из морских водорослей и яичных капель', 'Суп',
            'Быстрый суп, который выходит из кастрюли за три минуты, яичная капля мягкая и свежая.',
            5, 'легко сделать', 2, 90,
            'Яичную жидкость следует медленно вливать вдоль палочек на конце, чтобы образовалась красивая яичная капля.',
            True,
            [('водоросли', '10грамм'), ('яйцо', '2индивидуальный'), ('Шопи', '5грамм'), ('кунжутное масло', 'Соответствующая сумма'), ('Соль', 'Соответствующая сумма')],
            ['Порвите водоросли на мелкие кусочки и замочите в воде.',
             'Добавьте в кастрюлю воду и доведите до кипения, добавьте морские водоросли и кожуру креветок и варите 1 минуту.',
             'Взбейте яйца, поставьте на слабый огонь и медленно влейте, после застывания осторожно надавите.',
             'Посолите по вкусу, выключите огонь и влейте несколько капель кунжутного масла.'],
            tags=('Быстрые блюда', 'низкая калорийность'))

        klwj = make_recipe(
            onebite, 'Куриные крылышки с колой', 'мясные блюда',
            'Классические домашние блюда, соленые, сладкие и вкусные, любимые взрослыми и детьми.',
            30, 'середина', 2, 520,
            'Куриные крылышки заранее нарезают дважды, чтобы сделать их более ароматными, и, наконец, куриные крылышки готовят на сильном огне, чтобы уменьшить выделение сока и сделать масло ярче.',
            True,
            [('Куриные крылышки', '8индивидуальный'), ('Кола', '330мл'), ('имбирь', '3кусок'), ('легкий соевый соус', '2Ложка'), ('Старый соевый соус', 'половина ложки')],
            ['Сделайте два надреза с обеих сторон куриных крылышек, бланшируйте их в холодной воде и выньте.',
             'Нагрейте сковороду с небольшим количеством масла и обжарьте куриные крылышки до золотистого цвета с обеих сторон.',
             'Влейте колу так, чтобы она покрыла куриные крылышки, добавьте светлый соевый соус, темный соевый соус и кусочки имбиря.',
             'Доведите до кипения на сильном огне, затем убавьте огонь до среднего или слабого и варите 15 минут, затем нагрейте на сильном огне, чтобы выпарился сок.'],
            tags=('домашняя кухня', 'ребенок'))

        make_recipe(
            xiaobai, 'Томатная яичница', 'Вегетарианские блюда',
            'Национальные домашние блюда, кисло-сладкие, аппетитные, безотказные.',
            10, 'легко сделать', 2, 260,
            'Сначала очистите помидоры от кожуры, чтобы суп получился более насыщенным.',
            True,
            [('помидор', '2индивидуальный'), ('яйцо', '3индивидуальный'), ('белый сахар', '5грамм'), ('Соль', 'Соответствующая сумма'), ('нарезанный зеленый лук', 'Соответствующая сумма')],
            ['Сверху помидоров сделать крест, бланшировать в кипятке, снять кожицу и нарезать кусочками.',
             'Яйца взбейте с солью, обжарьте в горячем масле до твердого состояния и подавайте.',
             'Оставьте масло в кастрюле, добавьте помидоры и обжарьте, помешивая, чтобы получился суп, добавьте сахар по вкусу.',
             'Вылейте яйца, равномерно обжарьте, посыпьте нарезанным зеленым луком и подавайте.'],
            tags=('Быстрые блюда', 'домашняя кухня'))

        make_recipe(
            xiaobai, 'Чеснок Брокколи', 'Вегетарианские блюда',
            'Низкокалорийная, легкая закуска, хрустящая, нежная и освежающая.',
            12, 'легко сделать', 2, 150,
            'Не бланшируйте более 1 минуты, чтобы сохранить хрустящую корочку.',
            True,
            [('брокколи', '1зерно'), ('чеснок', '4клапан'), ('Соль', 'Соответствующая сумма'), ('Устричный соус', '1Ложка')],
            ['Разрежьте брокколи на небольшие соцветия, замочите в соленой воде и промойте.',
             'Вскипятите воду в течение 40 секунд и снимите.',
             'Нагрейте масло и обжарьте чеснок до появления аромата, добавьте брокколи и обжарьте, помешивая.',
             'Добавьте соль и устричный соус по вкусу, хорошо перемешайте и подавайте.'],
            tags=('Быстрые блюда', 'низкая калорийность', 'вегетарианская диета'))

        hsr = make_recipe(
            meimei, 'тушеная свинина', 'мясные блюда',
            'Тушеная свинина по-домашнему, жирная, но не жирная и тает во рту.',
            90, 'трудность', 4, 860,
            'Ключ к обжариванию сахара — держать его на слабом огне на протяжении всего процесса, чтобы избежать горечи.',
            False,
            [('свиная грудинка', '500грамм'), ('кристаллический сахар', '30грамм'), ('звездчатый анис', '2индивидуальный'), ('легкий соевый соус', '2Ложка'), ('Рисовое вино', '3Ложка')],
            ['Свиную грудинку нарезаем кусочками и бланшируем в холодной воде.',
             'Обжарьте сахар на медленном огне до тех пор, пока он не приобретет карамельный цвет.',
             'Добавьте кусочки мяса и обжарьте, пока они не подрумянятся, добавьте рисовое вино, легкий соевый соус и звездчатый анис.',
             'Нагрейте воду, чтобы она покрыла мясо, и варите 60 минут, чтобы выпарился сок.'],
            tags=('домашняя кухня',))

        # ---- Взаимодействие с сообществом ----
        for u in (xiaobai, meimei):
            Like.objects.get_or_create(user=u, recipe=hld)
        Recipe.objects.filter(pk=hld.pk).update(like_count=2)
        for u in (xiaobai,):
            Favorite.objects.get_or_create(user=u, recipe=klwj)
        Recipe.objects.filter(pk=klwj.pk).update(favorite_count=1)
        Comment.objects.get_or_create(recipe=hld, user=xiaobai,
                                      content='Это так вкусно! Как только колбаса поджарится, аромат наполняет дом.~')
        Comment.objects.get_or_create(recipe=hld, user=meimei,
                                      content='Спросить дальше:Сколько времени нужно, чтобы бланшировать снежный горох, чтобы получить самую хрустящую текстуру?')
        Comment.objects.get_or_create(recipe=klwj, user=xiaobai,
                                      content='Любимец детей, я сделал это дважды с успехом!')
        UserFollow.objects.get_or_create(follower=xiaobai, following=onebite)
        UserFollow.objects.get_or_create(follower=meimei, following=onebite)
        UserFollow.objects.get_or_create(follower=xiaobai, following=meimei)

        # ---- Копирование в один клик:xiaobai Скопируйте куриные крылышки с колой на свою кухню (по умолчанию частная) ----
        if not Recipe.objects.filter(user=xiaobai, name__startswith='Куриные крылышки с колой').exists():
            copy = Recipe.objects.create(
                user=xiaobai,
                name='Куриные крылышки с колой (копия)', description=klwj.description,
                cook_time=klwj.cook_time, difficulty=klwj.difficulty,
                servings=klwj.servings, calories=klwj.calories, tips=klwj.tips,
                is_public=False, status='draft')
            for ing in klwj.ingredients.all():
                Ingredient.objects.create(recipe=copy, name=ing.name,
                                          quantity=ing.quantity, sort_order=ing.sort_order)
            for s in klwj.steps.all():
                Step.objects.create(recipe=copy, step_num=s.step_num, instruction=s.instruction)

        # ---- план:Несколько блюд за один прием ----
        today = datetime.date.today()
        lunch, _ = Plan.objects.get_or_create(
            user=xiaobai, plan_date=today, meal_type='Обед',
            defaults=dict(meal_time=datetime.time(12, 0), people_num=3,
                          weather='прозрачный', remark='Мама с папой придут поесть, так что готовь еще'))
        tomato = Recipe.objects.get(user=xiaobai, name='Томатная яичница')
        brocc = Recipe.objects.get(user=xiaobai, name='Чеснок Брокколи')
        soup = Recipe.objects.get(user=onebite, name='Суп из морских водорослей и яичных капель')
        for r in (tomato, brocc, soup):
            PlanItem.objects.get_or_create(plan=lunch, recipe=r,
                                           defaults={'servings': 3})

        wed = today + datetime.timedelta(days=(2 - today.weekday()) % 7 or 7)
        dinner, _ = Plan.objects.get_or_create(
            user=xiaobai, plan_date=wed, meal_type='ужин',
            defaults=dict(meal_time=datetime.time(18, 30), people_num=2,
                          repeat_rule='еженедельно', remind_time=datetime.time(17, 30)))
        klwj_copy = Recipe.objects.filter(user=xiaobai, name__startswith='Куриные крылышки с колой').first()
        if klwj_copy:
            PlanItem.objects.get_or_create(plan=dinner, recipe=klwj_copy,
                                           defaults={'servings': 2})

        # ---- Инвентарь и список покупок ----
        for n, q, u, exp in [('яйцо', '10', 'индивидуальный', today + datetime.timedelta(days=12)),
                             ('помидор', '3', 'индивидуальный', today + datetime.timedelta(days=5)),
                             ('брокколи', '1', 'зерно', today + datetime.timedelta(days=3))]:
            Inventory.objects.get_or_create(
                user=xiaobai, ingredient_name=n,
                defaults=dict(quantity=q, unit=u, expire_date=exp))
        sl, _ = ShoppingList.objects.get_or_create(
            user=xiaobai, title=f'список покупок {today} ~ {today + datetime.timedelta(days=6)}')
        ShoppingItem.objects.get_or_create(
            shopping_list=sl, ingredient_name='колбаса',
            defaults=dict(quantity='2', unit='корень'))
        ShoppingItem.objects.get_or_create(
            shopping_list=sl, ingredient_name='Кола',
            defaults=dict(quantity='330', unit='мл'))

        # ---- Администратор ----
        if not User.objects.filter(username='admin').exists():
            User.objects.create_superuser('admin', 'admin@example.com', 'admin123456')

        self.stdout.write(self.style.SUCCESS('Создание демо-данных завершено'))
        self.stdout.write('  Тестовый аккаунт:xiaobai / abc12345(аллергены:Морепродукты, кориандр)')
        self.stdout.write('  Тестовый аккаунт:onebite / abc12345(OneBite официальный)')
        self.stdout.write('  Опыт управления:admin / admin123456')
