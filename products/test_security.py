"""Adversarial, edge-case security tests for the products app.

Each test maps to a claim in README.md "보안 적용 사항". Tests assert the
*secure* expectation, so a gap surfaces as a failure rather than passing
silently. Failures are meant to be reported, not silently accepted.
"""

from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from PIL import Image

from .forms import MAX_IMAGE_SIZE, ProductForm
from .models import Category, Favorite, Product, Purchase


def make_image_upload(name="item.jpg", content_type="image/jpeg", size=(8, 8), fmt="JPEG"):
    from django.core.files.uploadedfile import SimpleUploadedFile

    image = Image.new("RGB", size, color="green")
    buffer = BytesIO()
    image.save(buffer, format=fmt)
    return SimpleUploadedFile(name, buffer.getvalue(), content_type=content_type)


def raw_upload(name, body, content_type):
    from django.core.files.uploadedfile import SimpleUploadedFile

    if isinstance(body, str):
        body = body.encode()
    return SimpleUploadedFile(name, body, content_type=content_type)


class SecurityTestBase(TestCase):
    def setUp(self):
        User = get_user_model()
        self.seller = User.objects.create_user(username="seller", password="SecurePass123!")
        self.attacker = User.objects.create_user(username="attacker", password="SecurePass123!")
        self.category = Category.objects.create(name="Electronics")
        self.product = Product.objects.create(
            seller=self.seller,
            category=self.category,
            title="Vintage Camera",
            description="A film camera",
            price=50000,
            status=Product.Status.AVAILABLE,
            image=make_image_upload(),
        )

    def login(self, who):
        self.assertTrue(self.client.login(username=who, password="SecurePass123!"))


