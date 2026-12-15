from core.views.accounts import (  # noqa: F401
    LoginView as login_view,
    follow_toggle_view, forgot_password_view, home,
    logout_view, password_change_view, profile_edit_view, profile_view,
    register_view, user_page_view,
)
from core.views.discover import (  # noqa: F401
    add_comment_view, comment_delete_view, discover_view, favorite_toggle_view,
    like_toggle_view,
)
from core.views.extras import (  # noqa: F401
    favorites_view, inventory_view, shopping_delete_view, shopping_generate_view,
    shopping_toggle_view, shopping_view,
)
from core.views.nutrition import history_view, nutrition_view  # noqa: F401
from core.views.plans import (  # noqa: F401
    add_to_plan_view, calendar_view, cooking_mode_view, plan_create_view,
    plan_delete_view, plan_detail_view, plan_edit_view, plan_status_view,
)
from core.views.recipes import (  # noqa: F401
    categories_view, copy_recipe_view, kitchen_view, recipe_create_view,
    recipe_delete_view, recipe_detail_view, recipe_edit_view,
)
