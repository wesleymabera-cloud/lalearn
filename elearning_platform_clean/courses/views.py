from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from django.utils import timezone
from django.db.models import Q

from .models import (
    Course, Module, Lesson, Review, Quiz, Question, 
    QuizAttempt, QuestionAnswer
)
from .serializers import (
    CourseListSerializer, CourseDetailSerializer, 
    ModuleSerializer, LessonSerializer, ReviewSerializer,
    QuizSerializer, QuestionSerializer, QuizAttemptSerializer,
    QuizAttemptCreateSerializer
)
from learning.models import Enrollment


class CourseViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [AllowAny]

    def get_queryset(self):
        queryset = Course.objects.filter(status='published').select_related(
            'category', 'instructor'
        ).prefetch_related('modules', 'modules__lessons')

        # Search
        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search) |
                Q(description__icontains=search)
            )

        # Filter by category
        category = self.request.query_params.get('category')
        if category:
            queryset = queryset.filter(category__slug=category)

        # Filter by difficulty
        difficulty = self.request.query_params.get('difficulty')
        if difficulty:
            queryset = queryset.filter(difficulty=difficulty)

        # Filter by price
        is_free = self.request.query_params.get('is_free')
        if is_free:
            queryset = queryset.filter(is_free=is_free.lower() == 'true')

        return queryset

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return CourseDetailSerializer
        return CourseListSerializer

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def enroll(self, request, pk=None):
        course = self.get_object()
        enrollment, created = Enrollment.objects.get_or_create(
            user=request.user,
            course=course,
            defaults={'status': 'active'}
        )
        if not created:
            return Response({'message': 'Already enrolled'}, status=status.HTTP_200_OK)
        
        course.enrollment_count += 1
        course.save(update_fields=['enrollment_count'])
        
        return Response({
            'message': 'Successfully enrolled',
            'enrollment_id': enrollment.id
        }, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['get'], permission_classes=[IsAuthenticated])
    def check_enrollment(self, request, pk=None):
        course = self.get_object()
        is_enrolled = Enrollment.objects.filter(
            user=request.user, course=course
        ).exists()
        return Response({'is_enrolled': is_enrolled})


