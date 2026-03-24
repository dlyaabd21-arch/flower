from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse, HttpResponseForbidden
from django.views.decorators.http import require_POST
from django.utils import timezone
from decimal import Decimal

from .models import (
    User, Bouquet, BouquetFlower, BouquetImage, FlowerType,
    Cart, CartItem, Order, OrderItem, Delivery, Review,
    SiteStats, OrderStatus, DeliveryStatus, Role,
)


# ═══════════════════════════════════════════════════════════════════
# Вспомогательные функции
# ═══════════════════════════════════════════════════════════════════

def get_current_user(request):
    """Возвращает текущего пользователя из сессии или None."""
    user_id = request.session.get('user_id')
    if user_id:
        try:
            return User.objects.get(pk=user_id, is_active=True)
        except User.DoesNotExist:
            pass
    return None


def admin_required(func):
    """Декоратор: только администратор."""
    def wrapper(request, *args, **kwargs):
        user = get_current_user(request)
        if not user or user.role != Role.ADMIN:
            return redirect('flowerapp:login')
        request.current_user = user
        return func(request, *args, **kwargs)
    wrapper.__name__ = func.__name__
    return wrapper


def courier_required(func):
    """Декоратор: только курьер."""
    def wrapper(request, *args, **kwargs):
        user = get_current_user(request)
        if not user or user.role != Role.COURIER:
            return redirect('flowerapp:login')
        request.current_user = user
        return func(request, *args, **kwargs)
    wrapper.__name__ = func.__name__
    return wrapper


def get_or_create_cart(user):
    cart, _ = Cart.objects.get_or_create(user=user)
    return cart


def cart_count(request):
    user = get_current_user(request)
    if user and user.role == Role.USER:
        try:
            return user.cart.total_items()
        except Cart.DoesNotExist:
            return 0
    return 0


def base_ctx(request):
    """Общий контекст для всех страниц."""
    return {
        'user': get_current_user(request),
        'cart_count': cart_count(request),
    }


# ═══════════════════════════════════════════════════════════════════
# Главная страница и каталог
# ═══════════════════════════════════════════════════════════════════

def index(request):
    user = get_current_user(request)
    bouquets = Bouquet.objects.filter(is_available=True).prefetch_related(
        'images', 'flowers__flower_type'
    )

    # ── Фильтрация ────────────────────────────────────────────────
    min_price  = request.GET.get('min_price')
    max_price  = request.GET.get('max_price')
    min_rating = request.GET.get('min_rating')
    flower_ids = request.GET.getlist('flower_type')
    can_deliver = request.GET.get('can_deliver')
    sort_by    = request.GET.get('sort', 'default')

    if min_price:
        bouquets = bouquets.filter(price__gte=Decimal(min_price))
    if max_price:
        bouquets = bouquets.filter(price__lte=Decimal(max_price))
    if min_rating:
        bouquets = bouquets.filter(rating__gte=float(min_rating))
    if flower_ids:
        bouquets = bouquets.filter(
            flowers__flower_type__id__in=flower_ids
        ).distinct()
    if can_deliver == '1':
        bouquets = bouquets.filter(can_deliver=True)
    elif can_deliver == '0':
        bouquets = bouquets.filter(can_deliver=False)

    sort_map = {
        'price_asc':  'price',
        'price_desc': '-price',
        'rating':     '-rating',
        'sales':      '-total_sales',
        'new':        '-created_at',
    }
    if sort_by in sort_map:
        bouquets = bouquets.order_by(sort_map[sort_by])

    flower_types = FlowerType.objects.all()
    ctx = base_ctx(request)
    ctx.update({
        'bouquets':     bouquets,
        'flower_types': flower_types,
        'current_sort': sort_by,
        'filters': {
            'min_price':  min_price  or '',
            'max_price':  max_price  or '',
            'min_rating': min_rating or '',
            'can_deliver': can_deliver or '',
        },
        'selected_flowers': flower_ids,
    })
    return render(request, 'flowerapp/index.html', ctx)


