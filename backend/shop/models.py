from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


def money(n):
    """8400000 -> '8 400 000'"""
    return f"{int(n):,}".replace(",", "\u00a0")


# ---------- Пользователи ----------
class UserManager(BaseUserManager):
    def create_user(self, email, name, password, role="user"):
        user = self.model(email=self.normalize_email(email), name=name, role=role)
        user.set_password(password)  # сохраняется хэш (bcrypt), не пароль
        user.save(using=self._db)
        return user

    def create_superuser(self, email, name, password):
        return self.create_user(email, name, password, role="admin")


class User(AbstractBaseUser):
    ROLES = [("user", "Пользователь"), ("admin", "Администратор")]
    name = models.CharField("Имя", max_length=100)
    email = models.EmailField("Email", unique=True)
    password = models.CharField("Хэш пароля", max_length=128, db_column="password_hash")
    role = models.CharField("Роль", max_length=10, choices=ROLES, default="user")
    created_at = models.DateTimeField("Дата регистрации", auto_now_add=True)
    # last_login уже есть в AbstractBaseUser

    objects = UserManager()
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["name"]

    class Meta:
        db_table = "users"
        verbose_name = "Пользователь"
        verbose_name_plural = "Пользователи"

    def __str__(self):
        return self.email

    # Доступ в админку Django — только у роли admin
    @property
    def is_staff(self):
        return self.role == "admin"

    @property
    def is_superuser(self):
        return self.role == "admin"

    def has_perm(self, perm, obj=None):
        return self.is_active and self.role == "admin"

    def has_module_perms(self, app_label):
        return self.is_active and self.role == "admin"


# ---------- Каталог ----------
class Category(models.Model):
    name = models.CharField("Название", max_length=100)
    alias = models.SlugField("Алиас", unique=True)

    class Meta:
        db_table = "categories"
        verbose_name = "Категория"
        verbose_name_plural = "Категории"

    def __str__(self):
        return self.name


class Product(models.Model):
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="products", verbose_name="Категория")
    manufacturer_id = models.PositiveSmallIntegerField("ID производителя", default=1)
    name = models.CharField("Название", max_length=255)
    alias = models.SlugField("Алиас", max_length=255)
    short_description = models.TextField("Краткое описание")
    description = models.TextField("Описание")
    price = models.DecimalField("Цена", max_digits=20, decimal_places=2)
    quantity = models.PositiveIntegerField("В наличии, шт.", default=0)
    image = models.CharField("Файл картинки (в static/img)", max_length=255)
    available = models.BooleanField("Доступен", default=True, editable=False)
    meta_keywords = models.CharField(max_length=255, blank=True)
    meta_description = models.CharField(max_length=255, blank=True)
    meta_title = models.CharField(max_length=255, blank=True)

    class Meta:
        db_table = "products"
        verbose_name = "Товар"
        verbose_name_plural = "Товары"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.available = self.quantity > 0  # доступность считается из остатка
        super().save(*args, **kwargs)

    @property
    def price_text(self):
        return money(self.price)


class ProductProperty(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="properties")
    property_name = models.CharField("Свойство", max_length=255)
    property_value = models.CharField("Значение", max_length=255)
    property_price = models.DecimalField("Цена со свойством", max_digits=20, decimal_places=2, default=0)

    class Meta:
        db_table = "product_properties"
        verbose_name = "Свойство товара"
        verbose_name_plural = "Свойства товаров"


class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image = models.CharField("Файл (в static/img)", max_length=255)
    title = models.CharField("Подпись", max_length=255)

    class Meta:
        db_table = "product_images"
        verbose_name = "Изображение товара"
        verbose_name_plural = "Изображения товаров"


# ---------- Корзина и заказы ----------
class CartItem(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="cart_items")
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)

    class Meta:
        db_table = "cart_items"
        unique_together = ("user", "product")
        verbose_name = "Позиция корзины"
        verbose_name_plural = "Корзины"

    @property
    def subtotal(self):
        return self.product.price * self.quantity

    @property
    def subtotal_text(self):
        return money(self.subtotal)


class Order(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="orders")
    total = models.DecimalField("Сумма", max_digits=20, decimal_places=2)
    created_at = models.DateTimeField("Дата", auto_now_add=True)

    class Meta:
        db_table = "orders"
        ordering = ["-created_at"]
        verbose_name = "Заказ"
        verbose_name_plural = "Заказы"

    @property
    def total_text(self):
        return money(self.total)


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True)
    product_name = models.CharField(max_length=255)
    price = models.DecimalField(max_digits=20, decimal_places=2)
    quantity = models.PositiveIntegerField()

    class Meta:
        db_table = "order_items"
        verbose_name = "Позиция заказа"
        verbose_name_plural = "Позиции заказов"


# ---------- Отзывы / обратная связь, журнал действий ----------
class Feedback(models.Model):
    STATUSES = [("new", "Новое"), ("in_progress", "В работе"), ("resolved", "Решено")]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="feedback")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, null=True, blank=True, related_name="reviews")
    subject = models.CharField("Тема", max_length=200)
    message = models.TextField("Сообщение")
    rating = models.PositiveSmallIntegerField("Оценка", null=True, blank=True,
                                              validators=[MinValueValidator(1), MaxValueValidator(5)])
    status = models.CharField("Статус", max_length=20, choices=STATUSES, default="new")
    created_at = models.DateTimeField("Дата", auto_now_add=True)

    class Meta:
        db_table = "feedback"
        ordering = ["-created_at"]
        verbose_name = "Отзыв / обращение"
        verbose_name_plural = "Отзывы и обращения"


class UserAction(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="actions")
    action = models.CharField(max_length=100)
    page = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "user_actions"
        ordering = ["-created_at"]
        verbose_name = "Действие пользователя"
        verbose_name_plural = "Журнал действий"
