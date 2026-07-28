from rest_framework import generics, permissions, viewsets, serializers
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from django.db import connection
from django.db.models import Q
from django.utils.dateparse import parse_date

from drf_spectacular.utils import extend_schema, extend_schema_view, OpenApiParameter, OpenApiTypes, OpenApiResponse, inline_serializer

from .models import Bookmark, Tag
from .serializers import RegisterSerializer, TagSerializer, BookmarkSerializer, BookmarkStatsSerializer
from .pagination import BookmarkPagination


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]

@extend_schema_view(
    list=extend_schema(
        summary="List bookmarks",
        description="Returns bookmarks owned by the authenticated user.",
        parameters=[
            OpenApiParameter(
                name="tag",
                type=OpenApiTypes.STR,
                location=OpenApiParameter.QUERY,
                required=False,
                description="Filter by tag name.",
            ),
            OpenApiParameter(
                name="q",
                type=OpenApiTypes.STR,
                location=OpenApiParameter.QUERY,
                required=False,
                description="Search title, URL, and description.",
            ),
            OpenApiParameter(
                name="from",
                type=OpenApiTypes.DATE,
                location=OpenApiParameter.QUERY,
                required=False,
                description="Created on or after this date (YYYY-MM-DD).",
            ),
            OpenApiParameter(
                name="to",
                type=OpenApiTypes.DATE,
                location=OpenApiParameter.QUERY,
                required=False,
                description="Created on or before this date (YYYY-MM-DD).",
            ),
        ],
        responses={
            200: BookmarkSerializer,
            401: OpenApiResponse(
                response=inline_serializer(
                    name="AuthErrorEnvelope",
                    fields={
                        "error": inline_serializer(
                            name="AuthErrorBody",
                            fields={
                                "code": serializers.CharField(),
                                "message": serializers.CharField(),
                                "details": serializers.JSONField(required=False),
                            },
                        )
                    },
                ),
                description="Not authenticated",
            ),
        },
    ),
    retrieve=extend_schema(summary="Retrieve a bookmark"),
    create=extend_schema(
        summary="Create a bookmark",
        request=BookmarkSerializer,
        responses={
            201: BookmarkSerializer,
            400: OpenApiResponse(
                response=inline_serializer(
                    name="ValidationErrorEnvelope",
                    fields={
                        "error": inline_serializer(
                            name="ValidationErrorBody",
                            fields={
                                "code": serializers.CharField(),
                                "message": serializers.CharField(),
                                "details": inline_serializer(
                                    name="ValidationErrorDetails",
                                    fields={
                                        "field": serializers.CharField(),
                                        "constraint": serializers.CharField(),
                                        "limit": serializers.IntegerField(required=False),
                                    },
                                ),
                            },
                        )
                    },
                ),
                description="Validation error",
            ),
        },
    ),
    update=extend_schema(summary="Replace a bookmark"),
    partial_update=extend_schema(summary="Update a bookmark"),
    destroy=extend_schema(summary="Delete a bookmark"),
)
class BookmarkViewSet(viewsets.ModelViewSet):
    queryset = Bookmark.objects.all()
    serializer_class = BookmarkSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = BookmarkPagination

    def get_queryset(self):
        queryset = (
            Bookmark.objects
            .filter(user=self.request.user)
            .prefetch_related("tags")
            .order_by("-created_at")
        )

        tag = (self.request.query_params.get("tag") or "").strip()
        q = (self.request.query_params.get("q") or "").strip()
        from_value = self.request.query_params.get("from")
        to_value = self.request.query_params.get("to")

        if tag:
            queryset = queryset.filter(tags__name__iexact=tag)

        if q:
            queryset = queryset.filter(
                Q(title__icontains=q)
                | Q(url__icontains=q)
                | Q(description__icontains=q)
            )

        if from_value:
            from_date = parse_date(from_value)
            if from_date is None:
                raise ValidationError({"from": "Use YYYY-MM-DD."})
            queryset = queryset.filter(created_at__date__gte=from_date)

        if to_value:
            to_date = parse_date(to_value)
            if to_date is None:
                raise ValidationError({"to": "Use YYYY-MM-DD."})
            queryset = queryset.filter(created_at__date__lte=to_date)

        return queryset.distinct()

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

class TagViewSet(viewsets.ModelViewSet):
    queryset = Tag.objects.all().order_by("name")
    serializer_class = TagSerializer
    permission_classes = [permissions.IsAuthenticated]

@extend_schema(
    summary="Bookmark stats",
    description="Returns aggregate bookmark statistics for the authenticated user.",
    responses=BookmarkStatsSerializer,
)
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