def about(request):
    stats, _ = SiteStats.objects.get_or_create(pk=1, defaults={
        'founded_year': 2020,
        'about_text': 'Каждый наш букет создаётся с любовью.',
    })
    stats.save()
    ctx = base_ctx(request)
    ctx.update({
        'stats':        stats,
        'total_users':  User.objects.filter(role=Role.USER).count(),
        'total_orders': Order.objects.filter(status=OrderStatus.DELIVERED).count(),
    })
    return render(request, 'flowerapp/about.html', ctx)


def bouquet_detail(request, pk):
    bouquet = get_object_or_404(Bouquet, pk=pk, is_available=True)
    reviews = bouquet.reviews.select_related('user').order_by('-created_at')
    user = get_current_user(request)
    ctx = base_ctx(request)
    ctx.update({
        'bouquet':       bouquet,
        'reviews':       reviews,
        'user_reviewed': reviews.filter(user=user).exists() if user else False,
    })
    return render(request, 'flowerapp/bouquet_detail.html', ctx)


# ═══════════════════════════════════════════════════════════════════
# Аутентификация
# ═══════════════════════════════════════════════════════════════════

def login_view(request):
    if get_current_user(request):
        return redirect('flowerapp:index')
    error = None
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        try:
            user = User.objects.get(username=username, is_active=True)
            if user.check_password(password):
                request.session['user_id'] = user.pk
                if user.role == Role.ADMIN:
                    return redirect('flowerapp:admin_dashboard')
                elif user.role == Role.COURIER:
                    return redirect('flowerapp:courier_dashboard')
                return redirect('flowerapp:index')
            error = 'Неверный пароль'
        except User.DoesNotExist:
            error = 'Пользователь не найден'
    return render(request, 'flowerapp/login.html', {'error': error})


def logout_view(request):
    request.session.flush()
    return redirect('flowerapp:index')


def register_view(request):
    if get_current_user(request):
        return redirect('flowerapp:index')
    error = None
    if request.method == 'POST':
        d = request.POST
        username  = d.get('username', '').strip()
        password  = d.get('password', '')
        password2 = d.get('password2', '')
        if password != password2:
            error = 'Пароли не совпадают'
        elif User.objects.filter(username=username).exists():
            error = 'Такой логин уже занят'
        else:
            u = User(
                username=username,
                first_name=d.get('first_name', '').strip(),
                last_name=d.get('last_name', '').strip(),
                phone=d.get('phone', '').strip(),
                email=d.get('email', '').strip(),
                role=Role.USER,
            )
            u.set_password(password)
            u.save()
            request.session['user_id'] = u.pk
            return redirect('flowerapp:index')
    return render(request, 'flowerapp/register.html', {'error': error})


# ═══════════════════════════════════════════════════════════════════
# Корзина
# ═══════════════════════════════════════════════════════════════════

def cart_view(request):
    user = get_current_user(request)
    if not user or user.role != Role.USER:
        return redirect('flowerapp:login')
    cart = get_or_create_cart(user)
    return render(request, 'flowerapp/cart.html', {
        'user': user, 'cart': cart, 'cart_count': cart.total_items()
    })


@require_POST
def add_to_cart(request, bouquet_id):
    user = get_current_user(request)
    if not user or user.role != Role.USER:
        return JsonResponse({'error': 'Необходима авторизация'}, status=403)
    bouquet = get_object_or_404(Bouquet, pk=bouquet_id, is_available=True)
    cart    = get_or_create_cart(user)
    item, created = CartItem.objects.get_or_create(cart=cart, bouquet=bouquet)
    if not created:
        item.quantity += 1
        item.save()
    return JsonResponse({'success': True, 'cart_count': cart.total_items()})


@require_POST
def remove_from_cart(request, item_id):
    user = get_current_user(request)
    if not user:
        return redirect('flowerapp:login')
    CartItem.objects.filter(pk=item_id, cart__user=user).delete()
    return redirect('flowerapp:cart')


