from django.db.models import Sum

from .models import CartItem


def cart_count(request):
    """Число товаров в корзине (показывается в меню)."""
    if request.user.is_authenticated:
        n = CartItem.objects.filter(user=request.user).aggregate(n=Sum("quantity"))["n"]
        return {"cart_count": n or 0}
    return {"cart_count": 0}
