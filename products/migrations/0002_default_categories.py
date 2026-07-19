from django.db import migrations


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


def create_default_categories(apps, schema_editor):
    Category = apps.get_model("products", "Category")
    for name in DEFAULT_CATEGORIES:
        Category.objects.get_or_create(name=name)


class Migration(migrations.Migration):
    dependencies = [
        ("products", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(create_default_categories, migrations.RunPython.noop),
    ]
