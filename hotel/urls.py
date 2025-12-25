from django.urls import path 
from hotel import views 

app_name = "hotel"

urlpatterns = [
    path("", views.index, name="index"),
    path("detail/<slug:slug>/", views.hotel_detail, name="detail"),
    path("detail/<slug:slug>/room-type/<slug:rt_slug>/", views.room_type_detail, name="room_type_detail"),
    path("selected_rooms/", views.selected_rooms, name="selected_rooms"),
    path("checkout_item/", views.checkout_item, name="checkout_item"), 
    path("checkout/<booking_id>/", views.checkout, name="checkout"),
    path("invoice/<booking_id>/", views.invoice, name="invoice"),
    path("update_room_status/", views.update_room_status, name="update_room_status"),
    
    # Payment API
    path('api/checkout-session/<booking_id>/', views.create_checkout_session, name='api_checkout_session'),
    path('success/<booking_id>/', views.payment_success, name='success'),
    path('failed/<booking_id>/', views.payment_failed, name='failed'),
    path("payment/vietqr/<booking_id>/initiate/", views.vietqr_initiate, name="vietqr_initiate"),
    path("payment/vietqr/<booking_id>/confirm/",  views.vietqr_confirm,  name="vietqr_confirm"),
    path("payment/vietqr/<booking_id>/initiate/", views.vietqr_initiate, name="vietqr_initiate"),
    path("payment/vietqr/<booking_id>/confirm/",  views.vietqr_confirm,  name="vietqr_confirm"),
    path("payment/paypal/<booking_id>/create/",  views.paypal_create_order,  name="paypal_create_order"),
    path("payment/paypal-zk/<booking_id>/create/", views.paypal_create_order_zk, name="paypal_create_order_zk"),
    path("payment/paypal/<booking_id>/capture/", views.paypal_capture_order, name="paypal_capture_order"), 
]