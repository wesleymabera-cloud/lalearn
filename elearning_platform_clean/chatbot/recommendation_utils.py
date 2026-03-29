"""
Utility functions for generating AI-powered recommendations and learning resources
based on course topics, categories, and user learning history.
"""

from courses.models import Course
from learning.models import Enrollment
from .models import LearningRecommendation


# Mapping of course categories to relevant external learning resources
CATEGORY_RESOURCE_MAPPING = {
    'programming': [
        {'title': 'Codecademy', 'url': 'https://www.codecademy.com', 'description': 'Interactive coding lessons'},
        {'title': 'Stack Overflow', 'url': 'https://stackoverflow.com', 'description': 'Q&A for programmers'},
        {'title': 'GitHub', 'url': 'https://github.com', 'description': 'Code repositories and collaboration'},
        {'title': 'LeetCode', 'url': 'https://leetcode.com', 'description': 'Algorithm problem practice'},
        {'title': 'HackerRank', 'url': 'https://www.hackerrank.com', 'description': 'Coding challenges and competitions'},
    ],
    'web development': [
        {'title': 'MDN Web Docs', 'url': 'https://developer.mozilla.org', 'description': 'Web development reference'},
        {'title': 'CSS-Tricks', 'url': 'https://css-tricks.com', 'description': 'CSS guides and tutorials'},
        {'title': 'Web.dev', 'url': 'https://web.dev', 'description': 'Google web development guides'},
        {'title': 'Frontend Masters', 'url': 'https://frontendmasters.com', 'description': 'Advanced web development courses'},
        {'title': 'Can I Use', 'url': 'https://caniuse.com', 'description': 'Browser compatibility checker'},
    ],
    'data science': [
        {'title': 'Kaggle', 'url': 'https://www.kaggle.com', 'description': 'Data science competitions and datasets'},
        {'title': 'Toward Data Science', 'url': 'https://towardsdatascience.com', 'description': 'Data science articles'},
        {'title': 'Fast.ai', 'url': 'https://fast.ai', 'description': 'Practical deep learning courses'},
        {'title': 'Google Colab', 'url': 'https://colab.research.google.com', 'description': 'Free notebook environment'},
        {'title': 'Papers with Code', 'url': 'https://paperswithcode.com', 'description': 'Research papers with implementations'},
    ],
    'machine learning': [
        {'title': 'TensorFlow', 'url': 'https://www.tensorflow.org', 'description': 'Machine learning framework'},
        {'title': 'PyTorch', 'url': 'https://pytorch.org', 'description': 'Deep learning framework'},
        {'title': 'Scikit-learn', 'url': 'https://scikit-learn.org', 'description': 'Machine learning library'},
        {'title': 'Kaggle Competitions', 'url': 'https://www.kaggle.com/competitions', 'description': 'ML competitions'},
        {'title': 'Coursera ML Specialization', 'url': 'https://www.coursera.org/specializations/machine-learning', 'description': 'ML fundamentals'},
    ],
    'business': [
        {'title': 'HubSpot Academy', 'url': 'https://academy.hubspot.com', 'description': 'Business and marketing courses'},
        {'title': 'Skillshare', 'url': 'https://www.skillshare.com', 'description': 'Creative and business skills'},
        {'title': 'LinkedIn Learning', 'url': 'https://www.linkedin.com/learning', 'description': 'Professional development'},
        {'title': 'MasterClass', 'url': 'https://www.masterclass.com', 'description': 'Expert-led classes'},
        {'title': 'Harvard ManageMentor', 'url': 'https://www.harvardbusiness.org', 'description': 'Harvard business insights'},
    ],
    'design': [
        {'title': 'Dribbble', 'url': 'https://dribbble.com', 'description': 'Design community and inspiration'},
        {'title': 'Behance', 'url': 'https://www.behance.net', 'description': 'Creative portfolios'},
        {'title': 'InVision', 'url': 'https://www.invisionapp.com', 'description': 'Design collaboration platform'},
        {'title': 'Adobe Creative Cloud', 'url': 'https://www.adobe.com/creativecloud', 'description': 'Professional design tools'},
        {'title': 'Figma Community', 'url': 'https://www.figma.com/community', 'description': 'Design resources and plugins'},
    ],
    'languages': [
        {'title': 'Duolingo', 'url': 'https://www.duolingo.com', 'description': 'Language learning app'},
        {'title': 'Babbel', 'url': 'https://www.babbel.com', 'description': 'Interactive language courses'},
        {'title': 'Rosetta Stone', 'url': 'https://www.rosettastone.com', 'description': 'Immersive language learning'},
        {'title': 'Forvo', 'url': 'https://forvo.com', 'description': 'Language pronunciation guide'},
        {'title': 'WordReference', 'url': 'https://www.wordreference.com', 'description': 'Dictionary and translation tool'},
    ],
    'health': [
        {'title': 'Mayo Clinic', 'url': 'https://www.mayoclinic.org', 'description': 'Medical information'},
        {'title': 'Khan Academy Health', 'url': 'https://www.khanacademy.org/science/health-and-medicine', 'description': 'Health education'},
        {'title': 'Coursera Health Courses', 'url': 'https://www.coursera.org/browse/health', 'description': 'Health-related courses'},
        {'title': 'PubMed', 'url': 'https://pubmed.ncbi.nlm.nih.gov/', 'description': 'Medical research database'},
        {'title': 'Stanford Online Health', 'url': 'https://online.stanford.edu/courses?keywords=health', 'description': 'Stanford health courses'},
    ],
    'default': [
        {'title': 'Coursera', 'url': 'https://www.coursera.org', 'description': 'World-class learning from universities'},
        {'title': 'edX', 'url': 'https://www.edx.org', 'description': 'Harvard, MIT, and more'},
        {'title': 'Khan Academy', 'url': 'https://www.khanacademy.org', 'description': 'Free courses for everyone'},
        {'title': 'Udemy', 'url': 'https://www.udemy.com', 'description': 'Professional online learning'},
        {'title': 'MIT OpenCourseWare', 'url': 'https://ocw.mit.edu', 'description': 'Free MIT course materials'},
    ]
}


