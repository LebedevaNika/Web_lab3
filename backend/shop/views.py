from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import (CartItem, Category, Feedback, Order, OrderItem, Product,
                     User, UserAction, money)

SUBJECTS = ["Покупка", "Продажа", "Другое"]


def log(request, action, page=""):
    """Запись действия пользователя в таблицу user_actions."""
    if request.user.is_authenticated:
        UserAction.objects.create(user=request.user, action=action, page=page)


# ---------------- страницы ----------------
def index(request):
    return render(request, "shop/index.html", {
        "products": Product.objects.all()[:3],
        "slides": Product.objects.filter(quantity__gt=0).order_by("id")[:3],
    })


def objects(request):
    q = request.GET.get("q", "").strip()
    if q:
        history = request.session.get("search_history", [])
        request.session["search_history"] = ([q] + [x for x in history if x != q])[:5]
    groups = []
    for category in Category.objects.all():
        products = category.products.all()
        if q:  # поиск по названию и описанию
            products = products.filter(Q(name__icontains=q) | Q(description__icontains=q)
                                       | Q(short_description__icontains=q))
        if products:
            groups.append((category, products))
    return render(request, "shop/objects.html", {"groups": groups, "q": q})


def about(request):
    return render(request, "shop/about.html")


def contacts(request):
    return render(request, "shop/contacts.html", {"subjects": SUBJECTS})


def privacy(request):
    return render(request, "shop/privacy.html")


def product_detail(request, pk):
    product = get_object_or_404(Product, pk=pk)
    recent = request.session.get("last_viewed", [])
    request.session["last_viewed"] = ([pk] + [x for x in recent if x != pk])[:5]
    log(request, "view_product", product.name)
    return render(request, "shop/product.html", {
        "product": product,
        "reviews": product.reviews.select_related("user"),
        "properties": product.properties.all(),
    })


# ---------------- отзывы и обратная связь ----------------
@require_POST
@login_required
def add_review(request, pk):
    product = get_object_or_404(Product, pk=pk)
    message = request.POST.get("message", "").strip()
    try:
        rating = int(request.POST.get("rating", ""))
    except ValueError:
        rating = 0
    if not 1 <= rating <= 5:
        messages.error(request, "Оценка должна быть от 1 до 5.")
    elif len(message) < 5:
        messages.error(request, "Отзыв слишком короткий (минимум 5 символов).")
    else:
        Feedback.objects.create(user=request.user, product=product,
                                subject=f"Отзыв: {product.name}", message=message, rating=rating)
        log(request, "add_review", product.name)
        messages.success(request, "Спасибо! Отзыв добавлен.")
    return redirect("product", pk=pk)


@require_POST
@login_required
def send_feedback(request):
    subject = request.POST.get("subject", "")
    message = request.POST.get("message", "").strip()
    if subject not in SUBJECTS:
        messages.error(request, "Выберите тему обращения.")
    elif len(message) < 10:
        messages.error(request, "Сообщение слишком короткое (минимум 10 символов).")
    else:
        Feedback.objects.create(user=request.user, subject=subject, message=message)
        log(request, "send_feedback", subject)
        messages.success(request, "Сообщение отправлено. Мы скоро ответим.")
    return redirect("contacts")


# ---------------- корзина ----------------
@login_required
def cart(request):
    items = CartItem.objects.filter(user=request.user).select_related("product")
    request.session["cart_preview"] = list(items.values("product_id", "quantity"))
    total = sum(i.subtotal for i in items)
    return render(request, "shop/cart.html", {"items": items, "total_text": money(total)})


@require_POST
@login_required
def cart_add(request, pk):
    product = get_object_or_404(Product, pk=pk)
    try:
        qty = int(request.POST.get("quantity", 1))
    except ValueError:
        qty = 0
    item = CartItem.objects.filter(user=request.user, product=product).first()
    have = item.quantity if item else 0
    if qty < 1:
        messages.error(request, "Укажите количество от 1.")
    elif have + qty > product.quantity:
        # Например: в наличии 5, пытаемся добавить 6 -> ошибка
        text = f"Недостаточно товара «{product.name}»: в наличии {product.quantity} шт."
        if have:
            text += f", в корзине уже {have} шт."
        messages.error(request, text)
    else:
        if item:
            item.quantity += qty
            item.save()
        else:
            CartItem.objects.create(user=request.user, product=product, quantity=qty)
        log(request, "add_to_cart", product.name)
        request.session["cart_preview"] = list(CartItem.objects.filter(user=request.user).values("product_id", "quantity"))
        messages.success(request, f"«{product.name}» добавлен в корзину ({qty} шт.).")
    return redirect("product", pk=pk)


