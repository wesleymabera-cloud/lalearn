from django.contrib import admin
from .models import (
    Course, Module, Lesson, Review, Quiz, Question, 
    QuestionChoice, QuizAttempt, QuestionAnswer
)


class LessonInline(admin.TabularInline):
    model = Lesson
    extra = 1


class ModuleInline(admin.TabularInline):
    model = Module
    extra = 1


class QuestionChoiceInline(admin.TabularInline):
    model = QuestionChoice
    extra = 1


class QuestionInline(admin.TabularInline):
    model = Question
    extra = 1


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ['title', 'category', 'difficulty', 'status', 'is_free', 'enrollment_count', 'created_at']
    list_filter = ['status', 'difficulty', 'is_free', 'category']
    search_fields = ['title', 'description']
    prepopulated_fields = {'slug': ('title',)}
    inlines = [ModuleInline]
    date_hierarchy = 'created_at'


@admin.register(Module)
class ModuleAdmin(admin.ModelAdmin):
    list_display = ['title', 'course', 'order']
    list_filter = ['course']
    ordering = ['course', 'order']
    inlines = [LessonInline]


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = ['title', 'module', 'order', 'duration_minutes', 'is_preview']
    list_filter = ['module__course', 'is_preview']
    ordering = ['module', 'order']


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ['user', 'course', 'rating', 'created_at']
    list_filter = ['rating', 'created_at']
    search_fields = ['user__username', 'course__title', 'comment']


@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    list_display = ['title', 'lesson', 'difficulty', 'passing_score', 'question_count', 'created_at']
    list_filter = ['difficulty', 'is_graded', 'created_at']
    search_fields = ['title', 'description']
    ordering = ['lesson', 'order']
    inlines = [QuestionInline]


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ['question_text', 'quiz', 'question_type', 'points', 'order']
    list_filter = ['question_type', 'quiz__lesson__module__course']
    search_fields = ['question_text']
    ordering = ['quiz', 'order']
    inlines = [QuestionChoiceInline]


@admin.register(QuestionChoice)
class QuestionChoiceAdmin(admin.ModelAdmin):
    list_display = ['choice_text', 'question', 'is_correct', 'order']
    list_filter = ['is_correct']
    search_fields = ['choice_text']
    ordering = ['question', 'order']


@admin.register(QuizAttempt)
class QuizAttemptAdmin(admin.ModelAdmin):
    list_display = ['user', 'quiz', 'score', 'percentage', 'passed', 'started_at']
    list_filter = ['passed', 'started_at', 'quiz']
    search_fields = ['user__username', 'quiz__title']
    readonly_fields = ['started_at', 'completed_at', 'score', 'percentage', 'passed']


@admin.register(QuestionAnswer)
class QuestionAnswerAdmin(admin.ModelAdmin):
    list_display = ['quiz_attempt', 'question', 'is_correct', 'points_awarded']
    list_filter = ['is_correct']
    search_fields = ['quiz_attempt__user__username']
    readonly_fields = ['quiz_attempt', 'question']