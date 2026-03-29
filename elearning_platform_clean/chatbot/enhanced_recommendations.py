"""
Enhanced AI-powered recommendation engine
Uses collaborative filtering, content-based filtering, and learning analytics
"""

from django.db.models import Count, Avg, Sum, Q
from django.utils import timezone
from datetime import timedelta
from courses.models import Course, Quiz
from learning.models import Enrollment, LessonProgress
from core.models import User
import math


def calculate_user_profile(user):
    """
    Calculate a comprehensive user profile based on learning behavior.
    
    Returns:
        dict: User profile with learning metrics
    """
    enrollments = Enrollment.objects.filter(user=user).select_related('course')
    
    profile = {
        'user_id': user.id,
        'total_courses': enrollments.count(),
        'completed_courses': enrollments.filter(completed=True).count(),
        'categories_interested': [],
        'difficulty_level': 'beginner',
        'avg_completion_rate': 0,
        'learning_pace': 'moderate',
        'preferred_course_type': 'general',
        'preferred_study_time': 'n/a',
        'active_days_14d': 0,
        'avg_minutes_per_session_14d': 0,
    }
    
    if enrollments.exists():
        # Interests: categories from all enrollments (completed or in-progress)
        categories = (
            enrollments
            .exclude(course__category__name__isnull=True)
            .values_list('course__category__name', flat=True)
            .distinct()
        )
        profile['categories_interested'] = [c for c in categories if c][:8]
        
        # Calculate average completion rate
        total_progress = 0
        for enrollment in enrollments:
            lessons = LessonProgress.objects.filter(enrollment=enrollment).count()
            if lessons > 0:
                completed_lessons = LessonProgress.objects.filter(
                    enrollment=enrollment, completed=True
                ).count()
                total_progress += (completed_lessons / lessons) * 100
        
        if enrollments.count() > 0:
            profile['avg_completion_rate'] = total_progress / enrollments.count()
        
        # Determine difficulty level from completed courses (string difficulty)
        difficulty_levels = {'beginner': 0, 'intermediate': 1, 'advanced': 2}
        completed = enrollments.filter(completed=True)
        if completed.exists():
            max_level = 0
            for d in completed.values_list('course__difficulty', flat=True):
                max_level = max(max_level, difficulty_levels.get(d or 'beginner', 0))
            profile['difficulty_level'] = {0: 'beginner', 1: 'intermediate', 2: 'advanced'}.get(max_level, 'beginner')
        
        # Determine learning pace based on actual time spent (seconds)
        total_time_spent = LessonProgress.objects.filter(
            enrollment__in=enrollments
        ).aggregate(total=Sum('time_spent'))['total'] or 0

        avg_minutes_per_course = (total_time_spent / 60) / max(enrollments.count(), 1)
        if avg_minutes_per_course < 20:
            profile['learning_pace'] = 'fast'
        elif avg_minutes_per_course < 60:
            profile['learning_pace'] = 'moderate'
        else:
            profile['learning_pace'] = 'slow'

        # Preferred study time + habit stats (last 14 days)
        since = timezone.now() - timedelta(days=14)
        recent = LessonProgress.objects.filter(
            enrollment__in=enrollments,
            last_accessed__gte=since
        )
        if recent.exists():
            profile['active_days_14d'] = len({dt.date() for dt in recent.values_list('last_accessed', flat=True) if dt})
            total_time_14d = recent.aggregate(total=Sum('time_spent'))['total'] or 0
            profile['avg_minutes_per_session_14d'] = round((total_time_14d / max(recent.count(), 1)) / 60, 1)

            buckets = {'morning': 0, 'afternoon': 0, 'evening': 0, 'night': 0}
            for dt in recent.values_list('last_accessed', flat=True):
                if not dt:
                    continue
                hour = dt.hour
                if 5 <= hour < 12:
                    buckets['morning'] += 1
                elif 12 <= hour < 17:
                    buckets['afternoon'] += 1
                elif 17 <= hour < 22:
                    buckets['evening'] += 1
                else:
                    buckets['night'] += 1
            profile['preferred_study_time'] = max(buckets, key=buckets.get)
    
    return profile