@require_POST
@login_required
def cart_remove(request, pk):
    CartItem.objects.filter(user=request.user, product_id=pk).delete()
    return redirect("cart")


@require_POST
@login_required
@transaction.atomic
def checkout(request):
    """Покупка: остаток в БД уменьшается ТОЛЬКО здесь, после оформления."""
    items = list(CartItem.objects.filter(user=request.user))
    if not items:
        messages.error(request, "Корзина пуста.")
        return redirect("cart")
    # блокируем строки товаров, чтобы два покупателя не купили один и тот же остаток
    products = {p.pk: p for p in Product.objects.select_for_update()
                .filter(pk__in=[i.product_id for i in items])}
    errors = [f"«{products[i.product_id].name}»: в наличии {products[i.product_id].quantity} шт., "
              f"в корзине {i.quantity} шт." for i in items if i.quantity > products[i.product_id].quantity]
    if errors:
        messages.error(request, "Не хватает товара. " + " ".join(errors))
        return redirect("cart")
    total = sum(products[i.product_id].price * i.quantity for i in items)
    order = Order.objects.create(user=request.user, total=total)
    for i in items:
        p = products[i.product_id]
        OrderItem.objects.create(order=order, product=p, product_name=p.name, price=p.price, quantity=i.quantity)
        p.quantity -= i.quantity  # уменьшаем остаток
        p.save()
    CartItem.objects.filter(user=request.user).delete()
    request.session["cart_preview"] = []
    log(request, "checkout", f"Заказ №{order.pk}")
    messages.success(request, f"Заказ №{order.pk} оформлен. Спасибо за покупку!")
    return redirect("account")


# ---------------- личный кабинет ----------------
@login_required
def account(request):
    feedback = Feedback.objects.select_related("user", "product")
    if request.user.role != "admin":  # пользователь видит только свои, админ — все
        feedback = feedback.filter(user=request.user)
    return render(request, "shop/account.html", {
        "feedback": feedback,
        "orders": Order.objects.filter(user=request.user).prefetch_related("items"),
    })


@login_required
def update_profile(request):
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        email = request.POST.get("email", "").strip().lower()
        try:
            validate_email(email)
        except ValidationError:
            messages.error(request, "Введите корректный email.")
            return redirect("account")
        if len(name) < 3:
            messages.error(request, "Имя должно содержать минимум 3 символа.")
            return redirect("account")
        if User.objects.filter(email__iexact=email).exclude(pk=request.user.pk).exists():
            messages.error(request, "Этот email уже занят.")
            return redirect("account")
        request.user.name, request.user.email = name, email
        request.user.save(update_fields=["name", "email"])
        log(request, "update_profile")
        messages.success(request, "Профиль обновлён.")
    return redirect("account")


@login_required
def change_password(request):
    if request.method == "POST":
        old = request.POST.get("old_password", "")
        new = request.POST.get("new_password", "")
        if not request.user.check_password(old):
            messages.error(request, "Старый пароль введён неверно.")
        elif len(new) < 8:
            messages.error(request, "Новый пароль должен содержать минимум 8 символов.")
        else:
            request.user.set_password(new)
            request.user.save(update_fields=["password"])
            from django.contrib.auth import update_session_auth_hash
            update_session_auth_hash(request, request.user)
            log(request, "change_password")
            messages.success(request, "Пароль изменён.")
    return redirect("account")


@login_required
def api_profile(request):
    if request.method == "GET":
        return JsonResponse({"id": request.user.pk, "name": request.user.name,
                             "email": request.user.email, "role": request.user.role})
    if request.method != "PUT":
        return JsonResponse({"error": "Метод не поддерживается."}, status=405)
    import json
    try:
        data = json.loads(request.body or "{}")
        name, email = str(data.get("name", "")).strip(), str(data.get("email", "")).strip().lower()
        validate_email(email)
    except (ValueError, TypeError, ValidationError):
        return JsonResponse({"error": "Проверьте имя и email."}, status=400)
    if len(name) < 3 or User.objects.filter(email__iexact=email).exclude(pk=request.user.pk).exists():
        return JsonResponse({"error": "Имя слишком короткое или email уже занят."}, status=400)
    request.user.name, request.user.email = name, email
    request.user.save(update_fields=["name", "email"])
    log(request, "update_profile", "api")
    return JsonResponse({"ok": True})


