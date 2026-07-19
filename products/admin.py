from django.contrib import admin

from .models import Category, Favorite, Product, Purchase


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("title", "seller", "category", "price", "status", "created_at")
    list_filter = ("status", "category", "created_at")
    search_fields = ("title", "description", "seller__username")
    readonly_fields = ("created_at", "updated_at")


@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
    list_display = ("user", "product", "created_at")
    search_fields = ("user__username", "product__title")


@admin.register(Purchase)
class PurchaseAdmin(admin.ModelAdmin):
    list_display = ("buyer", "product", "status", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("buyer__username", "product__title")
    readonly_fields = ("created_at",)
