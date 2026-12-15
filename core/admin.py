from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from core.models import (Category, Comment, DayPhoto, Favorite, Ingredient, Inventory,
                         Like, Plan, PlanItem, Recipe, RecipeTag, ShoppingItem,
                         ShoppingList, Step, Tag, User, UserFollow, ViewHistory)


class IngredientInline(admin.TabularInline):
    model = Ingredient
    extra = 3


class StepInline(admin.TabularInline):
    model = Step
    extra = 3


class RecipeTagInline(admin.TabularInline):
    model = RecipeTag
    extra = 3


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    fieldsets = BaseUserAdmin.fieldsets + (
        ('персональные данные', {'fields': ('nickname', 'bio', 'avatar', 'preferences', 'allergens')}),
        ('профиль питания', {'fields': ('date_of_birth', 'height', 'weight', 'activity_level',
                             'goal', 'daily_calorie_target')}),
    )
    list_display = ('username', 'nickname', 'email', 'is_staff')


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'name', 'is_system')
    list_filter = ('is_system',)


@admin.register(Recipe)
class RecipeAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'user', 'category', 'difficulty', 'cook_time',
                    'is_public', 'status', 'view_count', 'like_count', 'favorite_count')
    list_filter = ('is_public', 'status', 'difficulty')
    search_fields = ('name', 'user__username', 'user__nickname')
    inlines = [IngredientInline, StepInline, RecipeTagInline]


class PlanItemInline(admin.TabularInline):
    model = PlanItem
    extra = 3


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'plan_date', 'meal_type', 'meal_time', 'people_num',
                    'status', 'repeat_rule')
    list_filter = ('meal_type', 'status')
    inlines = [PlanItemInline]


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ('id', 'name')


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ('id', 'recipe', 'user', 'content', 'create_time')
    search_fields = ('recipe__name',)


@admin.register(Inventory)
class InventoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'ingredient_name', 'quantity', 'unit', 'expire_date')


@admin.register(ShoppingList)
class ShoppingListAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'title', 'create_time')


@admin.register(DayPhoto)
class DayPhotoAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'date', 'recipe', 'note')
    list_filter = ('date',)


@admin.register(ViewHistory)
class ViewHistoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'recipe', 'view_time')
    list_filter = ('view_time',)
    search_fields = ('user__username', 'recipe__name')


admin.site.register([Favorite, Like, UserFollow, ShoppingItem])
