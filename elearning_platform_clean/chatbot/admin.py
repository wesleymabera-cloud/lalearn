from django.contrib import admin
from .models import ChatSession, ChatMessage, ChatbotKnowledge, LearningRecommendation


@admin.register(ChatSession)
class ChatSessionAdmin(admin.ModelAdmin):
    list_display = ['user', 'title', 'created_at', 'is_active']
    list_filter = ['is_active', 'created_at']
    search_fields = ['user__email', 'title']


@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    list_display = ['session', 'role', 'content_preview', 'created_at']
    list_filter = ['role', 'created_at']
    
    def content_preview(self, obj):
        return obj.content[:50] + '...' if len(obj.content) > 50 else obj.content


@admin.register(ChatbotKnowledge)
class ChatbotKnowledgeAdmin(admin.ModelAdmin):
    list_display = ['title', 'category', 'priority', 'is_active']
    list_filter = ['category', 'is_active']
    search_fields = ['title', 'content']
    list_editable = ['priority', 'is_active']


@admin.register(LearningRecommendation)
class LearningRecommendationAdmin(admin.ModelAdmin):
    list_display = ['user', 'recommendation_type', 'title', 'relevance_score', 'is_dismissed']
    list_filter = ['recommendation_type', 'is_dismissed']
    search_fields = ['user__email', 'title']