@login_required
def api_feedback(request):
    qs = Feedback.objects.select_related("user", "product")
    if request.user.role != "admin":
        qs = qs.filter(user=request.user)
    if request.method == "GET":
        return JsonResponse({"items": [{"id": f.pk, "user": f.user.name,
            "product": f.product.name if f.product else None, "subject": f.subject,
            "message": f.message, "rating": f.rating, "status": f.status,
            "created_at": f.created_at.isoformat()} for f in qs]})
    if request.method == "POST":
        import json
        try:
            data = json.loads(request.body or "{}") if request.content_type == "application/json" else request.POST
            subject = str(data.get("subject", "Другое")).strip()
            message = str(data.get("message", "")).strip()
            product_id = data.get("product_id")
            rating_value = data.get("rating")
            rating = int(rating_value) if rating_value not in (None, "") else None
        except (ValueError, TypeError):
            return JsonResponse({"error": "Некорректные данные."}, status=400)
        if len(message) < 10 or (rating is not None and not 1 <= rating <= 5) or (product_id and rating is None):
            return JsonResponse({"error": "Сообщение от 10 символов, оценка от 1 до 5."}, status=400)
        product = get_object_or_404(Product, pk=product_id) if product_id else None
        feedback = Feedback.objects.create(user=request.user, product=product,
            subject=subject[:200], message=message, rating=rating)
        log(request, "send_feedback", subject)
        return JsonResponse({"ok": True, "id": feedback.pk}, status=201)
    return JsonResponse({"error": "Метод не поддерживается."}, status=405)


@login_required
def api_actions(request):
    items = UserAction.objects.filter(user=request.user)[:50]
    return JsonResponse({"items": [{"action": a.action, "page": a.page,
        "created_at": a.created_at.isoformat()} for a in items]})


def api_search(request):
    q = request.GET.get("q", "").strip()
    products = Product.objects.none()
    if q:
        products = Product.objects.filter(Q(name__icontains=q) | Q(description__icontains=q)
            | Q(short_description__icontains=q))[:50]
    return JsonResponse({"query": q, "items": [{"id": p.pk, "name": p.name,
        "price": str(p.price), "quantity": p.quantity,
        "url": f"/product/{p.pk}/"} for p in products]})


# ---------------- регистрация / вход / выход (JSON) ----------------
@require_POST
def api_register(request):
    name = request.POST.get("name", "").strip()
    email = request.POST.get("email", "").strip().lower()
    password = request.POST.get("password", "")
    errors = []
    if len(name) < 3:
        errors.append("Имя — минимум 3 символа.")
    try:
        validate_email(email)
    except ValidationError:
        errors.append("Введите корректный email.")
    if len(password) < 8:
        errors.append("Пароль — минимум 8 символов.")
    if errors:
        return JsonResponse({"ok": False, "errors": errors}, status=400)
    exists = {"ok": False, "errors": ["Аккаунт с таким email уже существует."]}
    if User.objects.filter(email__iexact=email).exists():  # проверка: нет ли уже такого аккаунта
        return JsonResponse(exists, status=409)
    try:
        User.objects.create_user(email=email, name=name, password=password)  # роль всегда user
    except IntegrityError:
        return JsonResponse(exists, status=409)
    # Автоматического входа НЕТ: после регистрации пользователь входит повторно
    return JsonResponse({"ok": True, "email": email, "message": "Аккаунт создан. Теперь войдите."})


@require_POST
def api_login(request):
    email = request.POST.get("email", "").strip().lower()
    user = authenticate(request, username=email, password=request.POST.get("password", ""))
    if user is None:
        return JsonResponse({"ok": False, "errors": ["Неверный email или пароль."]}, status=401)
    login(request, user)  # создаёт сессию и обновляет last_login
    log(request, "login")
    return JsonResponse({"ok": True})


@require_POST
def api_logout(request):
    log(request, "logout")
    logout(request)
    return redirect("index")