@require_POST
def update_cart_item(request, item_id):
    user = get_current_user(request)
    if not user:
        return redirect('flowerapp:login')
    qty = int(request.POST.get('quantity', 1))
    if qty < 1:
        CartItem.objects.filter(pk=item_id, cart__user=user).delete()
    else:
        CartItem.objects.filter(pk=item_id, cart__user=user).update(quantity=qty)
    return redirect('flowerapp:cart')


# ═══════════════════════════════════════════════════════════════════
# Заказы
# ═══════════════════════════════════════════════════════════════════

def checkout(request):
    user = get_current_user(request)
    if not user or user.role != Role.USER:
        return redirect('flowerapp:login')
    cart = get_or_create_cart(user)
    if not cart.items.exists():
        return redirect('flowerapp:cart')

    if request.method == 'POST':
        order = Order.objects.create(
            user=user,
            total_price=cart.total_price(),
            delivery_address=request.POST.get('delivery_address', '').strip(),
            recipient_name=request.POST.get('recipient_name', '').strip(),
            recipient_phone=request.POST.get('recipient_phone', '').strip(),
            comment=request.POST.get('comment', '').strip(),
            status=OrderStatus.PENDING,
        )
        for item in cart.items.all():
            OrderItem.objects.create(
                order=order, bouquet=item.bouquet,
                quantity=item.quantity, price=item.bouquet.price,
            )
        Delivery.objects.create(order=order)
        cart.items.all().delete()
        return redirect('flowerapp:order_detail', pk=order.pk)

    ctx = base_ctx(request)
    ctx['cart'] = cart
    return render(request, 'flowerapp/checkout.html', ctx)


def order_detail(request, pk):
    user = get_current_user(request)
    if not user:
        return redirect('flowerapp:login')
    order = get_object_or_404(Order, pk=pk)
    if user.role == Role.USER and order.user != user:
        return HttpResponseForbidden()
    ctx = base_ctx(request)
    ctx['order'] = order
    return render(request, 'flowerapp/order_detail.html', ctx)


@require_POST
def pay_order(request, pk):
    user = get_current_user(request)
    if not user or user.role != Role.USER:
        return redirect('flowerapp:login')
    order = get_object_or_404(Order, pk=pk, user=user, status=OrderStatus.PENDING)
    order.status  = OrderStatus.PROCESSING
    order.paid_at = timezone.now()
    order.save()
    # Обновить счётчик продаж
    for item in order.items.all():
        Bouquet.objects.filter(pk=item.bouquet_id).update(
            total_sales=item.bouquet.total_sales + item.quantity
        )
    return redirect('flowerapp:order_detail', pk=order.pk)


def my_orders(request):
    user = get_current_user(request)
    if not user or user.role != Role.USER:
        return redirect('flowerapp:login')
    ctx = base_ctx(request)
    ctx['orders'] = user.orders.order_by('-created_at')
    return render(request, 'flowerapp/my_orders.html', ctx)


# ═══════════════════════════════════════════════════════════════════
# Отзывы
# ═══════════════════════════════════════════════════════════════════

@require_POST
def add_review(request, pk):
    user = get_current_user(request)
    if not user or user.role != Role.USER:
        return redirect('flowerapp:login')
    bouquet = get_object_or_404(Bouquet, pk=pk)
    Review.objects.update_or_create(
        bouquet=bouquet, user=user,
        defaults={
            'rating':  int(request.POST.get('rating', 5)),
            'comment': request.POST.get('comment', '').strip(),
        }
    )
    bouquet.update_rating()
    return redirect('flowerapp:bouquet_detail', pk=pk)


# ═══════════════════════════════════════════════════════════════════
# Курьер
# ═══════════════════════════════════════════════════════════════════

@courier_required
def courier_dashboard(request):
    user = request.current_user
    ctx = {
        'user': user,
        'available':    Delivery.objects.filter(
            status=DeliveryStatus.PENDING
        ).select_related('order__user').order_by('order__created_at'),
        'my_deliveries': Delivery.objects.filter(
            courier=user, status=DeliveryStatus.IN_PROGRESS
        ).select_related('order__user'),
        'history': Delivery.objects.filter(
            courier=user, status=DeliveryStatus.COMPLETED
        ).select_related('order__user').order_by('-completed_at')[:20],
    }
    return render(request, 'flowerapp/courier_dashboard.html', ctx)


