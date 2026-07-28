from django.contrib.auth import get_user_model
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
    class Meta:
        model = Tag
        fields = ("id", "name")
        read_only_fields = ("id",)


class BookmarkSerializer(serializers.ModelSerializer):
    user = serializers.PrimaryKeyRelatedField(read_only=True)
    tags = serializers.PrimaryKeyRelatedField(
        queryset=Tag.objects.all(),
        many=True,
        required=False,
    )

    class Meta:
        model = Bookmark
        fields = ("id", "url", "title", "description", "user", "tags", "created_at", "updated_at")
        read_only_fields = ("id", "user", "created_at", "updated_at")

    def create(self, validated_data):
        tags = validated_data.pop("tags", [])
        bookmark = Bookmark.objects.create(**validated_data)
        if tags:
            bookmark.tags.set(tags)
        return bookmark

    def update(self, instance, validated_data):
        tags = validated_data.pop("tags", None)
        instance = super().update(instance, validated_data)
        if tags is not None:
            instance.tags.set(tags)
        return instance