# тест на дым：Используйте Django test client для перехода по основной странице (удалить после проверки)
import django, os, datetime
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'cookbook.settings')
django.setup()

from django.test import Client
from core.models import Plan, PlanItem, Recipe, User, Like, Comment

c = Client()

# Не авторизован：Страница входа доступна, а защищенная страница перенаправляется
r = c.get('/login/'); assert r.status_code == 200, ('login', r.status_code)
r = c.get('/kitchen/'); assert r.status_code == 302, ('kitchen anon', r.status_code)

# Войти
ok = c.login(username='xiaobai', password='abc12345'); assert ok, 'login failed'

r = c.get('/'); assert r.status_code == 200, ('home', r.status_code)
print('OK / (200 dashboard)')

pages = ['/kitchen/', '/categories/', '/discover/', '/calendar/', '/favorites/',
         '/shopping/', '/inventory/', '/profile/', '/profile/edit/', '/register/',
         '/recipe/1/', '/plan/1/', '/plan/1/cook/', '/recipe/1/to-plan/']
for p in pages:
    r = c.get(p)
    assert r.status_code == 200, (p, r.status_code)
    print('OK', p)

# взаимодействие с сообществом：Нравится/отменить (требуется POST + JWT/CSRF закрытый test client)
r = c.post('/recipe/1/like/'); assert r.status_code == 200, r.status_code
d = r.json(); print('like toggle ->', d)
r = c.post('/recipe/1/like/'); print('like untoggle ->', r.json())

# Комментарий
n0 = Comment.objects.count()
r = c.post('/recipe/1/comment/', {'content': 'Обзор дымовых испытаний'}); assert r.status_code == 302
assert Comment.objects.count() == n0 + 1
print('comment OK')

# Создайте новый план (один прием пищи из нескольких блюд)
recipes = Recipe.objects.filter(user__username='xiaobai')[:2]
data = {'plan_date': datetime.date.today().isoformat(), 'meal_type': 'ужин',
        'people_num': 2, 'repeat_rule': 'Не повторяется', 'status': 'Что нужно сделать',
        'item-TOTAL_FORMS': '3', 'item-INITIAL_FORMS': '0'}
for i, rcp in enumerate(recipes):
    data[f'item-{i}-recipe'] = str(rcp.pk)
    data[f'item-{i}-servings'] = '2'
r = c.post('/plan/new/', data)
print('plan create status =', r.status_code, getattr(r, 'url', ''))
if r.status_code == 200:
    import re
    body = r.content.decode('utf-8', 'replace')
    errs = re.findall(r'<ul class="errorlist"[^>]*>.*?</ul>', body, re.S)
    print('ERRORLISTS:', errs if errs else 'none in html')
assert r.status_code == 302
plan = Plan.objects.latest('pk')
assert plan.items.count() == 2, plan.items.count()
print('plan create OK, items =', plan.items.count(), '->', list(plan.items.values_list('recipe__name', flat=True)))

# Создание списка покупок
r = c.post('/shopping/generate/', {}); assert r.status_code == 302
print('shopping generate OK')

# Изменение разрешений для рецептов：Изменение чужого рецепта должно быть отклонено.
other = Recipe.objects.filter(user__username='onebite').first()
r = c.get(f'/recipe/{other.pk}/edit/'); assert r.status_code == 404, ('perm', r.status_code)
print('permission check OK (404 for foreign edit)')

print('\nВсе дымовые испытания пройдены ✔')
