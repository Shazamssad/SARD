from __future__ import annotations

from django.urls import path

from .views import CartDetailView, CartItemDetailView, CartItemListCreateView, HealthView


urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("carts/<str:user_id>/", CartDetailView.as_view(), name="cart-detail"),
    path("carts/<str:user_id>/items/", CartItemListCreateView.as_view(), name="cart-item-list-create"),
    path("carts/<str:user_id>/items/<uuid:item_id>/", CartItemDetailView.as_view(), name="cart-item-detail"),
]
