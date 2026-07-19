from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from .forms import ProductForm
from .models import Category, Favorite, Product, Purchase


def make_image_upload(name="item.jpg", content_type="image/jpeg", size=(8, 8)):
    image = Image.new("RGB", size, color="green")
    buffer = BytesIO()
    image.save(buffer, format="JPEG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type=content_type)


class ProductModelTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="seller",
            password="SecurePass123!",
        )
        self.category = Category.objects.create(name="Electronics")

    def test_product_rejects_negative_price(self):
        product = Product(
            seller=self.user,
            category=self.category,
            title="Camera",
            description="Works well",
            price=-1,
            status=Product.Status.AVAILABLE,
            image=make_image_upload(),
        )

        with self.assertRaises(ValidationError):
            product.full_clean()

    def test_duplicate_favorite_is_rejected(self):
        product = Product.objects.create(
            seller=self.user,
            category=self.category,
            title="Camera",
            description="Works well",
            price=10000,
            status=Product.Status.AVAILABLE,
            image=make_image_upload(),
        )
        Favorite.objects.create(user=self.user, product=product)

        with self.assertRaises(IntegrityError):
            Favorite.objects.create(user=self.user, product=product)


class ProductFormTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Books")
        self.other_category = Category.objects.get_or_create(name="기타")[0]

    def valid_data(self):
        return {
            "category": self.category.id,
            "title": "Clean Code",
            "description": "Used book",
            "price": 15000,
            "status": Product.Status.AVAILABLE,
        }

    def test_product_image_is_required(self):
        form = ProductForm(data=self.valid_data(), files={})

        self.assertFalse(form.is_valid())
        self.assertIn("image", form.errors)

    def test_invalid_image_extension_is_rejected(self):
        upload = SimpleUploadedFile("item.txt", b"not an image", content_type="text/plain")
        form = ProductForm(data=self.valid_data(), files={"image": upload})

        self.assertFalse(form.is_valid())
        self.assertIn("image", form.errors)

    def test_invalid_image_content_type_is_rejected(self):
        upload = make_image_upload(name="item.jpg", content_type="application/octet-stream")
        form = ProductForm(data=self.valid_data(), files={"image": upload})

        self.assertFalse(form.is_valid())
        self.assertIn("image", form.errors)

    def test_oversized_image_is_rejected(self):
        upload = make_image_upload()
        upload.size = 3 * 1024 * 1024
        form = ProductForm(data=self.valid_data(), files={"image": upload})

        self.assertFalse(form.is_valid())
        self.assertIn("image", form.errors)

    def test_valid_product_form_accepts_jpeg_image(self):
        upload = make_image_upload()
        form = ProductForm(data=self.valid_data(), files={"image": upload})

        self.assertTrue(form.is_valid(), form.errors)

    def test_custom_category_is_required_when_other_category_is_selected(self):
        data = self.valid_data()
        data["category"] = self.other_category.id
        form = ProductForm(data=data, files={"image": make_image_upload()})

        self.assertFalse(form.is_valid())
        self.assertIn("custom_category", form.errors)

    def test_custom_category_is_valid_when_other_category_has_value(self):
        data = self.valid_data()
        data["category"] = self.other_category.id
        data["custom_category"] = "악기"
        form = ProductForm(data=data, files={"image": make_image_upload()})

        self.assertTrue(form.is_valid(), form.errors)