def habit_based_suggestions(user):
    """
    Return actionable study suggestions derived from tracked habits (non-ML).
    """
    profile = calculate_user_profile(user)
    tips = []

    if profile.get('total_courses', 0) == 0:
        return ["Enroll in one course to start building a habit."]

    active_days = profile.get('active_days_14d', 0) or 0
    avg_min = profile.get('avg_minutes_per_session_14d', 0) or 0
    pref = profile.get('preferred_study_time', 'n/a')

    if active_days == 0:
        tips.append("Start with a 15-minute study block today (consistency first).")
    elif active_days < 4:
        tips.append("Increase consistency: aim for 4 study days/week (even 15 minutes).")
    else:
        tips.append("Maintain your consistency; add practice questions to improve retention.")

    if avg_min < 10 and active_days > 0:
        tips.append("Increase depth: try 15–25 minute sessions with a 2-minute recap at the end.")

    if pref and pref != 'n/a':
        tips.append(f"Use your best window ({pref}) for hard topics; use other times for review.")

    return tips[:5]


def collaborative_filtering_recommendations(user, limit=5):
    """
    Find similar users and recommend courses they've taken.
    
    Args:
        user: User object
        limit: Maximum recommendations
    
    Returns:
        list: Course objects
    """
    user_enrollment_ids = set(
        Enrollment.objects.filter(user=user).values_list('course_id', flat=True)
    )
    
    # Find users with similar learning paths
    similar_users = User.objects.filter(
        role='student'
    ).exclude(id=user.id).annotate(
        shared_courses=Count(
            'enrollments__course',
            filter=Q(enrollments__course_id__in=user_enrollment_ids)
        )
    ).filter(shared_courses__gt=0).order_by('-shared_courses')[:10]
    
    # Get courses taken by similar users but not by this user
    recommended_courses = Course.objects.filter(
        enrollments__user__in=similar_users,
        status='published'
    ).exclude(
        id__in=user_enrollment_ids
    ).annotate(
        user_count=Count('enrollments', filter=Q(enrollments__user__in=similar_users))
    ).order_by('-user_count')[:limit]
    
    return list(recommended_courses)


def content_based_recommendations(user, limit=5):
    """
    Recommend courses based on user's completed courses.
    
    Args:
        user: User object
        limit: Maximum recommendations
    
    Returns:
        list: Course objects
    """
    completed_courses = Enrollment.objects.filter(
        user=user, completed=True
    ).values_list('course', flat=True)
    
    if not completed_courses:
        # Return popular courses if no completed courses
        return list(
            Course.objects.filter(status='published').order_by('-enrollment_count')[:limit]
        )
    
    # Get categories and tags from completed courses
    completed_course_objs = Course.objects.filter(id__in=completed_courses)
    categories = completed_course_objs.values_list('category_id', flat=True).distinct()
    
    # Find similar courses
    recommended = Course.objects.filter(
        Q(category_id__in=categories) |
        Q(tags__overlap=completed_course_objs.values_list('tags', flat=True))
    ).filter(
        status='published'
    ).exclude(
        id__in=Enrollment.objects.filter(user=user).values_list('course_id', flat=True)
    ).order_by('-enrollment_count')[:limit]
    
    return list(recommended)


def performance_based_recommendations(user, limit=5):
    """
    Recommend courses based on user's quiz performance and learning metrics.
    
    Args:
        user: User object
        limit: Maximum recommendations
    
    Returns:
        list: Course objects
    """
    from courses.models import QuizAttempt
    
    # Get user's quiz performance
    avg_quiz_score = QuizAttempt.objects.filter(
        user=user,
        completed_at__isnull=False
    ).aggregate(avg=Avg('percentage'))['avg'] or 0
    
    # Get user's learning profile
    profile = calculate_user_profile(user)
    
    # Base query
    query = Q(status='published')
    
    # Exclude already enrolled courses
    enrolled_ids = Enrollment.objects.filter(user=user).values_list('course_id', flat=True)
    
    # Recommend based on performance
    if avg_quiz_score >= 80:
        # User is performing well, recommend advanced courses
        recommended = Course.objects.filter(query).exclude(
            id__in=enrolled_ids
        ).filter(
            difficulty='advanced'
        ).order_by('-rating_avg')[:limit]
    elif avg_quiz_score >= 60:
        # User doing okay, recommend intermediate courses
        recommended = Course.objects.filter(query).exclude(
            id__in=enrolled_ids
        ).filter(
            difficulty__in=['intermediate', 'advanced']
        ).order_by('-rating_avg')[:limit]
    else:
        # User needs fundamentals, recommend beginner courses
        recommended = Course.objects.filter(query).exclude(
            id__in=enrolled_ids
        ).filter(
            difficulty__in=['beginner', 'intermediate']
        ).order_by('-rating_avg')[:limit]
    
    return list(recommended)


