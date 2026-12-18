from django.contrib import admin

from .models import (CartItem, Category, Feedback, Order, OrderItem, Product,
                     ProductImage, ProductProperty, User, UserAction)


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("email", "name", "role", "created_at", "last_login")
    exclude = ("password",)

    def has_add_permission(self, request):
        return False  # пользователи создаются только через регистрацию на сайте


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "price", "quantity", "available")
    list_editable = ("price", "quantity")
    list_filter = ("category",)
    search_fields = ("name", "description")


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ("created_at", "user", "product", "subject", "rating", "status")
    list_editable = ("status",)


admin.site.register([Category, ProductProperty, ProductImage, CartItem, Order, OrderItem, UserAction])
