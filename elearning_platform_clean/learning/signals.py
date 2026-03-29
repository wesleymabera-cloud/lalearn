from django.db.models.signals import post_save
from django.dispatch import receiver
from django.db.models import Q
from courses.models import Course
from chatbot.models import LearningRecommendation
from .models import Enrollment


@receiver(post_save, sender=Enrollment)
def generate_recommendations_on_completion(sender, instance, created, update_fields, **kwargs):
    """
    Automatically generate course recommendations when a student completes a course.
    Recommendations are based on the completed course's category and difficulty level.
    """
    # Only trigger on updates where completed was set to True
    if not instance.completed:
        return
    
    if update_fields and 'completed' not in update_fields:
        return
    
    user = instance.user
    completed_course = instance.course
    
    # Get user's enrolled/completed course IDs
    enrolled_ids = set(
        Enrollment.objects.filter(user=user).values_list('course_id', flat=True)
    )
    
    # Get completed courses to understand user's interests
    completed_enrollments = Enrollment.objects.filter(
        user=user,
        completed=True
    ).select_related('course')
    
    # Collect categories and difficulty levels from completed courses
    completed_categories = set()
    user_max_difficulty = 'beginner'
    
    difficulty_levels = {'beginner': 0, 'intermediate': 1, 'advanced': 2}
    max_difficulty_score = 0
    
    for enrollment in completed_enrollments:
        if enrollment.course.category:
            completed_categories.add(enrollment.course.category.id)
        
        course_difficulty_score = difficulty_levels.get(enrollment.course.difficulty, 0)
        if course_difficulty_score > max_difficulty_score:
            max_difficulty_score = course_difficulty_score
    
    # Determine recommended difficulty: current max or next level
    difficulty_map = {0: ['beginner', 'intermediate'], 1: ['intermediate', 'advanced'], 2: ['advanced']}
    recommended_difficulties = difficulty_map.get(max_difficulty_score, ['beginner'])
    
    # Find courses to recommend
    recommendation_query = Course.objects.filter(
        status='published'
    ).exclude(
        id__in=enrolled_ids
    ).filter(
        Q(category_id__in=completed_categories) |  # Same category
        Q(difficulty__in=recommended_difficulties)  # Similar or next difficulty level
    ).select_related('category')[:5]
    
    # Create recommendations
    for course in recommendation_query:
        # Check if recommendation already exists
        existing = LearningRecommendation.objects.filter(
            user=user,
            course_id=course.id,
            recommendation_type='course'
        ).exists()
        
        if not existing:
            # Calculate relevance score (0-1)
            relevance = 0.5
            
            # Boost if same category
            if completed_course.category and course.category == completed_course.category:
                relevance += 0.3
            
            # Boost if difficulty is progression
            if difficulty_levels.get(course.difficulty, 0) > difficulty_levels.get(completed_course.difficulty, 0):
                relevance += 0.15
            
            LearningRecommendation.objects.create(
                user=user,
                recommendation_type='course',
                title=f"Recommended: {course.title}",
                description=f"Based on your completion of {completed_course.title}, you might enjoy {course.title}. "
                            f"It covers related topics in {course.category.name if course.category else 'a similar area'}.",
                resource_url=f"/courses/{course.id}/",
                course_id=course.id,
                relevance_score=min(relevance, 1.0)
            )