class ProductViewTests(TestCase):
    def setUp(self):
        self.seller = get_user_model().objects.create_user(
            username="seller",
            password="SecurePass123!",
        )
        self.other_user = get_user_model().objects.create_user(
            username="other",
            password="SecurePass123!",
        )
        self.category = Category.objects.create(name="Electronics")
        self.product = Product.objects.create(
            seller=self.seller,
            category=self.category,
            title="Vintage Camera",
            description="A film camera in good condition",
            price=50000,
            status=Product.Status.AVAILABLE,
            image=make_image_upload(),
        )

    def product_post_data(self):
        return {
            "category": self.category.id,
            "custom_category": "",
            "title": "Desk Lamp",
            "description": "Small lamp",
            "price": 12000,
            "status": Product.Status.AVAILABLE,
        }

    def test_product_list_search_filters_by_title(self):
        Product.objects.create(
            seller=self.seller,
            category=self.category,
            title="Notebook",
            description="Paper notebook",
            price=2000,
            status=Product.Status.AVAILABLE,
            image=make_image_upload(name="notebook.jpg"),
        )

        response = self.client.get(reverse("product_list"), {"q": "Camera"})

        self.assertContains(response, "Vintage Camera")
        self.assertNotContains(response, "Notebook")

    def test_product_list_category_filter_filters_products(self):
        books = Category.objects.get_or_create(name="도서")[0]
        Product.objects.create(
            seller=self.seller,
            category=books,
            title="Python Book",
            description="Programming book",
            price=18000,
            status=Product.Status.AVAILABLE,
            image=make_image_upload(name="book.jpg"),
        )

        response = self.client.get(reverse("product_list"), {"category": books.id})

        self.assertContains(response, "Python Book")
        self.assertNotContains(response, "Vintage Camera")

    def test_product_list_renders_featured_slider(self):
        response = self.client.get(reverse("product_list"))

        self.assertContains(response, "featured-slider")
        self.assertContains(response, "Vintage Camera")

    def test_product_create_requires_login(self):
        response = self.client.get(reverse("product_create"))

        self.assertRedirects(response, f"{reverse('login')}?next={reverse('product_create')}")

    def test_authenticated_user_can_create_product(self):
        self.client.login(username="seller", password="SecurePass123!")

        response = self.client.post(
            reverse("product_create"),
            data={**self.product_post_data(), "image": make_image_upload("lamp.jpg")},
        )

        created = Product.objects.get(title="Desk Lamp")
        self.assertEqual(created.seller, self.seller)
        self.assertRedirects(response, reverse("product_detail", args=[created.pk]))

    def test_authenticated_user_can_create_product_with_custom_category(self):
        other_category = Category.objects.get_or_create(name="기타")[0]
        self.client.login(username="seller", password="SecurePass123!")

        response = self.client.post(
            reverse("product_create"),
            data={
                **self.product_post_data(),
                "category": other_category.id,
                "custom_category": "악기",
                "title": "Acoustic Guitar",
                "image": make_image_upload("guitar.jpg"),
            },
        )

        created = Product.objects.get(title="Acoustic Guitar")
        self.assertEqual(created.category.name, "악기")
        self.assertRedirects(response, reverse("product_detail", args=[created.pk]))

    def test_product_create_page_uses_polished_product_form_layout(self):
        self.client.login(username="seller", password="SecurePass123!")

        response = self.client.get(reverse("product_create"))

        self.assertContains(response, "product-form-shell")
        self.assertContains(response, "custom_category")
        self.assertContains(response, "직접 입력")

    def test_product_detail_uses_polished_layout_and_hides_favorite_for_owner(self):
        self.client.login(username="seller", password="SecurePass123!")

        response = self.client.get(reverse("product_detail", args=[self.product.pk]))

        self.assertContains(response, "product-detail-shell")
        self.assertContains(response, "판매자 관리")
        self.assertNotContains(response, reverse("favorite_toggle", args=[self.product.pk]))

    def test_product_detail_delete_form_asks_for_confirmation(self):
        self.client.login(username="seller", password="SecurePass123!")

        response = self.client.get(reverse("product_detail", args=[self.product.pk]))

        self.assertContains(response, "정말 삭제하시겠습니까?")

    def test_product_detail_shows_purchase_action_for_non_owner(self):
        self.client.login(username="other", password="SecurePass123!")

        response = self.client.get(reverse("product_detail", args=[self.product.pk]))

        self.assertContains(response, reverse("purchase_request", args=[self.product.pk]))
        self.assertContains(response, "구매 요청")

    def test_non_owner_cannot_update_product(self):
        self.client.login(username="other", password="SecurePass123!")

        response = self.client.get(reverse("product_update", args=[self.product.pk]))

        self.assertEqual(response.status_code, 403)

    def test_non_owner_cannot_delete_product(self):
        self.client.login(username="other", password="SecurePass123!")

        response = self.client.post(reverse("product_delete", args=[self.product.pk]))

        self.assertEqual(response.status_code, 403)
        self.assertTrue(Product.objects.filter(pk=self.product.pk).exists())

    def test_owner_can_change_product_status(self):
        self.client.login(username="seller", password="SecurePass123!")

        response = self.client.post(
            reverse("product_status", args=[self.product.pk]),
            {"status": Product.Status.SOLD},
        )

        self.product.refresh_from_db()
        self.assertEqual(self.product.status, Product.Status.SOLD)
        self.assertRedirects(response, reverse("product_detail", args=[self.product.pk]))

    def test_favorite_toggle_requires_login(self):
        response = self.client.post(reverse("favorite_toggle", args=[self.product.pk]))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('favorite_toggle', args=[self.product.pk])}",
        )

    def test_favorite_toggle_creates_and_removes_favorite(self):
        self.client.login(username="other", password="SecurePass123!")

        self.client.post(reverse("favorite_toggle", args=[self.product.pk]))
        self.assertTrue(Favorite.objects.filter(user=self.other_user, product=self.product).exists())

        self.client.post(reverse("favorite_toggle", args=[self.product.pk]))
        self.assertFalse(Favorite.objects.filter(user=self.other_user, product=self.product).exists())

    def test_favorite_toggle_redirects_to_safe_next_url(self):
        Favorite.objects.create(user=self.other_user, product=self.product)
        self.client.login(username="other", password="SecurePass123!")

        response = self.client.post(
            reverse("favorite_toggle", args=[self.product.pk]),
            {"next": reverse("my_page")},
        )

        self.assertRedirects(response, reverse("my_page"))
        self.assertFalse(Favorite.objects.filter(user=self.other_user, product=self.product).exists())

    def test_favorite_toggle_ignores_external_next_url(self):
        self.client.login(username="other", password="SecurePass123!")

        response = self.client.post(
            reverse("favorite_toggle", args=[self.product.pk]),
            {"next": "https://example.com/phishing"},
        )

        self.assertRedirects(response, reverse("product_detail", args=[self.product.pk]))

    def test_owner_cannot_favorite_own_product(self):
        self.client.login(username="seller", password="SecurePass123!")

        response = self.client.post(reverse("favorite_toggle", args=[self.product.pk]))

        self.assertRedirects(response, reverse("product_detail", args=[self.product.pk]))
        self.assertFalse(Favorite.objects.filter(user=self.seller, product=self.product).exists())

    def test_purchase_request_page_requires_login(self):
        response = self.client.get(reverse("purchase_request", args=[self.product.pk]))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('purchase_request', args=[self.product.pk])}",
        )

    def test_purchase_request_page_places_product_image_first(self):
        self.client.login(username="other", password="SecurePass123!")

        response = self.client.get(reverse("purchase_request", args=[self.product.pk]))
        content = response.content.decode()

        self.assertLess(
            content.index('<div class="purchase-preview">'),
            content.index('<div class="purchase-summary">'),
        )

    def test_authenticated_user_can_create_purchase_request(self):
        self.client.login(username="other", password="SecurePass123!")

        response = self.client.post(reverse("purchase_request", args=[self.product.pk]))

        purchase = Purchase.objects.get(buyer=self.other_user, product=self.product)
        self.assertEqual(purchase.status, Purchase.Status.REQUESTED)
        self.assertRedirects(response, reverse("my_page"))

    def test_owner_cannot_purchase_own_product(self):
        self.client.login(username="seller", password="SecurePass123!")

        response = self.client.post(reverse("purchase_request", args=[self.product.pk]))

        self.assertRedirects(response, reverse("product_detail", args=[self.product.pk]))
        self.assertFalse(Purchase.objects.filter(buyer=self.seller, product=self.product).exists())

    def test_sold_product_cannot_be_purchased(self):
        self.product.status = Product.Status.SOLD
        self.product.save(update_fields=["status"])
        self.client.login(username="other", password="SecurePass123!")

        response = self.client.post(reverse("purchase_request", args=[self.product.pk]))

        self.assertRedirects(response, reverse("product_detail", args=[self.product.pk]))
        self.assertFalse(Purchase.objects.filter(buyer=self.other_user, product=self.product).exists())

    def test_duplicate_purchase_request_is_not_created(self):
        Purchase.objects.create(buyer=self.other_user, product=self.product)
        self.client.login(username="other", password="SecurePass123!")

        response = self.client.post(reverse("purchase_request", args=[self.product.pk]))

        self.assertRedirects(response, reverse("my_page"))
        self.assertEqual(Purchase.objects.filter(buyer=self.other_user, product=self.product).count(), 1)

    def test_buyer_can_cancel_purchase_request(self):
        purchase = Purchase.objects.create(buyer=self.other_user, product=self.product)
        self.client.login(username="other", password="SecurePass123!")

        response = self.client.post(reverse("purchase_cancel", args=[self.product.pk]))

        purchase.refresh_from_db()
        self.assertEqual(purchase.status, Purchase.Status.CANCELED)
        self.assertRedirects(response, reverse("my_page"))

    def test_canceled_purchase_request_is_hidden_from_my_page(self):
        Purchase.objects.create(
            buyer=self.other_user,
            product=self.product,
            status=Purchase.Status.CANCELED,
        )
        self.client.login(username="other", password="SecurePass123!")

        response = self.client.get(reverse("my_page"))

        self.assertNotContains(response, "Vintage Camera")
        self.assertContains(response, "아직 구매 요청이 없습니다.")

    def test_my_page_shows_purchase_cancel_button_for_requested_purchase(self):
        Purchase.objects.create(buyer=self.other_user, product=self.product)
        self.client.login(username="other", password="SecurePass123!")

        response = self.client.get(reverse("my_page"))

        self.assertContains(response, reverse("purchase_cancel", args=[self.product.pk]))
        self.assertContains(response, "요청 취소")

    def test_my_page_shows_my_products_and_favorites(self):
        Favorite.objects.create(user=self.other_user, product=self.product)
        Purchase.objects.create(buyer=self.other_user, product=self.product)
        self.client.login(username="other", password="SecurePass123!")

        response = self.client.get(reverse("my_page"))

        self.assertContains(response, "my-page-shell")
        self.assertContains(response, "내 활동 요약")
        self.assertContains(response, "등록 상품")
        self.assertContains(response, "Vintage Camera")
        self.assertContains(response, "찜한 상품")
        self.assertContains(response, "내 구매 요청")

    def test_my_page_shows_favorite_cancel_button_for_favorite_products(self):
        Favorite.objects.create(user=self.other_user, product=self.product)
        self.client.login(username="other", password="SecurePass123!")

        response = self.client.get(reverse("my_page"))

        self.assertContains(response, reverse("favorite_toggle", args=[self.product.pk]))
        self.assertContains(response, "찜 취소")
        self.assertContains(response, f'value="{reverse("my_page")}"')

    def test_seller_my_page_shows_received_purchase_requests(self):
        Purchase.objects.create(buyer=self.other_user, product=self.product)
        self.client.login(username="seller", password="SecurePass123!")

        response = self.client.get(reverse("my_page"))

        self.assertContains(response, "받은 구매 요청")
        self.assertContains(response, "other")
        self.assertContains(response, "Vintage Camera")

    def test_received_purchase_empty_state_has_no_product_create_button(self):
        self.client.login(username="seller", password="SecurePass123!")

        response = self.client.get(reverse("my_page"))

        self.assertContains(response, "아직 받은 구매 요청이 없습니다.")
        self.assertNotContains(response, "상품 더 등록하기")


class SeedDataCommandTests(TestCase):
    def test_seed_data_creates_categories_users_products_and_images(self):
        with TemporaryDirectory() as temp_dir:
            with override_settings(MEDIA_ROOT=Path(temp_dir)):
                call_command("seed_data", verbosity=0)

                self.assertGreaterEqual(Category.objects.count(), 8)
                self.assertTrue(get_user_model().objects.filter(username="seller1").exists())
                self.assertGreaterEqual(Product.objects.count(), 6)
                for product in Product.objects.all():
                    self.assertTrue(product.image)
                    self.assertTrue((Path(temp_dir) / product.image.name).exists())

                product_count = Product.objects.count()
                call_command("seed_data", verbosity=0)
                self.assertEqual(Product.objects.count(), product_count)
