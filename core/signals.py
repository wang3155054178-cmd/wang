from django.db.models.signals import post_save
from django.dispatch import receiver

from core.models import Category, User

SYSTEM_CATEGORIES = ['мясные блюда', 'Вегетарианские блюда', 'Суп', 'Десерт', 'основные продукты питания', 'другой']


@receiver(post_save, sender=User)
def create_default_categories(sender, instance, created, **kwargs):
    """Категории системных предустановок автоматически создаются после регистрации нового пользователя."""
    if created:
        Category.objects.bulk_create(
            [Category(user=instance, name=name, is_system=True) for name in SYSTEM_CATEGORIES]
        )
