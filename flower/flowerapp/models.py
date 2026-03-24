from django.db import models
import hashlib


class Role(models.TextChoices):
    ADMIN   = 'admin',   'Администратор'
    USER    = 'user',    'Пользователь'
    COURIER = 'courier', 'Доставщик'


class User(models.Model):
    username      = models.CharField(max_length=150, unique=True, verbose_name='Логин')
    password_hash = models.CharField(max_length=256, verbose_name='Пароль (хэш)')
    role          = models.CharField(max_length=20, choices=Role.choices,
                                     default=Role.USER, verbose_name='Роль')
    first_name    = models.CharField(max_length=100, verbose_name='Имя')
    last_name     = models.CharField(max_length=100, verbose_name='Фамилия')
    patronymic    = models.CharField(max_length=100, blank=True, verbose_name='Отчество')
    phone         = models.CharField(max_length=20, blank=True, verbose_name='Телефон')
    email         = models.EmailField(blank=True, verbose_name='Email')
    created_at    = models.DateTimeField(auto_now_add=True, verbose_name='Дата регистрации')
    is_active     = models.BooleanField(default=True, verbose_name='Активен')

    class Meta:
        db_table = 'fa_users'
        verbose_name = 'Пользователь'
        verbose_name_plural = 'Пользователи'

    def __str__(self):
        return f'{self.last_name} {self.first_name} ({self.get_role_display()})'

    def set_password(self, raw_password: str):
        self.password_hash = hashlib.sha256(raw_password.encode()).hexdigest()

    def check_password(self, raw_password: str) -> bool:
        return self.password_hash == hashlib.sha256(raw_password.encode()).hexdigest()

    @property
    def full_name(self) -> str:
        parts = [self.last_name, self.first_name]
        if self.patronymic:
            parts.append(self.patronymic)
        return ' '.join(parts)


# ─── Цветы ────────────────────────────────────────────────────────────────────

class FlowerType(models.Model):
    name        = models.CharField(max_length=100, verbose_name='Название цветка')
    description = models.TextField(blank=True, verbose_name='Описание')

    class Meta:
        db_table = 'fa_flower_types'
        verbose_name = 'Тип цветка'
        verbose_name_plural = 'Типы цветков'

    def __str__(self):
        return self.name


# ─── Букеты ───────────────────────────────────────────────────────────────────

class Bouquet(models.Model):
    name              = models.CharField(max_length=200, verbose_name='Название')
    description       = models.TextField(verbose_name='Описание')
    short_description = models.CharField(max_length=300, blank=True,
                                          verbose_name='Краткое описание')
    price             = models.DecimalField(max_digits=10, decimal_places=2,
                                             verbose_name='Цена (руб.)')
    # Физические параметры
    weight      = models.FloatField(verbose_name='Вес (г)')
    stem_length = models.FloatField(verbose_name='Длина стебля (см)')
    width       = models.FloatField(verbose_name='Ширина букета (см)')
    height      = models.FloatField(verbose_name='Высота букета (см)')
    # Доступность
    is_available   = models.BooleanField(default=True, verbose_name='В наличии')
    can_deliver    = models.BooleanField(default=True, verbose_name='Возможна доставка')
    stock_quantity = models.PositiveIntegerField(default=0, verbose_name='Остаток на складе')
    # Статистика
    total_sales  = models.PositiveIntegerField(default=0, verbose_name='Кол-во продаж')
    rating       = models.FloatField(default=0.0, verbose_name='Рейтинг')
    rating_count = models.PositiveIntegerField(default=0, verbose_name='Кол-во оценок')

    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата добавления')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Дата обновления')

    class Meta:
        db_table = 'fa_bouquets'
        verbose_name = 'Букет'
        verbose_name_plural = 'Букеты'

    def __str__(self):
        return self.name

    def get_main_image(self):
        img = self.images.filter(is_main=True).first()
        return img or self.images.first()

    def update_rating(self):
        reviews = self.reviews.all()
        if reviews.exists():
            self.rating       = sum(r.rating for r in reviews) / reviews.count()
            self.rating_count = reviews.count()
            self.save(update_fields=['rating', 'rating_count'])


class BouquetFlower(models.Model):
    """Состав букета — сколько цветков какого типа."""
    bouquet     = models.ForeignKey(Bouquet, on_delete=models.CASCADE,
                                    related_name='flowers', verbose_name='Букет')
    flower_type = models.ForeignKey(FlowerType, on_delete=models.PROTECT,
                                    verbose_name='Тип цветка')
    quantity    = models.PositiveIntegerField(verbose_name='Количество')

    class Meta:
        db_table = 'fa_bouquet_flowers'
        verbose_name = 'Цветок в букете'
        verbose_name_plural = 'Цветы в букете'
        unique_together = ('bouquet', 'flower_type')

    def __str__(self):
        return f'{self.flower_type.name} × {self.quantity}'


class BouquetImage(models.Model):
    bouquet = models.ForeignKey(Bouquet, on_delete=models.CASCADE,
                                 related_name='images', verbose_name='Букет')
    image   = models.ImageField(upload_to='bouquets/', verbose_name='Изображение')
    is_main = models.BooleanField(default=False, verbose_name='Главное фото')
    order   = models.PositiveIntegerField(default=0, verbose_name='Порядок')

    class Meta:
        db_table = 'fa_bouquet_images'
        verbose_name = 'Фото букета'
        verbose_name_plural = 'Фото букетов'
        ordering = ['order']

    def __str__(self):
        return f'Фото #{self.pk} — {self.bouquet.name}'


# ─── Отзывы ───────────────────────────────────────────────────────────────────