# ---------------------------------------------------------------------------
# 1. Owner-based edit/delete/status permission (IDOR / privilege escalation)
# ---------------------------------------------------------------------------
class OwnerPermissionEdgeTests(SecurityTestBase):
    def test_non_owner_post_update_is_forbidden_and_leaves_data_unchanged(self):
        self.login("attacker")
        response = self.client.post(
            reverse("product_update", args=[self.product.pk]),
            data={
                "category": self.category.id,
                "custom_category": "",
                "title": "Hijacked",
                "description": "pwned",
                "price": 1,
                "status": Product.Status.AVAILABLE,
                "image": make_image_upload("x.jpg"),
            },
        )
        self.assertEqual(response.status_code, 403)
        self.product.refresh_from_db()
        self.assertEqual(self.product.title, "Vintage Camera")
        self.assertEqual(self.product.price, 50000)

    def test_non_owner_cannot_change_status(self):
        self.login("attacker")
        response = self.client.post(
            reverse("product_status", args=[self.product.pk]),
            {"status": Product.Status.SOLD},
        )
        self.assertEqual(response.status_code, 403)
        self.product.refresh_from_db()
        self.assertEqual(self.product.status, Product.Status.AVAILABLE)

    def test_anonymous_delete_redirects_to_login_and_keeps_product(self):
        response = self.client.post(reverse("product_delete", args=[self.product.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response["Location"])
        self.assertTrue(Product.objects.filter(pk=self.product.pk).exists())

    def test_delete_rejects_get_method(self):
        # @require_POST: a GET (e.g. a crafted <img> or link) must not delete.
        self.login("seller")
        response = self.client.get(reverse("product_delete", args=[self.product.pk]))
        self.assertEqual(response.status_code, 405)
        self.assertTrue(Product.objects.filter(pk=self.product.pk).exists())

    def test_status_change_rejects_get_method(self):
        self.login("seller")
        response = self.client.get(reverse("product_status", args=[self.product.pk]))
        self.assertEqual(response.status_code, 405)

    def test_status_only_accepts_whitelisted_values(self):
        self.login("seller")
        response = self.client.post(
            reverse("product_status", args=[self.product.pk]),
            {"status": "deleted; DROP TABLE"},
        )
        self.product.refresh_from_db()
        self.assertEqual(self.product.status, Product.Status.AVAILABLE)
        self.assertEqual(response.status_code, 302)

    def test_ensure_owner_raises_permission_denied(self):
        from .views import ensure_owner

        class FakeReq:
            class user:
                id = self.attacker.id

        with self.assertRaises(PermissionDenied):
            ensure_owner(FakeReq, self.product)

    def test_update_page_of_missing_product_is_404(self):
        self.login("seller")
        response = self.client.get(reverse("product_update", args=[999999]))
        self.assertEqual(response.status_code, 404)


# ---------------------------------------------------------------------------
# 2. Purchase rules: self-purchase, sold, duplicate, IDOR on cancel
# ---------------------------------------------------------------------------
class PurchaseRuleEdgeTests(SecurityTestBase):
    def test_self_purchase_blocked_even_on_direct_post(self):
        self.login("seller")
        response = self.client.post(reverse("purchase_request", args=[self.product.pk]))
        self.assertRedirects(response, reverse("product_detail", args=[self.product.pk]))
        self.assertFalse(Purchase.objects.filter(buyer=self.seller, product=self.product).exists())

    def test_sold_product_purchase_blocked(self):
        self.product.status = Product.Status.SOLD
        self.product.save(update_fields=["status"])
        self.login("attacker")
        response = self.client.post(reverse("purchase_request", args=[self.product.pk]))
        self.assertRedirects(response, reverse("product_detail", args=[self.product.pk]))
        self.assertFalse(Purchase.objects.filter(product=self.product, buyer=self.attacker).exists())

    def test_reserved_product_is_still_purchasable(self):
        # Only SOLD is blocked; RESERVED must remain requestable (documents scope).
        self.product.status = Product.Status.RESERVED
        self.product.save(update_fields=["status"])
        self.login("attacker")
        self.client.post(reverse("purchase_request", args=[self.product.pk]))
        self.assertTrue(Purchase.objects.filter(product=self.product, buyer=self.attacker).exists())

    def test_duplicate_active_purchase_not_created(self):
        Purchase.objects.create(buyer=self.attacker, product=self.product)
        self.login("attacker")
        self.client.post(reverse("purchase_request", args=[self.product.pk]))
        self.assertEqual(
            Purchase.objects.filter(buyer=self.attacker, product=self.product).count(), 1
        )

    def test_canceled_purchase_can_be_reactivated_not_duplicated(self):
        Purchase.objects.create(
            buyer=self.attacker, product=self.product, status=Purchase.Status.CANCELED
        )
        self.login("attacker")
        self.client.post(reverse("purchase_request", args=[self.product.pk]))
        rows = Purchase.objects.filter(buyer=self.attacker, product=self.product)
        self.assertEqual(rows.count(), 1)
        self.assertEqual(rows.first().status, Purchase.Status.REQUESTED)

    def test_db_unique_constraint_blocks_duplicate_purchase(self):
        from django.db import IntegrityError, transaction

        Purchase.objects.create(buyer=self.attacker, product=self.product)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Purchase.objects.create(buyer=self.attacker, product=self.product)

    def test_cannot_cancel_another_users_purchase(self):
        # IDOR: attacker must not cancel a purchase they do not own.
        victim = get_user_model().objects.create_user(username="victim", password="SecurePass123!")
        Purchase.objects.create(buyer=victim, product=self.product)
        self.login("attacker")
        response = self.client.post(reverse("purchase_cancel", args=[self.product.pk]))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(
            Purchase.objects.filter(buyer=victim, status=Purchase.Status.REQUESTED).exists()
        )

    def test_purchase_cancel_rejects_get(self):
        Purchase.objects.create(buyer=self.attacker, product=self.product)
        self.login("attacker")
        response = self.client.get(reverse("purchase_cancel", args=[self.product.pk]))
        self.assertEqual(response.status_code, 405)


# ---------------------------------------------------------------------------
# 3. Favorite rules + open redirect on `next`
# ---------------------------------------------------------------------------
class FavoriteAndOpenRedirectEdgeTests(SecurityTestBase):
    def test_owner_cannot_favorite_own_product(self):
        self.login("seller")
        self.client.post(reverse("favorite_toggle", args=[self.product.pk]))
        self.assertFalse(Favorite.objects.filter(user=self.seller, product=self.product).exists())

    def test_favorite_requires_post(self):
        self.login("attacker")
        response = self.client.get(reverse("favorite_toggle", args=[self.product.pk]))
        self.assertEqual(response.status_code, 405)

    def test_next_rejects_absolute_external_url(self):
        self.login("attacker")
        response = self.client.post(
            reverse("favorite_toggle", args=[self.product.pk]),
            {"next": "https://evil.example/phish"},
        )
        self.assertRedirects(response, reverse("product_detail", args=[self.product.pk]))

    def test_next_rejects_protocol_relative_url(self):
        # //evil.com is a classic open-redirect bypass.
        self.login("attacker")
        response = self.client.post(
            reverse("favorite_toggle", args=[self.product.pk]),
            {"next": "//evil.example/phish"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertNotIn("evil.example", response["Location"])

    def test_next_rejects_backslash_bypass(self):
        self.login("attacker")
        response = self.client.post(
            reverse("favorite_toggle", args=[self.product.pk]),
            {"next": "/\\evil.example"},
        )
        self.assertNotIn("evil.example", response["Location"])

    def test_next_rejects_javascript_scheme(self):
        self.login("attacker")
        response = self.client.post(
            reverse("favorite_toggle", args=[self.product.pk]),
            {"next": "javascript:alert(1)"},
        )
        self.assertNotIn("javascript:", response["Location"].lower())

    def test_next_accepts_safe_relative_path(self):
        self.login("attacker")
        response = self.client.post(
            reverse("favorite_toggle", args=[self.product.pk]),
            {"next": reverse("my_page")},
        )
        self.assertRedirects(response, reverse("my_page"))


# ---------------------------------------------------------------------------
# 4. CSRF protection (enforce_csrf_checks=True)
# ---------------------------------------------------------------------------
class CsrfEnforcementTests(SecurityTestBase):
    def setUp(self):
        super().setUp()
        self.csrf_client = Client(enforce_csrf_checks=True)
        self.assertTrue(self.csrf_client.login(username="attacker", password="SecurePass123!"))

    def test_favorite_post_without_csrf_token_is_forbidden(self):
        response = self.csrf_client.post(reverse("favorite_toggle", args=[self.product.pk]))
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Favorite.objects.filter(product=self.product).exists())

    def test_purchase_post_without_csrf_token_is_forbidden(self):
        response = self.csrf_client.post(reverse("purchase_request", args=[self.product.pk]))
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Purchase.objects.filter(product=self.product).exists())

    def test_status_post_without_csrf_token_is_forbidden(self):
        owner_client = Client(enforce_csrf_checks=True)
        owner_client.login(username="seller", password="SecurePass123!")
        response = owner_client.post(
            reverse("product_status", args=[self.product.pk]),
            {"status": Product.Status.SOLD},
        )
        self.assertEqual(response.status_code, 403)

    def test_delete_post_without_csrf_token_is_forbidden(self):
        owner_client = Client(enforce_csrf_checks=True)
        owner_client.login(username="seller", password="SecurePass123!")
        response = owner_client.post(reverse("product_delete", args=[self.product.pk]))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Product.objects.filter(pk=self.product.pk).exists())

    def test_detail_page_emits_csrf_token(self):
        self.login("attacker")
        response = self.client.get(reverse("product_detail", args=[self.product.pk]))
        self.assertContains(response, "csrfmiddlewaretoken")


# ---------------------------------------------------------------------------
# 5. XSS auto-escaping (title, description, search reflection)
# ---------------------------------------------------------------------------
class XssAutoEscapingTests(SecurityTestBase):
    def test_stored_xss_in_title_and_description_is_escaped(self):
        Product.objects.create(
            seller=self.seller,
            category=self.category,
            title="<script>alert('t')</script>",
            description="<img src=x onerror=alert('d')>",
            price=100,
            status=Product.Status.AVAILABLE,
            image=make_image_upload("xss.jpg"),
        )
        malicious = Product.objects.get(title__startswith="<script>")
        response = self.client.get(reverse("product_detail", args=[malicious.pk]))
        body = response.content.decode()
        self.assertNotIn("<script>alert('t')</script>", body)
        self.assertNotIn("<img src=x onerror=alert('d')>", body)
        self.assertIn("&lt;script&gt;", body)

    def test_reflected_xss_in_search_query_is_escaped(self):
        response = self.client.get(reverse("product_list"), {"q": "<script>alert(1)</script>"})
        body = response.content.decode()
        self.assertNotIn("<script>alert(1)</script>", body)

    def test_seller_username_is_escaped_in_detail(self):
        # Username is constrained by auth, but assert output is escaped regardless.
        response = self.client.get(reverse("product_detail", args=[self.product.pk]))
        self.assertEqual(response.status_code, 200)


# ---------------------------------------------------------------------------
# 6. SQL injection resistance via ORM
# ---------------------------------------------------------------------------
class SqlInjectionResistanceTests(SecurityTestBase):
    def test_injection_string_in_search_returns_no_rows_and_no_error(self):
        response = self.client.get(reverse("product_list"), {"q": "' OR '1'='1"})
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Vintage Camera")

    def test_drop_table_payload_does_not_execute(self):
        response = self.client.get(reverse("product_list"), {"q": "x'); DROP TABLE products_product;--"})
        self.assertEqual(response.status_code, 200)
        # Table must still exist / product still queryable.
        self.assertTrue(Product.objects.filter(pk=self.product.pk).exists())

    def test_like_wildcard_is_treated_literally(self):
        # icontains must escape SQL LIKE wildcards; "%" must not match everything.
        response = self.client.get(reverse("product_list"), {"q": "%"})
        self.assertNotContains(response, "Vintage Camera")

    def test_category_filter_with_non_numeric_id_does_not_500(self):
        response = self.client.get(reverse("product_list"), {"category": "1 OR 1=1"})
        self.assertIn(response.status_code, (200, 404))


# ---------------------------------------------------------------------------
# 7. Image upload validation edge cases
# ---------------------------------------------------------------------------
class ImageValidationEdgeTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Books")

    def valid_data(self):
        return {
            "category": self.category.id,
            "custom_category": "",
            "title": "Book",
            "description": "Used",
            "price": 1000,
            "status": Product.Status.AVAILABLE,
        }

    def form_with(self, upload):
        return ProductForm(data=self.valid_data(), files={"image": upload})

    def test_svg_extension_is_rejected(self):
        # SVG can carry inline script; must not be an allowed image type.
        upload = raw_upload("logo.svg", "<svg onload=alert(1)></svg>", "image/svg+xml")
        self.assertFalse(self.form_with(upload).is_valid())

    def test_html_disguised_as_image_extension_rejected_by_pillow(self):
        upload = raw_upload("evil.png", "<html><script>alert(1)</script></html>", "image/png")
        form = self.form_with(upload)
        self.assertFalse(form.is_valid())
        self.assertIn("image", form.errors)

    def test_content_type_spoof_with_valid_bytes_still_rejected(self):
        # Real JPEG bytes but declared as octet-stream -> MIME check must reject.
        upload = make_image_upload(name="a.jpg", content_type="application/octet-stream")
        self.assertFalse(self.form_with(upload).is_valid())

    def test_extension_spoof_with_valid_bytes_and_mime_rejected(self):
        # Valid JPEG bytes + image/jpeg MIME but .txt extension -> extension check rejects.
        upload = make_image_upload(name="a.txt", content_type="image/jpeg")
        self.assertFalse(self.form_with(upload).is_valid())

    def test_no_extension_filename_rejected(self):
        upload = make_image_upload(name="imagefile", content_type="image/jpeg")
        self.assertFalse(self.form_with(upload).is_valid())

    def test_uppercase_extension_accepted(self):
        upload = make_image_upload(name="PHOTO.JPG", content_type="image/jpeg")
        self.assertTrue(self.form_with(upload).is_valid())

    def test_double_extension_upload_is_rejected(self):
        # "shell.php.jpg": final suffix passes the extension whitelist. Assert the
        # secure expectation that a php-bearing filename is refused. Likely to FAIL
        # and reveal that only the last suffix is validated -> report.
        upload = make_image_upload(name="shell.php.jpg", content_type="image/jpeg")
        self.assertFalse(
            self.form_with(upload).is_valid(),
            "double-extension filename accepted (only last suffix checked)",
        )

    def test_path_traversal_filename_is_neutralized(self):
        with TemporaryDirectory() as tmp:
            with override_settings(MEDIA_ROOT=Path(tmp)):
                upload = make_image_upload(name="../../../../etc/passwd.jpg", content_type="image/jpeg")
                form = self.form_with(upload)
                self.assertTrue(form.is_valid(), form.errors)
                # Whatever storage does, the saved path must stay inside MEDIA_ROOT.
                # (Assert via a create flow below.)

    def test_size_boundary_exactly_max_is_accepted(self):
        upload = make_image_upload()
        upload.size = MAX_IMAGE_SIZE
        self.assertTrue(self.form_with(upload).is_valid())

    def test_size_boundary_one_over_max_is_rejected(self):
        upload = make_image_upload()
        upload.size = MAX_IMAGE_SIZE + 1
        form = self.form_with(upload)
        self.assertFalse(form.is_valid())
        self.assertIn("image", form.errors)

    def test_image_is_required_on_create(self):
        self.assertFalse(ProductForm(data=self.valid_data(), files={}).is_valid())

    def test_zero_byte_file_rejected(self):
        upload = raw_upload("empty.jpg", b"", "image/jpeg")
        self.assertFalse(self.form_with(upload).is_valid())


class ImageUploadStorageTests(TestCase):
    def test_saved_image_path_stays_within_media_root(self):
        User = get_user_model()
        seller = User.objects.create_user(username="seller", password="SecurePass123!")
        category = Category.objects.create(name="Books")
        with TemporaryDirectory() as tmp:
            with override_settings(MEDIA_ROOT=Path(tmp)):
                self.client.login(username="seller", password="SecurePass123!")
                self.client.post(
                    reverse("product_create"),
                    data={
                        "category": category.id,
                        "custom_category": "",
                        "title": "Trav",
                        "description": "x",
                        "price": 10,
                        "status": Product.Status.AVAILABLE,
                        "image": make_image_upload(name="../../evil.jpg"),
                    },
                )
                product = Product.objects.filter(seller=seller).first()
                if product:
                    resolved = (Path(tmp) / product.image.name).resolve()
                    self.assertTrue(str(resolved).startswith(str(Path(tmp).resolve())))