@courier_required
@require_POST
def take_delivery(request, delivery_id):
    delivery = get_object_or_404(Delivery, pk=delivery_id, status=DeliveryStatus.PENDING)
    delivery.courier  = request.current_user
    delivery.status   = DeliveryStatus.IN_PROGRESS
    delivery.taken_at = timezone.now()
    delivery.save()
    delivery.order.status = OrderStatus.DELIVERING
    delivery.order.save()
    return redirect('flowerapp:courier_dashboard')


@courier_required
@require_POST
def complete_delivery(request, delivery_id):
    delivery = get_object_or_404(
        Delivery, pk=delivery_id, courier=request.current_user,
        status=DeliveryStatus.IN_PROGRESS
    )
    delivery.status       = DeliveryStatus.COMPLETED
    delivery.completed_at = timezone.now()
    delivery.notes        = request.POST.get('notes', '')
    delivery.save()
    delivery.order.status = OrderStatus.DELIVERED
    delivery.order.save()
    return redirect('flowerapp:courier_dashboard')


# ═══════════════════════════════════════════════════════════════════
# Администратор — общие
# ═══════════════════════════════════════════════════════════════════

@admin_required
def admin_dashboard(request):
    ctx = {
        'user':               request.current_user,
        'total_bouquets':     Bouquet.objects.count(),
        'total_orders':       Order.objects.count(),
        'pending_orders':     Order.objects.filter(status=OrderStatus.PROCESSING).count(),
        'total_deliveries':   Delivery.objects.count(),
        'pending_deliveries': Delivery.objects.filter(status=DeliveryStatus.PENDING).count(),
        'total_users':        User.objects.filter(role=Role.USER).count(),
    }
    return render(request, 'flowerapp/admin/dashboard.html', ctx)


# ── Букеты ────────────────────────────────────────────────────────

@admin_required
def admin_bouquets(request):
    ctx = {
        'user':     request.current_user,
        'bouquets': Bouquet.objects.prefetch_related('images').order_by('-created_at'),
    }
    return render(request, 'flowerapp/admin/bouquets.html', ctx)


@admin_required
def admin_bouquet_add(request):
    flower_types = FlowerType.objects.all()
    error = None
    if request.method == 'POST':
        try:
            b = Bouquet(
                name=request.POST['name'],
                description=request.POST['description'],
                short_description=request.POST.get('short_description', ''),
                price=Decimal(request.POST['price']),
                weight=float(request.POST['weight']),
                stem_length=float(request.POST['stem_length']),
                width=float(request.POST['width']),
                height=float(request.POST['height']),
                stock_quantity=int(request.POST.get('stock_quantity', 0)),
                can_deliver=bool(request.POST.get('can_deliver')),
            )
            b.save()
            for ft in flower_types:
                qty = request.POST.get(f'flower_{ft.pk}', '0')
                if qty and int(qty) > 0:
                    BouquetFlower.objects.create(bouquet=b, flower_type=ft, quantity=int(qty))
            for i, img in enumerate(request.FILES.getlist('images')):
                BouquetImage.objects.create(bouquet=b, image=img, is_main=(i == 0), order=i)
            return redirect('flowerapp:admin_bouquets')
        except Exception as e:
            error = str(e)
    return render(request, 'flowerapp/admin/bouquet_form.html', {
        'user': request.current_user, 'flower_types': flower_types,
        'error': error, 'action': 'Добавить',
    })


