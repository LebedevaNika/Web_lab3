from django.core.management.base import BaseCommand

from shop.models import Category, Feedback, Product, ProductProperty, User

# (название, цена, картинка из static/img, количество в наличии, площадь)
DATA = [
    ("Квартиры", "flats", [
        ("1-комнатная, 38 м²", 5900000, "квартира2.jpg", 5, "38 м²"),
        ("2-комнатная, 54 м²", 8400000, "квартира1.jpg", 5, "54 м²"),
        ("3-комнатная, 82 м²", 12700000, "квартира4.jpg", 3, "82 м²")]),
    ("Дома", "houses", [
        ("Дом с участком, 120 м²", 15900000, "дом.jpg", 2, "120 м²"),
        ("Коттедж, 180 м²", 24500000, "дом4.jpg", 1, "180 м²"),
        ("Дача, 60 м²", 6300000, "дом2.png", 4, "60 м²")]),
    ("Коммерческая недвижимость", "commercial", [
        ("Офис в центре, 75 м²", 11200000, "офис.jpg", 3, "75 м²"),
        ("Торговое помещение, 40 м²", 7800000, "торговое.jpg", 2, "40 м²"),
        ("Склад, 300 м²", 14000000, "склад.jpg", 1, "300 м²")]),
]


class Command(BaseCommand):
    help = "Заполняет БД: категории, товары с остатками, администратор и тестовый пользователь"

    def handle(self, *args, **options):
        for cat_name, key, products in DATA:
            category, _ = Category.objects.get_or_create(alias=key, defaults={"name": cat_name})
            for i, (name, price, image, qty, area) in enumerate(products, 1):
                product, created = Product.objects.get_or_create(alias=f"{key}-{i}", defaults={
                    "category": category, "name": name, "price": price, "image": image, "quantity": qty,
                    "short_description": f"{cat_name}: {name}",
                    "description": f"{name}. Проверенный объект, юридическая чистота подтверждена. "
                                   f"Показ в любое удобное время.",
                    "meta_title": name,
                })
                if created:
                    ProductProperty.objects.create(product=product, property_name="Площадь", property_value=area)
        admin, _ = User.objects.get_or_create(email="admin@example.ru", defaults={
            "name": "Администратор", "role": "admin"})
        if not admin.has_usable_password():
            admin.set_password("Admin12345")
            admin.save(update_fields=["password"])
        if admin.role != "admin":
            admin.role = "admin"
            admin.save(update_fields=["role"])
        user, created = User.objects.get_or_create(email="user@example.ru", defaults={
            "name": "Тестовый пользователь", "role": "user"})
        if created:
            user.set_password("User12345")
            user.save(update_fields=["password"])
        demo_product = Product.objects.order_by("id").first()
        if demo_product and not Feedback.objects.filter(user=user, product=demo_product).exists():
            Feedback.objects.create(user=user, product=demo_product,
                subject=f"Отзыв: {demo_product.name}", message="Удобное расположение и хорошая планировка.", rating=5)
        self.stdout.write(self.style.SUCCESS(
            "Готово. Админ: admin@example.ru / Admin12345 | Пользователь: user@example.ru / User12345"))
