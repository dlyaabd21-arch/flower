from django.urls import path
from . import views

app_name = 'flowerapp'

urlpatterns = [
    # ── Каталог / главная ────────────────────────────────────────
    path('',                         views.index,          name='index'),
    path('about/',                   views.about,          name='about'),
    path('bouquet/<int:pk>/',        views.bouquet_detail, name='bouquet_detail'),

    # ── Аутентификация ───────────────────────────────────────────
    path('login/',    views.login_view,    name='login'),
    path('logout/',   views.logout_view,   name='logout'),
    path('register/', views.register_view, name='register'),

    # ── Корзина ──────────────────────────────────────────────────
    path('cart/',                          views.cart_view,        name='cart'),
    path('cart/add/<int:bouquet_id>/',     views.add_to_cart,      name='add_to_cart'),
    path('cart/remove/<int:item_id>/',     views.remove_from_cart, name='remove_from_cart'),
    path('cart/update/<int:item_id>/',     views.update_cart_item, name='update_cart_item'),

    # ── Заказы ───────────────────────────────────────────────────
    path('checkout/',              views.checkout,     name='checkout'),
    path('orders/',                views.my_orders,    name='my_orders'),
    path('order/<int:pk>/',        views.order_detail, name='order_detail'),
    path('order/<int:pk>/pay/',    views.pay_order,    name='pay_order'),

    # ── Отзывы ───────────────────────────────────────────────────
    path('bouquet/<int:pk>/review/', views.add_review, name='add_review'),

    # ── Курьер ───────────────────────────────────────────────────
    path('courier/',                               views.courier_dashboard, name='courier_dashboard'),
    path('courier/take/<int:delivery_id>/',        views.take_delivery,     name='take_delivery'),
    path('courier/complete/<int:delivery_id>/',    views.complete_delivery,  name='complete_delivery'),

    # ── Администратор ─────────────────────────────────────────────
    path('admin-panel/',                              views.admin_dashboard,      name='admin_dashboard'),
    path('admin-panel/bouquets/',                     views.admin_bouquets,       name='admin_bouquets'),
    path('admin-panel/bouquets/add/',                 views.admin_bouquet_add,    name='admin_bouquet_add'),
    path('admin-panel/bouquets/<int:pk>/edit/',       views.admin_bouquet_edit,   name='admin_bouquet_edit'),
    path('admin-panel/bouquets/<int:pk>/delete/',     views.admin_bouquet_delete, name='admin_bouquet_delete'),
    path('admin-panel/orders/',                       views.admin_orders,         name='admin_orders'),
    path('admin-panel/orders/<int:pk>/',              views.admin_order_detail,   name='admin_order_detail'),
    path('admin-panel/deliveries/',                   views.admin_deliveries,     name='admin_deliveries'),
    path('admin-panel/deliveries/<int:pk>/edit/',     views.admin_delivery_edit,  name='admin_delivery_edit'),
    path('admin-panel/users/',                        views.admin_users,          name='admin_users'),
    path('admin-panel/users/add/',                    views.admin_user_add,       name='admin_user_add'),
    path('admin-panel/users/<int:pk>/edit/',          views.admin_user_edit,      name='admin_user_edit'),

    # ── Типы цветков ──────────────────────────────────────────────
    path('admin-panel/flower-types/',                  views.admin_flower_types,       name='admin_flower_types'),
    path('admin-panel/flower-types/add/',              views.admin_flower_type_add,    name='admin_flower_type_add'),
    path('admin-panel/flower-types/<int:pk>/edit/',    views.admin_flower_type_edit,   name='admin_flower_type_edit'),
    path('admin-panel/flower-types/<int:pk>/delete/',  views.admin_flower_type_delete, name='admin_flower_type_delete'),
]