@admin_required
def admin_bouquet_edit(request, pk):
    bouquet      = get_object_or_404(Bouquet, pk=pk)
    flower_types = FlowerType.objects.all()
    error        = None
    if request.method == 'POST':
        try:
            bouquet.name              = request.POST['name']
            bouquet.description       = request.POST['description']
            bouquet.short_description = request.POST.get('short_description', '')
            bouquet.price             = Decimal(request.POST['price'])
            bouquet.weight            = float(request.POST['weight'])
            bouquet.stem_length       = float(request.POST['stem_length'])
            bouquet.width             = float(request.POST['width'])
            bouquet.height            = float(request.POST['height'])
            bouquet.stock_quantity    = int(request.POST.get('stock_quantity', 0))
            bouquet.can_deliver       = bool(request.POST.get('can_deliver'))
            bouquet.is_available      = bool(request.POST.get('is_available'))
            bouquet.save()
            BouquetFlower.objects.filter(bouquet=bouquet).delete()
            for ft in flower_types:
                qty = request.POST.get(f'flower_{ft.pk}', '0')
                if qty and int(qty) > 0:
                    BouquetFlower.objects.create(bouquet=bouquet, flower_type=ft, quantity=int(qty))
            for i, img in enumerate(request.FILES.getlist('images')):
                BouquetImage.objects.create(bouquet=bouquet, image=img, is_main=False, order=100 + i)
            return redirect('flowerapp:admin_bouquets')
        except Exception as e:
            error = str(e)

    flower_quantities = {bf.flower_type_id: bf.quantity for bf in bouquet.flowers.all()}
    return render(request, 'flowerapp/admin/bouquet_form.html', {
        'user': request.current_user, 'bouquet': bouquet,
        'flower_types': flower_types, 'flower_quantities': flower_quantities,
        'error': error, 'action': 'Сохранить',
    })


@admin_required
@require_POST
def admin_bouquet_delete(request, pk):
    get_object_or_404(Bouquet, pk=pk).delete()
    return redirect('flowerapp:admin_bouquets')


# ── Заказы ────────────────────────────────────────────────────────

@admin_required
def admin_orders(request):
    orders = Order.objects.select_related('user').order_by('-created_at')
    status_filter = request.GET.get('status')
    if status_filter:
        orders = orders.filter(status=status_filter)
    return render(request, 'flowerapp/admin/orders.html', {
        'user': request.current_user, 'orders': orders,
        'statuses': OrderStatus.choices, 'current_status': status_filter,
    })


@admin_required
def admin_order_detail(request, pk):
    order = get_object_or_404(Order, pk=pk)
    if request.method == 'POST':
        new_status = request.POST.get('status')
        if new_status in dict(OrderStatus.choices):
            order.status = new_status
            order.save()
    return render(request, 'flowerapp/admin/order_detail.html', {
        'user': request.current_user, 'order': order, 'statuses': OrderStatus.choices,
    })


# ── Доставки ──────────────────────────────────────────────────────

@admin_required
def admin_deliveries(request):
    deliveries = Delivery.objects.select_related(
        'order__user', 'courier'
    ).order_by('-order__created_at')
    return render(request, 'flowerapp/admin/deliveries.html', {
        'user': request.current_user, 'deliveries': deliveries,
        'statuses': DeliveryStatus.choices,
    })


@admin_required
def admin_delivery_edit(request, pk):
    delivery = get_object_or_404(Delivery, pk=pk)
    couriers = User.objects.filter(role=Role.COURIER, is_active=True)
    if request.method == 'POST':
        new_status = request.POST.get('status')
        if new_status in dict(DeliveryStatus.choices):
            delivery.status = new_status
        courier_id = request.POST.get('courier')
        if courier_id:
            try:
                delivery.courier = User.objects.get(pk=courier_id, role=Role.COURIER)
            except User.DoesNotExist:
                pass
        else:
            delivery.courier = None
        delivery.notes = request.POST.get('notes', delivery.notes)
        delivery.save()
        return redirect('flowerapp:admin_deliveries')
    return render(request, 'flowerapp/admin/delivery_form.html', {
        'user': request.current_user, 'delivery': delivery,
        'couriers': couriers, 'statuses': DeliveryStatus.choices,
    })


# ── Пользователи ──────────────────────────────────────────────────

@admin_required
def admin_users(request):
    return render(request, 'flowerapp/admin/users.html', {
        'user': request.current_user,
        'users': User.objects.order_by('role', 'last_name'),
        'roles': Role.choices,
    })


