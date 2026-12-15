from django import template

register = template.Library()


@register.filter
def get_item(dict_obj, key):
    """В шаблоне нажмите key, чтобы получить значение словаря.:by_day|get_item:day"""
    if dict_obj is None:
        return []
    return dict_obj.get(key, [])


@register.simple_tag
def all_dishes_of_day(plans):
    """Соберите все запланированные на день блюда в плоский список, каждый пункт содержит recipe и meal_type."""
    dishes = []
    if not plans:
        return dishes
    for plan in plans:
        for item in plan.items.all():
            dishes.append({'recipe': item.recipe, 'meal_type': plan.meal_type})
    return dishes
