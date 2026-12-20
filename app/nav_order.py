"""The nav menu's order, and which views live on the Apps page instead of in the
menu, kept on the server so every device matches."""

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.planner import settings as planner_settings

router = APIRouter()

_KEY = "nav_order"
_APPS_KEY = "nav_apps"


class NavOrderRequest(BaseModel):
    # Menu item keys, top first. The frontend owns the list of items, so
    # unknown or missing keys are fine here; an empty list means the default.
    order: list[str] = Field(max_length=50)


class NavAppsRequest(BaseModel):
    # Keys of the views on the Apps page; None means the default choice.
    apps: list[str] | None = Field(max_length=50)


def _tidy(keys: list[str]) -> list[str]:
    return list(dict.fromkeys(key for key in keys if 0 < len(key) <= 40))


@router.get("/nav-order")
def get_nav_order():
    return {"order": planner_settings.get_setting(_KEY, []), "apps": planner_settings.get_setting(_APPS_KEY)}


@router.put("/nav-order")
def put_nav_order(request: NavOrderRequest):
    order = _tidy(request.order)
    planner_settings.set_setting(_KEY, order)
    return {"order": order}


@router.put("/nav-apps")
def put_nav_apps(request: NavAppsRequest):
    apps = None if request.apps is None else _tidy(request.apps)
    planner_settings.set_setting(_APPS_KEY, apps)
    return {"apps": apps}