@admin_required
def admin_user_add(request):
    error = None
    if request.method == 'POST':
        try:
            u = User(
                username=request.POST['username'],
                first_name=request.POST['first_name'],
                last_name=request.POST['last_name'],
                patronymic=request.POST.get('patronymic', ''),
                phone=request.POST.get('phone', ''),
                email=request.POST.get('email', ''),
                role=request.POST.get('role', Role.USER),
            )
            u.set_password(request.POST['password'])
            u.save()
            return redirect('flowerapp:admin_users')
        except Exception as e:
            error = str(e)
    return render(request, 'flowerapp/admin/user_form.html', {
        'user': request.current_user, 'roles': Role.choices,
        'error': error, 'action': 'Добавить',
    })


@admin_required
def admin_user_edit(request, pk):
    target = get_object_or_404(User, pk=pk)
    error  = None
    if request.method == 'POST':
        try:
            target.first_name  = request.POST['first_name']
            target.last_name   = request.POST['last_name']
            target.patronymic  = request.POST.get('patronymic', '')
            target.phone       = request.POST.get('phone', '')
            target.email       = request.POST.get('email', '')
            target.role        = request.POST.get('role', target.role)
            target.is_active   = bool(request.POST.get('is_active'))
            new_pass = request.POST.get('password')
            if new_pass:
                target.set_password(new_pass)
            target.save()
            return redirect('flowerapp:admin_users')
        except Exception as e:
            error = str(e)
    return render(request, 'flowerapp/admin/user_form.html', {
        'user': request.current_user, 'target_user': target,
        'roles': Role.choices, 'error': error, 'action': 'Сохранить',
    })


# ═══════════════════════════════════════════════════════════════════
# Типы цветков
# ═══════════════════════════════════════════════════════════════════

@admin_required
def admin_flower_types(request):
    flower_types = FlowerType.objects.annotate_usage() if hasattr(FlowerType, 'annotate_usage') else FlowerType.objects.all()
    # Count how many bouquets use each type
    from django.db.models import Count
    flower_types = FlowerType.objects.annotate(
        usage_count=Count('bouquetflower')
    ).order_by('name')
    return render(request, 'flowerapp/admin/flower_types.html', {
        'user': request.current_user,
        'flower_types': flower_types,
    })


@admin_required
def admin_flower_type_add(request):
    error = None
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        description = request.POST.get('description', '').strip()
        if not name:
            error = 'Название обязательно'
        elif FlowerType.objects.filter(name__iexact=name).exists():
            error = f'Тип цветка "{name}" уже существует'
        else:
            FlowerType.objects.create(name=name, description=description)
            return redirect('flowerapp:admin_flower_types')
    return render(request, 'flowerapp/admin/flower_type_form.html', {
        'user': request.current_user,
        'error': error,
        'action': 'Добавить',
        'popular_names': ['Роза','Тюльпан','Хризантема','Ирис','Пион','Лилия','Гербера','Орхидея','Нарцисс','Гвоздика'],
    })


@admin_required
def admin_flower_type_edit(request, pk):
    flower_type = get_object_or_404(FlowerType, pk=pk)
    error = None
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        description = request.POST.get('description', '').strip()
        if not name:
            error = 'Название обязательно'
        elif FlowerType.objects.filter(name__iexact=name).exclude(pk=pk).exists():
            error = f'Тип цветка "{name}" уже существует'
        else:
            flower_type.name = name
            flower_type.description = description
            flower_type.save()
            return redirect('flowerapp:admin_flower_types')
    return render(request, 'flowerapp/admin/flower_type_form.html', {
        'user': request.current_user,
        'flower_type': flower_type,
        'error': error,
        'action': 'Сохранить',
    })


@admin_required
@require_POST
def admin_flower_type_delete(request, pk):
    flower_type = get_object_or_404(FlowerType, pk=pk)
    # Проверяем что тип не используется в букетах
    if flower_type.bouquetflower_set.exists():
        from django.contrib import messages
        # Просто удаляем привязки и сам тип
        flower_type.bouquetflower_set.all().delete()
    flower_type.delete()
    return redirect('flowerapp:admin_flower_types')
