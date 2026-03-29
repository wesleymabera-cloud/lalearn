from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.utils import timezone
from django.shortcuts import get_object_or_404

from courses.models import Course, Lesson
from .models import Enrollment, LessonProgress
from .serializers import EnrollmentSerializer, EnrollmentDetailSerializer, LessonProgressSerializer


class EnrollmentViewSet(viewsets.ModelViewSet):
    """ViewSet for course enrollments"""
    serializer_class = EnrollmentSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        return Enrollment.objects.filter(user=self.request.user)
    
    def get_serializer_class(self):
        if self.action == 'retrieve':
            return EnrollmentDetailSerializer
        return EnrollmentSerializer
    
    def perform_create(self, serializer):
        course_id = self.request.data.get('course_id')
        course = get_object_or_404(Course, id=course_id)
        serializer.save(user=self.request.user, course=course)
    
    @action(detail=True, methods=['post'])
    def complete_lesson(self, request, pk=None):
        """Mark a lesson as completed"""
        enrollment = self.get_object()
        lesson_id = request.data.get('lesson_id')
        
        if not lesson_id:
            return Response({'error': 'lesson_id is required'}, status=status.HTTP_400_BAD_REQUEST)
        
        lesson = get_object_or_404(Lesson, id=lesson_id, module__course=enrollment.course)
        
        progress, created = LessonProgress.objects.get_or_create(
            enrollment=enrollment,
            lesson=lesson
        )
        
        if not progress.completed:
            progress.completed = True
            progress.completed_at = timezone.now()
            progress.save()
        
        # Check if all lessons are completed
        from courses.models import Lesson
        total_lessons = Lesson.objects.filter(module__course=enrollment.course).count()
        completed_lessons = enrollment.lesson_progress.filter(completed=True).count()
        
        if total_lessons > 0 and completed_lessons >= total_lessons:
            enrollment.completed = True
            enrollment.completed_at = timezone.now()
            enrollment.save()
        
        return Response({
            'lesson_completed': True,
            'course_progress': enrollment.progress_percentage,
            'course_completed': enrollment.completed
        })
    
    @action(detail=True, methods=['post'])
    def update_progress(self, request, pk=None):
        """Update time spent on a lesson"""
        enrollment = self.get_object()
        lesson_id = request.data.get('lesson_id')
        time_spent = request.data.get('time_spent', 0)
        
        if not lesson_id:
            return Response({'error': 'lesson_id is required'}, status=status.HTTP_400_BAD_REQUEST)
        
        lesson = get_object_or_404(Lesson, id=lesson_id, module__course=enrollment.course)
        
        progress, created = LessonProgress.objects.get_or_create(
            enrollment=enrollment,
            lesson=lesson
        )
        
        progress.time_spent += int(time_spent)
        progress.save()
        
        return Response({'time_spent': progress.time_spent})


class LearningDashboardViewSet(viewsets.ViewSet):
    """ViewSet for learning dashboard data"""
    permission_classes = [IsAuthenticated]
    
    def list(self, request):
        """Get dashboard data for the current user"""
        user = request.user
        
        # Get enrollments with progress
        enrollments = Enrollment.objects.filter(user=user).select_related('course', 'course__instructor')
        
        # Calculate statistics
        total_courses = enrollments.count()
        completed_courses = enrollments.filter(completed=True).count()
        in_progress = enrollments.filter(completed=False).count()
        
        # Get recent activity
        recent_progress = LessonProgress.objects.filter(
            enrollment__user=user
        ).order_by('-last_accessed')[:5]
        
        # Get recommended courses (courses not enrolled)
        enrolled_course_ids = enrollments.values_list('course_id', flat=True)
        from courses.models import Course
        recommended_courses = Course.objects.filter(
            status='published'
        ).exclude(id__in=enrolled_course_ids).order_by('-created_at')[:3]
        
        return Response({
            'statistics': {
                'total_courses': total_courses,
                'completed_courses': completed_courses,
                'in_progress': in_progress,
            },
            'enrollments': EnrollmentSerializer(enrollments, many=True).data,
            'recent_activity': LessonProgressSerializer(recent_progress, many=True).data,
            'recommended_courses': [{'id': c.id, 'title': c.title, 'thumbnail': c.thumbnail.url if c.thumbnail else None} for c in recommended_courses]
        })