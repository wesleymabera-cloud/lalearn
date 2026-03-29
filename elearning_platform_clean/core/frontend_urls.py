from django.urls import path
from .frontend_views import (
    dashboard, course_list, course_detail, course_learn,
    login_page, register_page, enroll_course, complete_lesson,
    my_learning, chat, profile, logout_view
)
from .performance_views import learner_dashboard, course_performance, learning_analytics, learner_recommendations

urlpatterns = [
    path('', dashboard, name='home'),
    path('dashboard/', dashboard, name='dashboard'),
    path('performance/', learner_dashboard, name='learner_dashboard'),
    path('analytics/', learning_analytics, name='learning_analytics'),
    path('recommendations/', learner_recommendations, name='learner_recommendations'),
    path('courses/', course_list, name='course_list'),
    path('courses/<int:course_id>/', course_detail, name='course_detail'),
    path('courses/<int:course_id>/enroll/', enroll_course, name='enroll_course'),
    path('courses/<int:course_id>/performance/', course_performance, name='course_performance'),
    path('learn/<int:course_id>/', course_learn, name='learn_course'),
    path('learn/<int:course_id>/complete/<int:lesson_id>/', complete_lesson, name='complete_lesson'),
    path('my-learning/', my_learning, name='my_learning'),
    path('chat/', chat, name='chat'),
    path('profile/', profile, name='profile'),
    path('login/', login_page, name='login'),
    path('register/', register_page, name='register'),
    path('logout/', logout_view, name='logout'),
]