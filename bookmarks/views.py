from rest_framework import generics, permissions, viewsets
from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import connection

from .models import Bookmark, Tag

from .serializers import RegisterSerializer, TagSerializer, BookmarkSerializer


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]

class BookmarkViewSet(viewsets.ModelViewSet):
    serializer_class = BookmarkSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return (
            Bookmark.objects
            .filter(user=self.request.user)
            .prefetch_related("tags")
            .order_by("-created_at")
        )

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

class TagViewSet(viewsets.ModelViewSet):
    queryset = Tag.objects.all().order_by("name")
    serializer_class = TagSerializer
    permission_classes = [permissions.IsAuthenticated]

class BookmarkStatsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        bookmark_table = Bookmark._meta.db_table
        tag_table = Tag._meta.db_table
        through_table = Bookmark.tags.through._meta.db_table

        with connection.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT COUNT(*)
                FROM {bookmark_table}
                WHERE user_id = %s
                """,
                [request.user.id],
            )
            total_bookmarks = cursor.fetchone()[0]

            cursor.execute(
                f"""
                SELECT COUNT(DISTINCT bt.tag_id)
                FROM {through_table} bt
                JOIN {bookmark_table} b ON b.id = bt.bookmark_id
                WHERE b.user_id = %s
                """,
                [request.user.id],
            )
            total_tags = cursor.fetchone()[0]

            cursor.execute(
                f"""
                SELECT t.name, COUNT(*) AS count
                FROM {through_table} bt
                JOIN {bookmark_table} b ON b.id = bt.bookmark_id
                JOIN {tag_table} t ON t.id = bt.tag_id
                WHERE b.user_id = %s
                GROUP BY t.name
                ORDER BY count DESC, t.name ASC
                LIMIT 10
                """,
                [request.user.id],
            )
            top_tags = [
                {"name": row[0], "count": row[1]}
                for row in cursor.fetchall()
            ]

            cursor.execute(
                f"""
                SELECT TO_CHAR(DATE_TRUNC('month', b.created_at), 'YYYY-MM') AS month,
                COUNT(*) AS count
                FROM {bookmark_table} b
                WHERE b.user_id = %s
                GROUP BY 1
                ORDER BY 1
                """,
                [request.user.id],
            )
            bookmarks_per_month = [
                {"month": row[0], "count": row[1]}
                for row in cursor.fetchall()
            ]

        return Response(
            {
                "total_bookmarks": total_bookmarks,
                "total_tags": total_tags,
                "top_tags": top_tags,
                "bookmarks_per_month": bookmarks_per_month,
            }
        )