class InstructorCourseViewSet(viewsets.ModelViewSet):
    """CRUD operations for instructors and admins"""
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        if user.is_superuser or user.role == 'admin':
            return Course.objects.all()
        return Course.objects.filter(instructor=user)
    
    def get_serializer_class(self):
        if self.action in ['retrieve', 'list']:
            return CourseDetailSerializer
        return CourseListSerializer
    
    def perform_create(self, serializer):
        serializer.save(instructor=self.request.user)
    
    def perform_update(self, serializer):
        serializer.save()
    
    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def my_courses(self, request):
        """Get courses created by current user"""
        courses = self.get_queryset()
        serializer = self.get_serializer(courses, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def publish(self, request, pk=None):
        """Publish a course"""
        course = self.get_object()
        course.status = 'published'
        course.published_at = timezone.now()
        course.save()
        return Response({'message': 'Course published', 'status': course.status})
    
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def unpublish(self, request, pk=None):
        """Unpublish a course"""
        course = self.get_object()
        course.status = 'draft'
        course.save()
        return Response({'message': 'Course unpublished', 'status': course.status})


class ModuleViewSet(viewsets.ModelViewSet):
    """CRUD for modules"""
    serializer_class = ModuleSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Module.objects.filter(
            course_id=self.kwargs.get('course_pk')
        ).prefetch_related('lessons')
    
    def perform_create(self, serializer):
        course_id = self.kwargs.get('course_pk')
        course = Course.objects.get(id=course_id)
        
        # Check permission
        user = self.request.user
        if not (user.is_superuser or user.role == 'admin' or course.instructor == user):
            return Response({'error': 'Permission denied'}, status=status.HTTP_403_FORBIDDEN)
        
        serializer.save(course=course)


class LessonViewSet(viewsets.ModelViewSet):
    """CRUD for lessons"""
    serializer_class = LessonSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Lesson.objects.filter(
            module_id=self.kwargs.get('module_pk')
        )
    
    def perform_create(self, serializer):
        module_id = self.kwargs.get('module_pk')
        module = Module.objects.get(id=module_id)
        
        # Check permission
        user = self.request.user
        if not (user.is_superuser or user.role == 'admin' or module.course.instructor == user):
            return Response({'error': 'Permission denied'}, status=status.HTTP_403_FORBIDDEN)
        
        serializer.save(module=module)


class ReviewViewSet(viewsets.ModelViewSet):
    serializer_class = ReviewSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Review.objects.filter(course_id=self.kwargs.get('course_pk'))

    def perform_create(self, serializer):
        course = Course.objects.get(id=self.kwargs.get('course_pk'))
        serializer.save(user=self.request.user, course=course)


class QuizViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = QuizSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        lesson_pk = self.kwargs.get('lesson_pk')
        return Quiz.objects.filter(lesson_id=lesson_pk).prefetch_related('questions', 'questions__choices')

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def start_attempt(self, request, pk=None, lesson_pk=None):
        """Start a new quiz attempt"""
        quiz = self.get_object()
        
        # Check if user has already attempted
        existing_attempt = QuizAttempt.objects.filter(quiz=quiz, user=request.user).first()
        
        if existing_attempt and not existing_attempt.completed_at:
            return Response(
                {'message': 'You have an incomplete attempt in progress', 'attempt_id': existing_attempt.id},
                status=status.HTTP_200_OK
            )
        
        # Create new attempt
        attempt = QuizAttempt.objects.create(quiz=quiz, user=request.user)
        serializer = QuizAttemptCreateSerializer(attempt)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['get'], permission_classes=[IsAuthenticated])
    def user_attempts(self, request, pk=None, lesson_pk=None):
        """Get all attempts by the current user"""
        quiz = self.get_object()
        attempts = QuizAttempt.objects.filter(quiz=quiz, user=request.user)
        serializer = QuizAttemptSerializer(attempts, many=True)
        return Response(serializer.data)


class QuestionViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = QuestionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        quiz_pk = self.kwargs.get('quiz_pk')
        return Question.objects.filter(quiz_id=quiz_pk).prefetch_related('choices')


class QuizAttemptViewSet(viewsets.ModelViewSet):
    serializer_class = QuizAttemptSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return QuizAttempt.objects.filter(user=self.request.user)

    @action(detail=True, methods=['post'])
    def submit_answer(self, request, pk=None):
        """Submit an answer to a question"""
        attempt = self.get_object()
        question_id = request.data.get('question_id')
        selected_choice_id = request.data.get('selected_choice_id')
        answer_text = request.data.get('answer_text', '')

        try:
            question = Question.objects.get(id=question_id, quiz=attempt.quiz)
        except Question.DoesNotExist:
            return Response({'error': 'Question not found'}, status=status.HTTP_404_NOT_FOUND)

        # Create or update answer
        answer, created = QuestionAnswer.objects.update_or_create(
            quiz_attempt=attempt,
            question=question,
            defaults={'answer_text': answer_text}
        )

        # Handle choice selection
        if selected_choice_id:
            try:
                choice = question.choices.get(id=selected_choice_id)
                answer.selected_choice = choice
                answer.is_correct = choice.is_correct
                if choice.is_correct:
                    answer.points_awarded = question.points
            except:
                pass

        answer.save()
        return Response({'message': 'Answer recorded'}, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'])
    def complete(self, request, pk=None):
        """Complete a quiz attempt and calculate score"""
        attempt = self.get_object()
        
        if attempt.completed_at:
            return Response({'error': 'Quiz already completed'}, status=status.HTTP_400_BAD_REQUEST)

        # Calculate score
        answers = attempt.answers.all()
        total_points = 0
        for answer in answers:
            total_points += answer.points_awarded

        quiz = attempt.quiz
        attempt.completed_at = timezone.now()
        attempt.score = total_points
        attempt.percentage = round((total_points / quiz.total_points) * 100, 2)
        attempt.passed = attempt.percentage >= quiz.passing_score
        attempt.save()

        serializer = QuizAttemptSerializer(attempt)
        return Response(serializer.data)