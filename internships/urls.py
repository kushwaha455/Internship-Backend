from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import InternshipCourseViewSet

router = DefaultRouter()
router.register(r'courses', InternshipCourseViewSet, basename='internship-courses')

urlpatterns = [
    path('', include(router.urls)),
]