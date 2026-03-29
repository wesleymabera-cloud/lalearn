from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import ChatSessionViewSet, ChatbotViewSet, RecommendationViewSet, generate_online_links

router = DefaultRouter()
router.register(r'sessions', ChatSessionViewSet, basename='chat-session')
router.register(r'chat', ChatbotViewSet, basename='chatbot')
router.register(r'recommendations', RecommendationViewSet, basename='recommendations')

urlpatterns = [
    path('', include(router.urls)),
    path('generate-links/', generate_online_links, name='generate-links'),
]