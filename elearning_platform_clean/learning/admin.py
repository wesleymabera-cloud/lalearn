from django.contrib import admin
from .models import Enrollment, LessonProgress


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ['user', 'course', 'enrolled_at', 'completed', 'progress_percentage']
    list_filter = ['completed', 'enrolled_at']
    search_fields = ['user__email', 'user__username', 'course__title']
    readonly_fields = ['enrolled_at', 'completed_at']


@admin.register(LessonProgress)
class LessonProgressAdmin(admin.ModelAdmin):
    list_display = ['enrollment', 'lesson', 'completed', 'time_spent', 'last_accessed']
    list_filter = ['completed']
    search_fields = ['enrollment__user__email', 'lesson__title']
    readonly_fields = ['started_at', 'completed_at', 'last_accessed']