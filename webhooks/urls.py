from django.urls import path

from .views import CashfreeWebhookView


urlpatterns = [
    path('cashfree/', CashfreeWebhookView.as_view(), name='cashfree-webhook'),
]
