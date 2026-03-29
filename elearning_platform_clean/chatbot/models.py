from django.db import models
from django.conf import settings


class ChatSession(models.Model):
    """Chat session for a user"""
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='chat_sessions'
    )
    title = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)
    
    class Meta:
        ordering = ['-updated_at']
    
    def __str__(self):
        return f"Chat - {self.user.email} - {self.created_at.strftime('%Y-%m-%d %H:%M')}"


class ChatMessage(models.Model):
    """Individual message in a chat session"""
    ROLE_CHOICES = [
        ('user', 'User'),
        ('assistant', 'Assistant'),
    ]
    
    session = models.ForeignKey(
        ChatSession,
        on_delete=models.CASCADE,
        related_name='messages'
    )
    role = models.CharField(max_length=10, choices=ROLE_CHOICES)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['created_at']
    
    def __str__(self):
        return f"{self.role}: {self.content[:50]}..."


class ChatbotKnowledge(models.Model):
    """Knowledge base for the chatbot"""
    CATEGORY_CHOICES = [
        ('general', 'General'),
        ('courses', 'Courses'),
        ('technical', 'Technical'),
        ('policies', 'Policies'),
        ('faq', 'FAQ'),
    ]
    
    title = models.CharField(max_length=255)
    content = models.TextField()
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES, default='general')
    keywords = models.JSONField(default=list, blank=True)
    priority = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-priority', 'title']
        verbose_name_plural = 'Chatbot Knowledge'
    
    def __str__(self):
        return self.title


class LearningRecommendation(models.Model):
    """AI-generated learning recommendations"""
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='recommendations'
    )
    recommendation_type = models.CharField(max_length=50, choices=[
        ('course', 'Course Recommendation'),
        ('skill', 'Skill Gap'),
        ('review', 'Review Material'),
        ('next_step', 'Next Step'),
    ])
    title = models.CharField(max_length=255)
    description = models.TextField()
    resource_url = models.URLField(blank=True)
    course_id = models.PositiveIntegerField(null=True, blank=True)
    relevance_score = models.FloatField(default=0.0)
    is_dismissed = models.BooleanField(default=False)
    external_resources = models.JSONField(default=list, blank=True, help_text="List of external learning resources with links")
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-relevance_score', '-created_at']
    
    def __str__(self):
        return f"{self.user.email} - {self.title}"