class Review(models.Model):
    bouquet    = models.ForeignKey(Bouquet, on_delete=models.CASCADE,
                                   related_name='reviews', verbose_name='Букет')
    user       = models.ForeignKey(User, on_delete=models.CASCADE,
                                   verbose_name='Пользователь')
    rating     = models.PositiveSmallIntegerField(verbose_name='Оценка (1–5)')
    comment    = models.TextField(blank=True, verbose_name='Комментарий')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата отзыва')

    class Meta:
        db_table = 'fa_reviews'
        verbose_name = 'Отзыв'
        verbose_name_plural = 'Отзывы'
        unique_together = ('bouquet', 'user')

    def __str__(self):
        return f'Отзыв от {self.user} на «{self.bouquet}»'


# ─── Корзина ──────────────────────────────────────────────────────────────────

class Cart(models.Model):
    user       = models.OneToOneField(User, on_delete=models.CASCADE,
                                      related_name='cart', verbose_name='Пользователь')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fa_carts'
        verbose_name = 'Корзина'
        verbose_name_plural = 'Корзины'

    def __str__(self):
        return f'Корзина {self.user.username}'

    def total_price(self):
        return sum(item.total_price() for item in self.items.all())

    def total_items(self):
        return sum(item.quantity for item in self.items.all())


class CartItem(models.Model):
    cart     = models.ForeignKey(Cart, on_delete=models.CASCADE,
                                  related_name='items', verbose_name='Корзина')
    bouquet  = models.ForeignKey(Bouquet, on_delete=models.CASCADE, verbose_name='Букет')
    quantity = models.PositiveIntegerField(default=1, verbose_name='Количество')

    class Meta:
        db_table = 'fa_cart_items'
        verbose_name = 'Товар в корзине'
        verbose_name_plural = 'Товары в корзине'
        unique_together = ('cart', 'bouquet')

    def total_price(self):
        return self.bouquet.price * self.quantity


# ─── Заказы ───────────────────────────────────────────────────────────────────

class OrderStatus(models.TextChoices):
    PENDING    = 'pending',    'Ожидает оплаты'
    PAID       = 'paid',       'Оплачен'
    PROCESSING = 'processing', 'В обработке'
    DELIVERING = 'delivering', 'Доставляется'
    DELIVERED  = 'delivered',  'Доставлен'
    CANCELLED  = 'cancelled',  'Отменён'


class Order(models.Model):
    user             = models.ForeignKey(User, on_delete=models.PROTECT,
                                          related_name='orders', verbose_name='Пользователь')
    status           = models.CharField(max_length=20, choices=OrderStatus.choices,
                                         default=OrderStatus.PENDING, verbose_name='Статус')
    total_price      = models.DecimalField(max_digits=10, decimal_places=2,
                                            verbose_name='Итого (руб.)')
    delivery_address = models.TextField(verbose_name='Адрес доставки')
    recipient_name   = models.CharField(max_length=200, verbose_name='Получатель')
    recipient_phone  = models.CharField(max_length=20, verbose_name='Телефон получателя')
    comment          = models.TextField(blank=True, verbose_name='Комментарий')
    created_at       = models.DateTimeField(auto_now_add=True, verbose_name='Дата заказа')
    paid_at          = models.DateTimeField(null=True, blank=True, verbose_name='Дата оплаты')

    class Meta:
        db_table = 'fa_orders'
        verbose_name = 'Заказ'
        verbose_name_plural = 'Заказы'

    def __str__(self):
        return f'Заказ #{self.pk} от {self.user}'


class OrderItem(models.Model):
    order    = models.ForeignKey(Order, on_delete=models.CASCADE,
                                  related_name='items', verbose_name='Заказ')
    bouquet  = models.ForeignKey(Bouquet, on_delete=models.PROTECT, verbose_name='Букет')
    quantity = models.PositiveIntegerField(verbose_name='Количество')
    price    = models.DecimalField(max_digits=10, decimal_places=2,
                                    verbose_name='Цена на момент заказа')

    class Meta:
        db_table = 'fa_order_items'
        verbose_name = 'Позиция заказа'
        verbose_name_plural = 'Позиции заказа'

    def total_price(self):
        return self.price * self.quantity


# ─── Доставки ─────────────────────────────────────────────────────────────────

class DeliveryStatus(models.TextChoices):
    PENDING     = 'pending',     'Ожидает курьера'
    IN_PROGRESS = 'in_progress', 'В пути'
    COMPLETED   = 'completed',   'Завершена'


class Delivery(models.Model):
    order        = models.OneToOneField(Order, on_delete=models.CASCADE,
                                         related_name='delivery', verbose_name='Заказ')
    courier      = models.ForeignKey(User, on_delete=models.SET_NULL,
                                      null=True, blank=True,
                                      related_name='deliveries', verbose_name='Курьер')
    status       = models.CharField(max_length=20, choices=DeliveryStatus.choices,
                                     default=DeliveryStatus.PENDING,
                                     verbose_name='Статус доставки')
    taken_at     = models.DateTimeField(null=True, blank=True, verbose_name='Время принятия')
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='Время завершения')
    notes        = models.TextField(blank=True, verbose_name='Заметки курьера')

    class Meta:
        db_table = 'fa_deliveries'
        verbose_name = 'Доставка'
        verbose_name_plural = 'Доставки'

    def __str__(self):
        return f'Доставка заказа #{self.order.pk}'


# ─── Статистика сайта ─────────────────────────────────────────────────────────

class SiteStats(models.Model):
    founded_year = models.PositiveIntegerField(default=2020, verbose_name='Год основания')
    about_text   = models.TextField(verbose_name='О нас', default='')

    class Meta:
        db_table = 'fa_site_stats'
        verbose_name = 'Статистика сайта'

    def __str__(self):
        return 'Статистика сайта'
