from django.urls import path

from core import views

urlpatterns = [
    path('', views.home, name='home'),

    # пользовательский модуль
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view.as_view(), name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('password/', views.password_change_view, name='password_change'),
    path('forgot/', views.forgot_password_view, name='forgot'),
    path('profile/', views.profile_view, name='profile'),
    path('profile/edit/', views.profile_edit_view, name='profile_edit'),
    path('u/<int:pk>/', views.user_page_view, name='user_page'),
    path('u/<int:pk>/follow/', views.follow_toggle_view, name='follow_toggle'),

    # Модуль рецептов (Моя кухня)
    path('kitchen/', views.kitchen_view, name='kitchen'),
    path('categories/', views.categories_view, name='categories'),
    path('recipe/new/', views.recipe_create_view, name='recipe_create'),
    path('recipe/<int:pk>/', views.recipe_detail_view, name='recipe_detail'),
    path('recipe/<int:pk>/edit/', views.recipe_edit_view, name='recipe_edit'),
    path('recipe/<int:pk>/delete/', views.recipe_delete_view, name='recipe_delete'),
    path('recipe/<int:pk>/copy/', views.copy_recipe_view, name='recipe_copy'),

    # Общественный модуль (Площадь Дискавери)
    path('discover/', views.discover_view, name='discover'),
    path('recipe/<int:pk>/like/', views.like_toggle_view, name='like_toggle'),
    path('recipe/<int:pk>/favorite/', views.favorite_toggle_view, name='favorite_toggle'),
    path('recipe/<int:pk>/comment/', views.add_comment_view, name='add_comment'),
    path('comment/<int:pk>/delete/', views.comment_delete_view, name='comment_delete'),

    # Модуль планирования (календарь еды)
    path('calendar/', views.calendar_view, name='calendar'),
    path('plan/new/', views.plan_create_view, name='plan_create'),
    path('plan/<int:pk>/', views.plan_detail_view, name='plan_detail'),
    path('plan/<int:pk>/edit/', views.plan_edit_view, name='plan_edit'),
    path('plan/<int:pk>/delete/', views.plan_delete_view, name='plan_delete'),
    path('plan/<int:pk>/status/', views.plan_status_view, name='plan_status'),
    path('plan/<int:pk>/cook/', views.cooking_mode_view, name='cooking_mode'),
    path('recipe/<int:pk>/to-plan/', views.add_to_plan_view, name='add_to_plan'),

    # Питание и история
    path('nutrition/', views.nutrition_view, name='nutrition'),
    path('history/', views.history_view, name='history'),

    # Модули расширения
    path('favorites/', views.favorites_view, name='favorites'),
    path('shopping/', views.shopping_view, name='shopping'),
    path('shopping/generate/', views.shopping_generate_view, name='shopping_generate'),
    path('shopping/item/<int:item_id>/toggle/', views.shopping_toggle_view, name='shopping_toggle'),
    path('shopping/<int:list_id>/delete/', views.shopping_delete_view, name='shopping_delete'),
    path('inventory/', views.inventory_view, name='inventory'),
]
