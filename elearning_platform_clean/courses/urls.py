from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    CourseViewSet, InstructorCourseViewSet, ModuleViewSet, LessonViewSet, ReviewViewSet,
    QuizViewSet, QuestionViewSet, QuizAttemptViewSet
)

# Public router for published courses
public_router = DefaultRouter()
public_router.register('', CourseViewSet, basename='course')

# Instructor/Admin router for course management
instructor_router = DefaultRouter()
instructor_router.register('manage', InstructorCourseViewSet, basename='instructor-course')

# Quiz attempt router
quiz_router = DefaultRouter()
quiz_router.register('quiz-attempts', QuizAttemptViewSet, basename='quiz-attempt')

urlpatterns = [
    path('', include(public_router.urls)),
    path('', include(instructor_router.urls)),
    path('', include(quiz_router.urls)),
    path('<int:course_pk>/modules/', ModuleViewSet.as_view({'get': 'list', 'post': 'create'}), name='course-modules'),
    path('<int:course_pk>/modules/<int:module_pk>/', ModuleViewSet.as_view({'get': 'retrieve', 'put': 'update', 'patch': 'partial_update', 'delete': 'destroy'}), name='module-detail'),
    path('<int:course_pk>/modules/<int:module_pk>/lessons/', LessonViewSet.as_view({'get': 'list', 'post': 'create'}), name='module-lessons'),
    path('<int:course_pk>/modules/<int:module_pk>/lessons/<int:pk>/', LessonViewSet.as_view({'get': 'retrieve', 'put': 'update', 'patch': 'partial_update', 'delete': 'destroy'}), name='lesson-detail'),
    path('<int:course_pk>/reviews/', ReviewViewSet.as_view({'get': 'list', 'post': 'create'}), name='course-reviews'),
    path('<int:course_pk>/lessons/<int:lesson_pk>/quizzes/', QuizViewSet.as_view({'get': 'list'}), name='lesson-quizzes'),
    path('<int:course_pk>/lessons/<int:lesson_pk>/quizzes/<int:pk>/', QuizViewSet.as_view({'get': 'retrieve'}), name='quiz-detail'),
    path('<int:course_pk>/lessons/<int:lesson_pk>/quizzes/<int:pk>/start/', QuizViewSet.as_view({'post': 'start_attempt'}), name='quiz-start'),
    path('<int:course_pk>/lessons/<int:lesson_pk>/quizzes/<int:pk>/attempts/', QuizViewSet.as_view({'get': 'user_attempts'}), name='quiz-attempts'),
    path('<int:course_pk>/lessons/<int:lesson_pk>/quizzes/<int:quiz_pk>/questions/', QuestionViewSet.as_view({'get': 'list'}), name='quiz-questions'),
]