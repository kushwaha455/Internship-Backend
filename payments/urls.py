from django.urls import path

from .views import CreatePaymentOrderView, StudentPaymentHistoryView


urlpatterns = [
    path('orders/', CreatePaymentOrderView.as_view(), name='create-payment-order'),
    path('history/', StudentPaymentHistoryView.as_view(), name='student-payment-history'),
]