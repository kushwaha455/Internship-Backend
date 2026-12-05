from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    MyPurchasedCoursesView,
    RequestEmailOTPView,
    StudentEnrollmentViewSet,
    VerifyEmailOTPView,
)


router = DefaultRouter()
router.register('enrollments', StudentEnrollmentViewSet, basename='student-enrollment')

urlpatterns = [
    path('email-otp/send/', RequestEmailOTPView.as_view(), name='send-enrollment-email-otp'),
    path('my-courses/', MyPurchasedCoursesView.as_view(), name='student-my-courses'),
    path('email-otp/verify/', VerifyEmailOTPView.as_view(), name='verify-enrollment-email-otp'),
    path('', include(router.urls)),
]
