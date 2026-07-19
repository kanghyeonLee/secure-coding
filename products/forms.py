from pathlib import Path

from django import forms

from .models import Category, Product


ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
ALLOWED_IMAGE_CONTENT_TYPES = {
    "image/jpeg",
    "image/png",
    "image/gif",
    "image/webp",
}
MAX_IMAGE_SIZE = 2 * 1024 * 1024
OTHER_CATEGORY_NAME = "기타"


class ProductImageField(forms.ImageField):
    def clean(self, data, initial=None):
        if not data and initial:
            return initial

        image = data or initial
        if not image:
            raise forms.ValidationError("Product image is required.")

        suffixes = Path(image.name).suffixes
        if len(suffixes) > 1:
            raise forms.ValidationError("Image file name must have a single extension.")

        extension = Path(image.name).suffix.lower()
        if extension not in ALLOWED_IMAGE_EXTENSIONS:
            raise forms.ValidationError("Only JPG, PNG, GIF, or WEBP images are allowed.")

        content_type = getattr(image, "content_type", "")
        if content_type not in ALLOWED_IMAGE_CONTENT_TYPES:
            raise forms.ValidationError("Invalid image content type.")

        if image.size > MAX_IMAGE_SIZE:
            raise forms.ValidationError("Image file size must be 2MB or less.")

        return super().clean(data, initial)


class ProductForm(forms.ModelForm):
    image = ProductImageField(required=True)
    custom_category = forms.CharField(
        required=False,
        max_length=50,
        label="직접 입력",
        help_text="기타를 선택한 경우 새 카테고리 이름을 입력하세요.",
    )

    class Meta:
        model = Product
        fields = ("category", "custom_category", "title", "description", "price", "status", "image")

    def clean(self):
        cleaned_data = super().clean()
        category = cleaned_data.get("category")
        custom_category = (cleaned_data.get("custom_category") or "").strip()
        if category and category.name == OTHER_CATEGORY_NAME and not custom_category:
            self.add_error("custom_category", "기타를 선택한 경우 카테고리를 직접 입력하세요.")
        return cleaned_data

    def resolved_category(self):
        category = self.cleaned_data["category"]
        custom_category = (self.cleaned_data.get("custom_category") or "").strip()
        if category.name != OTHER_CATEGORY_NAME:
            return category
        return Category.objects.get_or_create(name=custom_category)[0]
