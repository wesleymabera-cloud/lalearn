from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from core.performance_views import learner_recommendations

urlpatterns = [
    # Custom admin panel (must come BEFORE Django's admin)
    path('admin/', include('core.admin_urls')),
    
    # Django built-in admin
    path('admin-django/', admin.site.urls),
    
    # API endpoints
    path('api/auth/', include('core.urls')),
    path('api/courses/', include('courses.urls')),
    path('api/learning/', include('learning.urls')),
    path('api/chatbot/', include('chatbot.urls')),
    
    # Frontend URLs
    path('', include('core.frontend_urls')),
    # Fallback explicit route for recommendations page
    path('recommendations/', learner_recommendations, name='learner_recommendations'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATICFILES_DIRS[0] if settings.STATICFILES_DIRS else settings.BASE_DIR / 'static')