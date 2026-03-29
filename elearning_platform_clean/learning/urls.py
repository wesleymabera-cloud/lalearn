from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import EnrollmentViewSet, LearningDashboardViewSet

router = DefaultRouter()
router.register(r'enrollments', EnrollmentViewSet, basename='enrollment')
router.register(r'dashboard', LearningDashboardViewSet, basename='dashboard')

urlpatterns = [
    path('', include(router.urls)),
]