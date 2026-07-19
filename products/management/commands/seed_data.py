from io import BytesIO
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.files import File
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from PIL import Image, ImageDraw

from products.models import Category, Product


DEFAULT_CATEGORIES = [
    "디지털기기",
    "생활가전",
    "가구/인테리어",
    "의류",
    "도서",
    "스포츠/레저",
    "취미/게임",
    "기타",
]

SAMPLE_PRODUCTS = [
    ("seller1", "디지털기기", "미러리스 카메라", "상태 좋은 입문용 미러리스 카메라입니다.", 320000, "mirrorless-camera.jpg", "#2f6f73"),
    ("seller1", "생활가전", "소형 공기청정기", "원룸에서 사용하기 좋은 공기청정기입니다.", 45000, "air-purifier.jpg", "#557c55"),
    ("seller2", "가구/인테리어", "원목 사이드 테이블", "침대 옆에 두기 좋은 작은 테이블입니다.", 30000, "side-table.jpg", "#8a6f45"),
    ("seller2", "의류", "겨울 코트", "두껍고 따뜻한 베이지 코트입니다.", 55000, "winter-coat.jpg", "#a66a5b"),
    ("seller3", "도서", "파이썬 입문서", "필기 거의 없는 프로그래밍 입문서입니다.", 12000, "python-book.jpg", "#4f5f8f"),
    ("seller3", "취미/게임", "보드게임 세트", "구성품 모두 있는 가족용 보드게임입니다.", 18000, "board-game.jpg", "#8f5a83"),
]

SAMPLE_IMAGE_DIR = Path(__file__).resolve().parents[2] / "static" / "products" / "sample_images"


class Command(BaseCommand):
    help = "Create default categories, demo users, and sample products."

    def handle(self, *args, **options):
        categories = {
            name: Category.objects.get_or_create(name=name)[0]
            for name in DEFAULT_CATEGORIES
        }
        self.cleanup_legacy_x_category(categories["기타"])

        users = self.create_users()
        created_count = 0
        for username, category_name, title, description, price, image_name, color in SAMPLE_PRODUCTS:
            product, created = Product.objects.get_or_create(
                title=title,
                defaults={
                    "seller": users[username],
                    "category": categories[category_name],
                    "description": description,
                    "price": price,
                    "status": Product.Status.AVAILABLE,
                },
            )
            if created or not product.image or Path(product.image.name).name != image_name:
                self.set_product_image(product, image_name, title, color)
            if created:
                created_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Seed data ready: {len(categories)} categories, {len(users)} users, {created_count} new products."
            )
        )

    def create_users(self):
        User = get_user_model()
        users = {}
        for username in ("seller1", "seller2", "seller3"):
            user, created = User.objects.get_or_create(
                username=username,
                defaults={"email": f"{username}@example.com"},
            )
            if created:
                user.set_password("SecurePass123!")
                user.save(update_fields=["password"])
            users[username] = user
        return users

    def cleanup_legacy_x_category(self, other_category):
        legacy = Category.objects.filter(name__iexact="x").first()
        if not legacy:
            return
        Product.objects.filter(category=legacy).update(category=other_category)
        legacy.delete()

    def make_sample_image(self, title, color):
        image = Image.new("RGB", (960, 640), color=color)
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 470, 960, 640), fill=(20, 20, 20))
        draw.text((48, 520), title, fill=(255, 255, 255))
        buffer = BytesIO()
        image.save(buffer, format="JPEG", quality=90)
        return ContentFile(buffer.getvalue())

    def slugify(self, value):
        return Path(value.replace(" ", "-")).stem

    def set_product_image(self, product, image_name, title, fallback_color):
        image_path = SAMPLE_IMAGE_DIR / image_name
        if image_path.exists():
            with image_path.open("rb") as image_file:
                product.image.save(image_name, File(image_file), save=True)
            return

        product.image.save(
            f"{self.slugify(title)}.jpg",
            self.make_sample_image(title, fallback_color),
            save=True,
        )
