from django.urls import path

from . import views

urlpatterns = [
    path("", views.index, name="index"),
    path("objects/", views.objects, name="objects"),
    path("about/", views.about, name="about"),
    path("contacts/", views.contacts, name="contacts"),
    path("contacts/send/", views.send_feedback, name="send_feedback"),
    path("product/<int:pk>/", views.product_detail, name="product"),
    path("product/<int:pk>/review/", views.add_review, name="add_review"),
    path("cart/", views.cart, name="cart"),
    path("cart/add/<int:pk>/", views.cart_add, name="cart_add"),
    path("cart/remove/<int:pk>/", views.cart_remove, name="cart_remove"),
    path("checkout/", views.checkout, name="checkout"),
    path("account/", views.account, name="account"),
    path("account/profile/", views.update_profile, name="update_profile"),
    path("account/password/", views.change_password, name="change_password"),
    path("privacy/", views.privacy, name="privacy"),
    path("api/register/", views.api_register, name="api_register"),
    path("api/login/", views.api_login, name="api_login"),
    path("api/logout/", views.api_logout, name="api_logout"),
    path("api/profile/", views.api_profile, name="api_profile"),
    path("api/feedback/", views.api_feedback, name="api_feedback"),
    path("api/search/", views.api_search, name="api_search"),
    path("api/actions/", views.api_actions, name="api_actions"),
]
