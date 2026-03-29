from rest_framework import serializers
from .models import (
    Course, Module, Lesson, Review, Quiz, Question, 
    QuestionChoice, QuizAttempt, QuestionAnswer
)


class LessonSerializer(serializers.ModelSerializer):
    class Meta:
        model = Lesson
        fields = [
            'id', 'title', 'description', 'content', 'video_url',
            'pdf_material', 'order', 'duration_minutes', 'is_preview', 'created_at'
        ]


class ModuleSerializer(serializers.ModelSerializer):
    lessons = LessonSerializer(many=True, read_only=True)
    lesson_count = serializers.SerializerMethodField()

    class Meta:
        model = Module
        fields = ['id', 'title', 'description', 'order', 'lesson_count', 'lessons']

    def get_lesson_count(self, obj):
        return obj.lessons.count()


class CourseListSerializer(serializers.ModelSerializer):
    instructor_name = serializers.CharField(source='instructor.full_name', default='')
    category_name = serializers.CharField(source='category.name', default='')
    total_lessons = serializers.ReadOnlyField()
    total_modules = serializers.ReadOnlyField()

    class Meta:
        model = Course
        fields = [
            'id', 'title', 'slug', 'short_description', 'thumbnail',
            'instructor_name', 'category_name', 'difficulty',
            'duration_hours', 'is_free', 'price', 'enrollment_count',
            'rating_avg', 'rating_count', 'total_lessons', 'total_modules',
            'created_at', 'published_at'
        ]


class CourseDetailSerializer(serializers.ModelSerializer):
    modules = ModuleSerializer(many=True, read_only=True)
    instructor_name = serializers.CharField(source='instructor.full_name', default='')
    category_name = serializers.CharField(source='category.name', default='')
    total_lessons = serializers.ReadOnlyField()
    total_modules = serializers.ReadOnlyField()

    class Meta:
        model = Course
        fields = [
            'id', 'title', 'slug', 'description', 'short_description',
            'thumbnail', 'instructor_name', 'category_name', 'difficulty',
            'duration_hours', 'is_free', 'price', 'certificate_enabled',
            'enrollment_count', 'rating_avg', 'rating_count',
            'total_lessons', 'total_modules', 'modules', 'tags',
            'created_at', 'published_at'
        ]


class ReviewSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = Review
        fields = ['id', 'user', 'username', 'rating', 'comment', 'created_at', 'updated_at']
        read_only_fields = ['user']


class QuestionChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = QuestionChoice
        fields = ['id', 'choice_text', 'order']


class QuestionSerializer(serializers.ModelSerializer):
    choices = QuestionChoiceSerializer(many=True, read_only=True)

    class Meta:
        model = Question
        fields = [
            'id', 'question_type', 'question_text', 'instructions',
            'points', 'order', 'image_url', 'explanation', 'choices'
        ]


class QuizSerializer(serializers.ModelSerializer):
    questions = QuestionSerializer(many=True, read_only=True)
    question_count = serializers.ReadOnlyField()

    class Meta:
        model = Quiz
        fields = [
            'id', 'title', 'description', 'difficulty', 'passing_score',
            'total_points', 'time_limit_minutes', 'is_graded', 'order',
            'question_count', 'questions', 'created_at'
        ]


class QuestionAnswerSerializer(serializers.ModelSerializer):
    class Meta:
        model = QuestionAnswer
        fields = ['id', 'question', 'answer_text', 'selected_choice', 'points_awarded', 'is_correct']


class QuizAttemptSerializer(serializers.ModelSerializer):
    answers = QuestionAnswerSerializer(many=True, read_only=True)
    time_spent_minutes = serializers.ReadOnlyField()

    class Meta:
        model = QuizAttempt
        fields = [
            'id', 'quiz', 'user', 'started_at', 'completed_at',
            'score', 'percentage', 'passed', 'time_spent_minutes', 'answers'
        ]
        read_only_fields = ['user', 'started_at']


class QuizAttemptCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = QuizAttempt
        fields = ['id', 'quiz', 'started_at']
        read_only_fields = ['started_at']