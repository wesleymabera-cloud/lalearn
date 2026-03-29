from rest_framework import serializers
from .models import Enrollment, LessonProgress


class LessonProgressSerializer(serializers.ModelSerializer):
    lesson_title = serializers.CharField(source='lesson.title', read_only=True)
    lesson_id = serializers.CharField(source='lesson.id', read_only=True)
    
    class Meta:
        model = LessonProgress
        fields = ['id', 'lesson_id', 'lesson_title', 'started_at', 'completed', 'completed_at', 'time_spent', 'last_accessed']


class EnrollmentSerializer(serializers.ModelSerializer):
    course_title = serializers.CharField(source='course.title', read_only=True)
    course_id = serializers.IntegerField(source='course.id', read_only=True)
    course_thumbnail = serializers.ImageField(source='course.thumbnail', read_only=True)
    instructor_name = serializers.CharField(source='course.instructor.get_full_name', read_only=True)
    progress = serializers.FloatField(source='progress_percentage', read_only=True)
    total_lessons = serializers.SerializerMethodField()
    completed_lessons = serializers.SerializerMethodField()
    
    class Meta:
        model = Enrollment
        fields = ['id', 'course_id', 'course_title', 'course_thumbnail', 'instructor_name', 
                  'enrolled_at', 'completed', 'completed_at', 'progress', 'total_lessons', 'completed_lessons']
    
    def get_total_lessons(self, obj):
        from courses.models import Lesson
        return Lesson.objects.filter(module__course=obj.course).count()
    
    def get_completed_lessons(self, obj):
        return obj.lesson_progress.filter(completed=True).count()


class EnrollmentDetailSerializer(EnrollmentSerializer):
    lesson_progress = LessonProgressSerializer(many=True, read_only=True)
    
    class Meta(EnrollmentSerializer.Meta):
        fields = EnrollmentSerializer.Meta.fields + ['lesson_progress']