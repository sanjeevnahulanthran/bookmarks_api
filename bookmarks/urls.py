from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import BookmarkViewSet, RegisterView, TagViewSet, BookmarkStatsView

router = DefaultRouter()
router.register(r"bookmarks", BookmarkViewSet, basename="bookmark")
router.register(r"tags", TagViewSet, basename="tag")

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("bookmarks/stats/", BookmarkStatsView.as_view(), name="bookmark-stats"),
    path("", include(router.urls)),
]