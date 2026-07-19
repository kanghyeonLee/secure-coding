from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import ProductForm
from .models import Category, Favorite, Product, Purchase


def product_list(request):
    query = request.GET.get("q", "").strip()
    selected_category = request.GET.get("category", "").strip()
    products = Product.objects.select_related("seller", "category")
    if query:
        products = products.filter(
            Q(title__icontains=query)
            | Q(description__icontains=query)
            | Q(category__name__icontains=query)
        )
    if selected_category.isdigit():
        products = products.filter(category_id=selected_category)

    featured_products = products[:5]
    categories = Category.objects.all()
    return render(
        request,
        "products/product_list.html",
        {
            "products": products,
            "featured_products": featured_products,
            "categories": categories,
            "query": query,
            "selected_category": selected_category,
        },
    )


def product_detail(request, pk):
    product = get_object_or_404(
        Product.objects.select_related("seller", "category"),
        pk=pk,
    )
    is_owner = request.user.is_authenticated and product.seller_id == request.user.id
    is_favorited = False
    if request.user.is_authenticated:
        is_favorited = Favorite.objects.filter(user=request.user, product=product).exists()
    return render(
        request,
        "products/product_detail.html",
        {
            "product": product,
            "is_owner": is_owner,
            "can_favorite": request.user.is_authenticated and not is_owner,
            "can_purchase": request.user.is_authenticated
            and not is_owner
            and product.status != Product.Status.SOLD,
            "is_favorited": is_favorited,
        },
    )


@login_required
def product_create(request):
    if request.method == "POST":
        form = ProductForm(request.POST, request.FILES)
        if form.is_valid():
            product = form.save(commit=False)
            product.seller = request.user
            product.category = form.resolved_category()
            product.save()
            messages.success(request, "Product created.")
            return redirect("product_detail", pk=product.pk)
    else:
        form = ProductForm()

    return render(request, "products/product_form.html", {"form": form, "mode": "create"})


def ensure_owner(request, product):
    if product.seller_id != request.user.id:
        raise PermissionDenied("Only the product owner can change this product.")


@login_required
def product_update(request, pk):
    product = get_object_or_404(Product, pk=pk)
    ensure_owner(request, product)

    if request.method == "POST":
        form = ProductForm(request.POST, request.FILES, instance=product)
        if form.is_valid():
            product = form.save(commit=False)
            product.category = form.resolved_category()
            product.save()
            messages.success(request, "Product updated.")
            return redirect("product_detail", pk=product.pk)
    else:
        form = ProductForm(instance=product)

    return render(request, "products/product_form.html", {"form": form, "mode": "update"})


@login_required
@require_POST
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)
    ensure_owner(request, product)
    product.delete()
    messages.success(request, "Product deleted.")
    return redirect("product_list")


@login_required
@require_POST
def product_status(request, pk):
    product = get_object_or_404(Product, pk=pk)
    ensure_owner(request, product)

    status = request.POST.get("status")
    allowed_statuses = {choice[0] for choice in Product.Status.choices}
    if status in allowed_statuses:
        product.status = status
        product.save(update_fields=["status", "updated_at"])
        messages.success(request, "Product status updated.")
    else:
        messages.error(request, "Invalid product status.")
    return redirect("product_detail", pk=product.pk)


@login_required
@require_POST
def favorite_toggle(request, pk):
    product = get_object_or_404(Product, pk=pk)
    next_url = request.POST.get("next", "")
    redirect_url = "product_detail"
    redirect_kwargs = {"pk": product.pk}
    if url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        redirect_url = next_url
        redirect_kwargs = {}

    if product.seller_id == request.user.id:
        messages.info(request, "본인 상품은 찜할 수 없습니다.")
        return redirect(redirect_url, **redirect_kwargs)

    favorite = Favorite.objects.filter(user=request.user, product=product).first()
    if favorite:
        favorite.delete()
        messages.success(request, "Favorite removed.")
    else:
        Favorite.objects.create(user=request.user, product=product)
        messages.success(request, "Favorite added.")
    return redirect(redirect_url, **redirect_kwargs)


@login_required
def purchase_request(request, pk):
    product = get_object_or_404(
        Product.objects.select_related("seller", "category"),
        pk=pk,
    )
    if product.seller_id == request.user.id:
        messages.info(request, "본인 상품에는 구매 요청을 보낼 수 없습니다.")
        return redirect("product_detail", pk=product.pk)
    if product.status == Product.Status.SOLD:
        messages.error(request, "판매완료 상품에는 구매 요청을 보낼 수 없습니다.")
        return redirect("product_detail", pk=product.pk)

    existing_purchase = Purchase.objects.filter(buyer=request.user, product=product).first()
    if request.method == "POST":
        if existing_purchase and existing_purchase.status != Purchase.Status.CANCELED:
            messages.info(request, "이미 구매 요청을 보낸 상품입니다.")
        elif existing_purchase:
            existing_purchase.status = Purchase.Status.REQUESTED
            existing_purchase.save(update_fields=["status"])
            messages.success(request, "구매 요청을 다시 보냈습니다.")
        else:
            Purchase.objects.create(buyer=request.user, product=product)
            messages.success(request, "구매 요청을 보냈습니다.")
        return redirect("my_page")

    return render(
        request,
        "products/purchase_confirm.html",
        {"product": product, "existing_purchase": existing_purchase},
    )


@login_required
@require_POST
def purchase_cancel(request, pk):
    purchase = get_object_or_404(
        Purchase,
        buyer=request.user,
        product_id=pk,
    )
    purchase.status = Purchase.Status.CANCELED
    purchase.save(update_fields=["status"])
    messages.success(request, "구매 요청을 취소했습니다.")
    return redirect("my_page")


@login_required
def my_page(request):
    my_products = Product.objects.filter(seller=request.user).select_related("category")
    favorite_products = Product.objects.filter(favorites__user=request.user).select_related(
        "seller",
        "category",
    )
    purchase_requests = Purchase.objects.filter(buyer=request.user).select_related(
        "product",
        "product__seller",
        "product__category",
    ).exclude(status=Purchase.Status.CANCELED)
    received_purchase_requests = Purchase.objects.filter(
        product__seller=request.user,
    ).select_related(
        "buyer",
        "product",
        "product__category",
    ).exclude(status=Purchase.Status.CANCELED)
    return render(
        request,
        "products/my_page.html",
        {
            "my_products": my_products,
            "favorite_products": favorite_products,
            "purchase_requests": purchase_requests,
            "received_purchase_requests": received_purchase_requests,
            "my_product_count": my_products.count(),
            "favorite_count": favorite_products.count(),
            "purchase_request_count": purchase_requests.count(),
            "received_purchase_request_count": received_purchase_requests.count(),
        },
    )

# Create your views here.
