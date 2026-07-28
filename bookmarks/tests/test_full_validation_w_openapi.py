# bookmarks/tests/test_openapi_contract.py

from copy import deepcopy

from django.contrib.auth import get_user_model
from django.urls import reverse
from jsonschema import validate
from rest_framework import status
from rest_framework.test import APITestCase

from bookmarks.models import Bookmark, Tag

User = get_user_model()

def normalize_nullable(schema_node):
    if isinstance(schema_node, list):
        return [normalize_nullable(item) for item in schema_node]

    if isinstance(schema_node, dict):
        node = {k: normalize_nullable(v) for k, v in schema_node.items()}

        if node.pop("nullable", False):
            schema_type = node.get("type")
            if isinstance(schema_type, str):
                node["type"] = [schema_type, "null"]
            elif isinstance(schema_type, list):
                if "null" not in schema_type:
                    node["type"] = schema_type + ["null"]
            else:
                node["anyOf"] = [n for n in [node.get("anyOf")] if n]

        return node

    return schema_node

class OpenAPIContractTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user(
            username="alice",
            email="alice@example.com",
            password="strongpassword123",
        )
        cls.bob = User.objects.create_user(
            username="bob",
            email="bob@example.com",
            password="strongpassword123",
        )

    def authenticate(self, user):
        response = self.client.post(
            reverse("token_obtain_pair"),
            {"username": user.username, "password": "strongpassword123"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer {}".format(response.data["access"]))

    def get_schema(self):
        response = self.client.get(reverse("schema"), HTTP_ACCEPT="application/json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        schema = response.json()
        self.assertTrue(str(schema.get("openapi", "")).startswith("3."))
        return schema

    def resolve_ref(self, schema, node):
        if isinstance(node, list):
            return [self.resolve_ref(schema, item) for item in node]

        if isinstance(node, dict):
            if "$ref" in node:
                ref = node["$ref"]
                prefix = "#/components/schemas/"
                if ref.startswith(prefix):
                    name = ref[len(prefix):]
                    return self.resolve_ref(
                        schema,
                        deepcopy(schema["components"]["schemas"][name]),
                    )
                return node

            return {key: self.resolve_ref(schema, value) for key, value in node.items()}

        return node

    def get_operation(self, schema, path, method):
        paths = schema["paths"]
        if path not in paths:
            if path.endswith("/"):
                path = path[:-1]
            else:
                path = path + "/"
        return paths[path][method.lower()]

    def assert_response_matches_schema(self, response, path, method, status_code, content_type="application/json"):
        schema = self.get_schema()
        operation = self.get_operation(schema, path, method)
        response_spec = operation["responses"][str(status_code)]
        content = response_spec.get("content", {})
        self.assertIn(content_type, content)

        expected_schema = self.resolve_ref(schema, content[content_type]["schema"])
        expected_schema = normalize_nullable(expected_schema)

        if response.content:
            validate(instance=response.json(), schema=expected_schema)

    def test_schema_is_openapi_3(self):
        schema = self.get_schema()
        self.assertIn("paths", schema)
        self.assertIn("/api/register/", schema["paths"])
        self.assertIn("/api/bookmarks/", schema["paths"])
        self.assertIn("/api/bookmarks/stats/", schema["paths"])

    def test_register_response_matches_schema(self):
        response = self.client.post(
            reverse("register"),
            {
                "username": "charlie",
                "email": "charlie@example.com",
                "password": "strongpassword123",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assert_response_matches_schema(response, "/api/register/", "post", 201)

    def test_token_response_matches_schema(self):
        response = self.client.post(
            reverse("token_obtain_pair"),
            {"username": "alice", "password": "strongpassword123"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assert_response_matches_schema(response, reverse("token_obtain_pair"), "post", 200)

    def test_bookmark_create_response_matches_schema(self):
        self.authenticate(self.alice)

        response = self.client.post(
            reverse("bookmark-list"),
            {
                "url": "https://example.com/article",
                "title": "Great Article",
                "description": "An insightful read on...",
                "tags": ["python", "backend"],
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assert_response_matches_schema(response, "/api/bookmarks/", "post", 201)

    def test_bookmark_list_response_matches_schema(self):
        self.authenticate(self.alice)

        self.client.post(
            reverse("bookmark-list"),
            {
                "url": "https://example.com/article",
                "title": "Great Article",
                "description": "An insightful read on...",
                "tags": ["python", "backend"],
            },
            format="json",
        )

        response = self.client.get(reverse("bookmark-list"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assert_response_matches_schema(response, "/api/bookmarks/", "get", 200)

    def test_bookmark_detail_response_matches_schema(self):
        self.authenticate(self.alice)

        created = self.client.post(
            reverse("bookmark-list"),
            {
                "url": "https://example.com/article",
                "title": "Great Article",
                "description": "An insightful read on...",
                "tags": ["python"],
            },
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)

        response = self.client.get(reverse("bookmark-detail", args=[created.data["id"]]))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assert_response_matches_schema(response, "/api/bookmarks/{id}/", "get", 200)

    def test_tag_create_response_matches_schema(self):
        self.authenticate(self.alice)

        response = self.client.post(
            reverse("tag-list"),
            {"name": "Python"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assert_response_matches_schema(response, "/api/tags/", "post", 201)

    def test_tag_list_response_matches_schema(self):
        self.authenticate(self.alice)

        self.client.post(reverse("tag-list"), {"name": "Python"}, format="json")

        response = self.client.get(reverse("tag-list"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assert_response_matches_schema(response, "/api/tags/", "get", 200)

    def test_stats_response_matches_schema(self):
        self.authenticate(self.alice)

        tag = Tag.objects.create(name="python")
        bookmark = Bookmark.objects.create(
            user=self.alice,
            url="https://example.com/article",
            title="Great Article",
            description="An insightful read on...",
        )
        bookmark.tags.add(tag)

        response = self.client.get(reverse("bookmark-stats"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assert_response_matches_schema(response, "/api/bookmarks/stats/", "get", 200)

    def test_validation_error_response_matches_schema(self):
        self.authenticate(self.alice)

        response = self.client.post(
            reverse("bookmark-list"),
            {
                "url": "https://example.com/article",
                "title": "x" * 201,
                "description": "An insightful read on...",
                "tags": [],
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assert_response_matches_schema(response, "/api/bookmarks/", "post", 400)

    def test_unauthenticated_error_response_matches_schema(self):
        response = self.client.get(reverse("bookmark-list"))

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assert_response_matches_schema(response, "/api/bookmarks/", "get", 401)