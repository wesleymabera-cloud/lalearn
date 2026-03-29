from django.urls import path
from .admin_views import (
    admin_login_page, admin_dashboard, manage_courses, edit_course, delete_course,
    add_course,
    manage_users, edit_user, toggle_user_status,
    manage_enrollments, remove_enrollment, add_enrollment, edit_enrollment,
    course_analytics, user_analytics, activity_log
)

urlpatterns = [
    path('login/', admin_login_page, name='admin_login'),
    path('', admin_dashboard, name='admin_dashboard'),
    path('courses/', manage_courses, name='manage_courses'),
    path('courses/add/', add_course, name='add_course'),
    path('courses/<int:course_id>/edit/', edit_course, name='edit_course'),
    path('courses/<int:course_id>/delete/', delete_course, name='delete_course'),
    path('users/', manage_users, name='manage_users'),
    path('users/<int:user_id>/edit/', edit_user, name='edit_user'),
    path('users/<int:user_id>/toggle/', toggle_user_status, name='toggle_user_status'),
    path('enrollments/', manage_enrollments, name='manage_enrollments'),
    path('enrollments/add/', add_enrollment, name='add_enrollment'),
    path('enrollments/<int:enrollment_id>/edit/', edit_enrollment, name='edit_enrollment'),
    path('enrollments/<int:enrollment_id>/remove/', remove_enrollment, name='remove_enrollment'),
    path('analytics/courses/', course_analytics, name='course_analytics'),
    path('analytics/users/', user_analytics, name='user_analytics'),
    path('activity-log/', activity_log, name='activity_log'),
]
