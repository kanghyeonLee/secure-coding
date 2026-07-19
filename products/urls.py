from django.urls import path

from . import views

urlpatterns = [
    path("", views.product_list, name="product_list"),
    path("products/new/", views.product_create, name="product_create"),
    path("products/<int:pk>/", views.product_detail, name="product_detail"),
    path("products/<int:pk>/edit/", views.product_update, name="product_update"),
    path("products/<int:pk>/delete/", views.product_delete, name="product_delete"),
    path("products/<int:pk>/status/", views.product_status, name="product_status"),
    path("products/<int:pk>/favorite/", views.favorite_toggle, name="favorite_toggle"),
    path("products/<int:pk>/purchase/", views.purchase_request, name="purchase_request"),
    path("products/<int:pk>/purchase/cancel/", views.purchase_cancel, name="purchase_cancel"),
    path("my/", views.my_page, name="my_page"),
]
