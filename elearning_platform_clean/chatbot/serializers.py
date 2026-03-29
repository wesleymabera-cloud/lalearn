from rest_framework import serializers
from .models import ChatSession, ChatMessage, ChatbotKnowledge, LearningRecommendation


class ChatMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChatMessage
        fields = ['id', 'role', 'content', 'created_at']
        read_only_fields = ['id', 'created_at']


class ChatSessionSerializer(serializers.ModelSerializer):
    messages = ChatMessageSerializer(many=True, read_only=True)
    message_count = serializers.SerializerMethodField()
    
    class Meta:
        model = ChatSession
        fields = ['id', 'title', 'created_at', 'updated_at', 'is_active', 'messages', 'message_count']
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_message_count(self, obj):
        return obj.messages.count()


class ChatRequestSerializer(serializers.Serializer):
    message = serializers.CharField(max_length=2000)
    session_id = serializers.IntegerField(required=False, allow_null=True)


class ChatResponseSerializer(serializers.Serializer):
    response = serializers.CharField()
    session_id = serializers.IntegerField()
    recommendations = serializers.ListField(required=False)
    habit_notification = serializers.CharField(required=False, allow_blank=True)


class ChatbotKnowledgeSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChatbotKnowledge
        fields = ['id', 'title', 'content', 'category', 'keywords', 'priority', 'is_active']


class LearningRecommendationSerializer(serializers.ModelSerializer):
    class Meta:
        model = LearningRecommendation
        fields = ['id', 'recommendation_type', 'title', 'description', 'resource_url', 
                  'course_id', 'relevance_score', 'is_dismissed', 'external_resources', 'created_at']