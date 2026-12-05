from django.urls import path

from .views import CreatePaymentOrderView


urlpatterns = [
    path('orders/', CreatePaymentOrderView.as_view(), name='create-payment-order'),
]