def get_resources_for_category(category_name):
    """
    Get learning resources for a specific course category.
    
    Args:
        category_name (str): The category name (from course category)
    
    Returns:
        list: List of resource dictionaries with title, url, and description
    """
    category_lower = category_name.lower() if category_name else 'default'
    
    # Try exact match first
    if category_lower in CATEGORY_RESOURCE_MAPPING:
        return CATEGORY_RESOURCE_MAPPING[category_lower]
    
    # Try partial matches
    for key in CATEGORY_RESOURCE_MAPPING.keys():
        if key in category_lower or category_lower in key:
            return CATEGORY_RESOURCE_MAPPING[key]
    
    # Return default resources
    return CATEGORY_RESOURCE_MAPPING['default']


def generate_recommendations_for_user(user, limit=3):
    """
    Generate personalized learning recommendations based on user's enrolled courses.
    
    Args:
        user: The user object
        limit (int): Maximum number of recommendations to generate
    
    Returns:
        list: List of LearningRecommendation objects
    """
    # If user has no completed courses yet, still generate useful recommendations
    # using the hybrid engine (habits + performance + interests).
    from .enhanced_recommendations import hybrid_recommendations, calculate_recommendation_score
    
    enrolled_course_ids = Enrollment.objects.filter(user=user).values_list('course_id', flat=True)

    recommendations = []
    next_courses = hybrid_recommendations(user, limit=max(limit, 5))
    for course in next_courses:
        if course.id in set(enrolled_course_ids):
            continue
        if LearningRecommendation.objects.filter(
            user=user,
            course_id=course.id,
            recommendation_type='course',
            is_dismissed=False
        ).exists():
            continue

        category_name = course.category.name if getattr(course, 'category', None) else 'default'
        external_resources = get_resources_for_category(category_name)
        relevance = calculate_recommendation_score(user, course)
        rec = LearningRecommendation.objects.create(
            user=user,
            recommendation_type='course',
            title=f"Recommended: {course.title}",
            description=f"Based on your learning habits and progress, this is a good next step: {course.description[:150]}",
            course_id=course.id,
            relevance_score=relevance,
            external_resources=external_resources
        )
        recommendations.append(rec)
        if len(recommendations) >= limit:
            break

    return recommendations


def get_recommendations_with_resources(user, course=None, limit=3):
    """
    Get recommendations with external learning resource links.
    
    Args:
        user: The user object
        course: Optional Course object for focused recommendations
        limit (int): Maximum number of recommendations
    
    Returns:
        dict: Contains 'recommendations' (list) and relevant 'resources' (list)
    """
    # Get existing or generate new recommendations
    if course:
        # Get recommendations specific to a course category
        category_name = course.category.name if course.category else 'default'
        resources = get_resources_for_category(category_name)
    else:
        # Get general recommendations
        recs = LearningRecommendation.objects.filter(
            user=user,
            is_dismissed=False
        ).order_by('-relevance_score')[:limit]
        
        if recs.exists():
            # Collect all resources from recommendations
            all_resources = []
            for rec in recs:
                if rec.external_resources:
                    all_resources.extend(rec.external_resources)
            resources = all_resources if all_resources else CATEGORY_RESOURCE_MAPPING['default']
        else:
            # Generate new recommendations if none exist
            generate_recommendations_for_user(user, limit)
            recs = LearningRecommendation.objects.filter(
                user=user,
                is_dismissed=False
            ).order_by('-relevance_score')[:limit]
            resources = CATEGORY_RESOURCE_MAPPING['default']
    
    return {
        'recommendations': list(recs) if not course else None,
        'resources': resources[:5]  # Return top 5 resources
    }


def get_resources_for_enrolled_courses(user):
    """
    Get all learning resources relevant to user's enrolled courses.
    
    Args:
        user: The user object
    
    Returns:
        dict: Resources grouped by course category
    """
    enrollments = Enrollment.objects.filter(user=user).select_related('course__category')
    
    resources_by_category = {}
    for enrollment in enrollments:
        category_name = enrollment.course.category.name if enrollment.course.category else 'general'
        
        if category_name not in resources_by_category:
            resources_by_category[category_name] = {
                'course_title': enrollment.course.title,
                'resources': get_resources_for_category(category_name)
            }
    
    return resources_by_category
