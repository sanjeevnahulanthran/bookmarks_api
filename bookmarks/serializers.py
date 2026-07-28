from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework import serializers

from .models import Bookmark, Tag

User = get_user_model()

class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = ("id", "username", "email", "password")
        read_only_fields = ("id",)

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)

class TagSerializer(serializers.ModelSerializer):
    name = serializers.CharField(max_length=50)

    class Meta:
        model = Tag
        fields = ("id", "name")
        read_only_fields = ("id",)

    def validate_name(self, value):
        name = value.strip().lower()
        if not name:
            raise serializers.ValidationError("Tag name cannot be blank.")
        return name


class BookmarkSerializer(serializers.ModelSerializer):
    user = serializers.PrimaryKeyRelatedField(read_only=True)
    tags = serializers.ListField(
        child=serializers.CharField(max_length=50),
        required=False,
        allow_empty=True,
        write_only=True,
    )

    class Meta:
        model = Bookmark
        fields = (
            "id",
            "url",
            "title",
            "description",
            "user",
            "tags",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "user", "created_at", "updated_at")

    def validate_tags(self, value):
        cleaned = []
        seen = set()

        for raw_name in value:
            name = raw_name.strip().lower()

            if not name:
                raise serializers.ValidationError("Tag names cannot be blank.")

            if len(name) > 50:
                raise serializers.ValidationError(f"Tag '{name}' is too long. Max length is 50 characters.")

            if name in seen:
                raise serializers.ValidationError(f"Duplicate tag '{name}' in request body.")

            seen.add(name)
            cleaned.append(name)

        return cleaned

    def _get_or_create_tags(self, tag_names):
        tags = []
        for name in tag_names:
            tag, _ = Tag.objects.get_or_create(name=name)
            tags.append(tag)
        return tags

    @transaction.atomic
    def create(self, validated_data):
        tag_names = validated_data.pop("tags", [])
        bookmark = Bookmark.objects.create(**validated_data)

        if tag_names:
            bookmark.tags.set(self._get_or_create_tags(tag_names))

        return bookmark

    @transaction.atomic
    def update(self, instance, validated_data):
        tag_names = validated_data.pop("tags", None)
        instance = super().update(instance, validated_data)

        if tag_names is not None:
            instance.tags.set(self._get_or_create_tags(tag_names))

        return instance

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["tags"] = sorted(instance.tags.values_list("name", flat=True))
        return data

class TagStatSerializer(serializers.Serializer):
    name = serializers.CharField()
    count = serializers.IntegerField()

class MonthStatSerializer(serializers.Serializer):
    month = serializers.CharField()
    count = serializers.IntegerField()

class BookmarkStatsSerializer(serializers.Serializer):
    total_bookmarks = serializers.IntegerField()
    total_tags = serializers.IntegerField()
    top_tags = TagStatSerializer(many=True)
    bookmarks_per_month = MonthStatSerializer(many=True)