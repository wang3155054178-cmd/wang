from django import forms
from django.contrib.auth.forms import UserCreationForm

from core.models import (Category, Comment, DayPhoto, Inventory, Plan, PlanItem,
                         Recipe, Step, Ingredient, User)


# ---------- Пользовательский модуль ----------

class RegisterForm(UserCreationForm):
    email = forms.EmailField(label='Почта', required=True)
    nickname = forms.CharField(label='Никнейм', max_length=50, required=False)

    class Meta:
        model = User
        fields = ('username', 'email', 'nickname')

    def save(self, commit=True):
        user = super().save(commit=False)
        user.nickname = self.cleaned_data.get('nickname') or self.cleaned_data['username']
        if commit:
            user.save()
        return user


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ('nickname', 'bio', 'avatar', 'preferences', 'allergens',
                  'date_of_birth', 'height', 'weight', 'activity_level',
                  'goal', 'daily_calorie_target')
        widgets = {
            'bio': forms.Textarea(attrs={'rows': 3}),
            'preferences': forms.TextInput(attrs={'placeholder': 'нравиться:Слегка острый, без кориандра'}),
            'allergens': forms.TextInput(attrs={'placeholder': 'нравиться:Арахис, морепродукты (разделяйте запятыми)'}),
            'date_of_birth': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'weight': forms.NumberInput(attrs={'step': '0.1', 'min': '1'}),
            'height': forms.NumberInput(attrs={'min': '1'}),
            'daily_calorie_target': forms.NumberInput(attrs={'min': '1200'}),
        }


class ForgotForm(forms.Form):
    """Демонстрационная среда без службы электронной почты:Подтвердите свою личность через имя пользователя + адрес электронной почты и напрямую сбросьте пароль."""
    username = forms.CharField(label='имя пользователя')
    email = forms.EmailField(label='Зарегистрировать электронную почту')


# ---------- Модуль рецептов ----------

class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ('name',)
        labels = {'name': 'Новое название категории'}


class RecipeForm(forms.ModelForm):
    class Meta:
        model = Recipe
        fields = ('name', 'category', 'description', 'cover', 'cook_time', 'difficulty',
                  'servings', 'calories', 'tips', 'is_public')
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
            'tips': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            self.fields['category'].queryset = user.categories.all()

    def clean_name(self):
        return self.cleaned_data['name'].strip()

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.status = 'published' if obj.is_public else 'draft'
        if commit:
            obj.save()
        return obj


class IngredientForm(forms.ModelForm):
    class Meta:
        model = Ingredient
        fields = ('name', 'quantity', 'sort_order')
        widgets = {'quantity': forms.TextInput(attrs={'placeholder': 'Например, 200 г/3 гвоздики/соответствующее количество.'})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['sort_order'].required = False


class StepForm(forms.ModelForm):
    class Meta:
        model = Step
        fields = ('step_num', 'instruction', 'photo')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['step_num'].required = False


# ---------- Модуль планирования ----------

class PlanForm(forms.ModelForm):
    class Meta:
        model = Plan
        fields = ('plan_date', 'meal_type', 'meal_time', 'people_num', 'weather',
                  'status', 'remark', 'repeat_rule', 'remind_time')
        widgets = {
            'plan_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'meal_time': forms.TimeInput(attrs={'type': 'time'}, format='%H:%M'),
            'remind_time': forms.TimeInput(attrs={'type': 'time'}, format='%H:%M'),
            'remark': forms.Textarea(attrs={'rows': 2}),
        }


class PlanItemForm(forms.ModelForm):
    class Meta:
        model = PlanItem
        fields = ('recipe', 'servings')

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['recipe'].queryset = Recipe.objects.filter(user=user)
        self.fields['recipe'].required = False
        self.fields['servings'].required = False
        self.fields['servings'].initial = 2


# ---------- Модули сообщества и расширения ----------

class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ('content',)
        labels = {'content': ''}
        widgets = {'content': forms.Textarea(attrs={'rows': 2,
                   'placeholder': 'Скажите что-то...'})}


class InventoryForm(forms.ModelForm):
    class Meta:
        model = Inventory
        fields = ('ingredient_name', 'quantity', 'unit', 'expire_date')
        widgets = {
            'expire_date': forms.DateInput(
                attrs={'type': 'text', 'placeholder': 'Год-месяц-день, например 31 декабря 2026 г.',
                       'autocomplete': 'off'},
                format='%Y-%m-%d'),
        }
        labels = {'ingredient_name': 'Название ингредиента', 'quantity': 'количество', 'unit': 'единица', 'expire_date': 'Дата окончания срока'}


class DayPhotoForm(forms.ModelForm):
    """Разместить фото блюда в определенный день в календаре (можно делать пометки и привязывать рецепты)"""
    class Meta:
        model = DayPhoto
        fields = ('date', 'photo', 'note', 'recipe')
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date'}),
            'note': forms.TextInput(attrs={'placeholder': 'Например:Воскресный домашний ужин'}),
        }
        labels = {
            'date': 'дата', 'photo': 'Фотографии блюд', 'note': 'Подпись к фотографии', 'recipe': 'Сопутствующие рецепты (необязательно)',
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['note'].required = False
        self.fields['recipe'].required = False
        if user is not None:
            self.fields['recipe'].queryset = Recipe.objects.filter(user=user)