def trending_courses_recommendations(user, limit=5):
    """
    Recommend currently trending/popular courses.
    
    Args:
        user: User object
        limit: Maximum recommendations
    
    Returns:
        list: Course objects
    """
    enrolled_ids = Enrollment.objects.filter(user=user).values_list('course_id', flat=True)
    
    trending = Course.objects.filter(
        status='published'
    ).exclude(
        id__in=enrolled_ids
    ).annotate(
        recent_enrollments=Count(
            'enrollments',
            filter=Q(enrollments__enrolled_at__gte=timezone.now() - timedelta(days=30))
        ),
        avg_rating=Avg('reviews__rating')
    ).order_by('-recent_enrollments', '-avg_rating')[:limit]
    
    return list(trending)


def hybrid_recommendations(user, limit=10):
    """
    Combine multiple recommendation algorithms for best results.
    
    Args:
        user: User object
        limit: Maximum recommendations
    
    Returns:
        list: Course objects
    """
    from django.utils import timezone
    from datetime import timedelta
    
    recommendations = {
        'collaborative': collaborative_filtering_recommendations(user, limit=3),
        'content_based': content_based_recommendations(user, limit=3),
        'performance_based': performance_based_recommendations(user, limit=2),
        'trending': trending_courses_recommendations(user, limit=2),
    }
    
    # Combine and deduplicate
    all_recommendations = []
    seen_ids = set()
    
    for source in ['content_based', 'performance_based', 'collaborative', 'trending']:
        for course in recommendations[source]:
            if course.id not in seen_ids:
                all_recommendations.append(course)
                seen_ids.add(course.id)
                if len(all_recommendations) >= limit:
                    break
        if len(all_recommendations) >= limit:
            break
    
    return all_recommendations[:limit]


def get_personalized_next_course(user, current_course=None):
    """
    Get the best next course recommendation for a user.
    
    Args:
        user: User object
        current_course: Optional current course to consider
    
    Returns:
        Course object or None
    """
    recommendations = hybrid_recommendations(user, limit=1)
    return recommendations[0] if recommendations else None


def calculate_recommendation_score(user, course):
    """
    Calculate a relevance score between 0 and 1 for a user-course pair.
    
    Args:
        user: User object
        course: Course object
    
    Returns:
        float: Relevance score
    """
    score = 0.5  # Base score
    user_profile = calculate_user_profile(user)
    
    # Category match (30% weight)
    if course.category and course.category.name in user_profile['categories_interested']:
        score += 0.3
    
    # Difficulty match (30% weight)
    if user_profile['difficulty_level'] == 'beginner' and course.difficulty == 'beginner':
        score += 0.3
    elif user_profile['difficulty_level'] == 'intermediate' and course.difficulty in ['beginner', 'intermediate']:
        score += 0.3
    elif user_profile['difficulty_level'] == 'advanced':
        score += 0.3
    
    # Rating (20% weight)
    if course.rating_avg >= 4.5:
        score += 0.2
    elif course.rating_avg >= 4.0:
        score += 0.15
    elif course.rating_avg >= 3.5:
        score += 0.1
    
    # Popularity (20% weight)
    if course.enrollment_count > 100:
        score += 0.2
    elif course.enrollment_count > 50:
        score += 0.15
    elif course.enrollment_count > 20:
        score += 0.1
    
    return min(score, 1.0)  # Cap at 1.0
