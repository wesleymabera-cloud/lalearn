"""
Admin dashboard views for e-learning platform
"""
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required, user_passes_test
from django.http import JsonResponse, HttpResponseForbidden
from django.db.models import Count, Q, Avg
from django.contrib import messages
from django.views.decorators.http import require_POST
from django.utils import timezone
from datetime import timedelta

from courses.models import Course, Module, Lesson, Quiz
from core.models import User, Activity
from learning.models import Enrollment, LessonProgress


def is_admin(user):
    """Check if user is admin or superuser"""
    return user.is_superuser or user.role == 'admin'


def admin_login_required(view_func):
    """Decorator to check if user is admin"""
    return login_required(user_passes_test(is_admin)(view_func))


def admin_login_page(request):
    """Admin login page"""
    if request.user.is_authenticated:
        if is_admin(request.user):
            return redirect('admin_dashboard')
        return redirect('dashboard')
    
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')
        
        from django.contrib.auth import authenticate, login
        user = authenticate(request, username=email, password=password)
        
        if user and is_admin(user):
            login(request, user)
            messages.success(request, 'Admin login successful!')
            return redirect('admin_dashboard')
        
        messages.error(request, 'Invalid admin credentials.')
    
    return render(request, 'admin/login.html')


@admin_login_required
def admin_dashboard(request):
    """Main admin dashboard with statistics"""
    
    # Get date range for statistics
    today = timezone.now().date()
    last_30_days = today - timedelta(days=30)
    
    # Statistics
    total_users = User.objects.count()
    total_students = User.objects.filter(role='student').count()
    total_instructors = User.objects.filter(role='instructor').count()
    total_courses = Course.objects.count()
    published_courses = Course.objects.filter(status='published').count()
    total_enrollments = Enrollment.objects.count()
    active_enrollments = Enrollment.objects.filter(completed=False).count()
    
    # Recent activity
    recent_activities = Activity.objects.select_related('user').order_by('-created_at')[:10]
    
    # New users this month
    new_users = User.objects.filter(created_at__date__gte=last_30_days).count()
    
    # Top courses by enrollment (enrollment_count is already a field on Course model)
    top_courses = Course.objects.order_by('-enrollment_count')[:5]
    
    # Performance metrics
    avg_completion_rate = Enrollment.objects.filter(
        completed=True
    ).count() / max(total_enrollments, 1) * 100
    
    context = {
        'stats': {
            'total_users': total_users,
            'total_students': total_students,
            'total_instructors': total_instructors,
            'total_courses': total_courses,
            'published_courses': published_courses,
            'total_enrollments': total_enrollments,
            'active_enrollments': active_enrollments,
            'new_users': new_users,
            'avg_completion_rate': round(avg_completion_rate, 1),
        },
        'recent_activities': recent_activities,
        'top_courses': top_courses,
    }
    
    return render(request, 'admin/dashboard.html', context)


@admin_login_required
def manage_courses(request):
    """Manage all courses - CRUD operations"""
    courses = Course.objects.select_related('instructor', 'category')
    
    # Filters
    status = request.GET.get('status')
    if status:
        courses = courses.filter(status=status)
    
    category = request.GET.get('category')
    if category:
        courses = courses.filter(category_id=category)
    
    search = request.GET.get('search')
    if search:
        courses = courses.filter(
            Q(title__icontains=search) |
            Q(description__icontains=search)
        )
    
    context = {
        'courses': courses,
        'statuses': Course.STATUS_CHOICES,
    }
    return render(request, 'admin/manage_courses.html', context)


@admin_login_required
def edit_course(request, course_id):
    """Edit course details"""
    course = get_object_or_404(Course, id=course_id)
    
    if request.method == 'POST':
        course.title = request.POST.get('title', course.title)
        course.description = request.POST.get('description', course.description)
        course.status = request.POST.get('status', course.status)
        course.difficulty = request.POST.get('difficulty', course.difficulty)
        course.is_free = request.POST.get('is_free') == 'on'
        course.certificate_enabled = request.POST.get('certificate_enabled') == 'on'
        
        if request.POST.get('price'):
            course.price = request.POST.get('price')
        
        course.save()
        messages.success(request, 'Course updated successfully!')
        return redirect('manage_courses')
    
    context = {
        'course': course,
        'difficulties': Course.DIFFICULTY_CHOICES,
        'statuses': Course.STATUS_CHOICES,
    }
    return render(request, 'admin/edit_course.html', context)


@admin_login_required
@require_POST
def delete_course(request, course_id):
    """Delete a course"""
    course = get_object_or_404(Course, id=course_id)
    course_title = course.title
    course.delete()
    messages.success(request, f'Course "{course_title}" deleted successfully!')
    return redirect('manage_courses')


@admin_login_required
def manage_users(request):
    """Manage all users"""
    users = User.objects.all()
    
    # Filters
    role = request.GET.get('role')
    if role:
        users = users.filter(role=role)
    
    is_active = request.GET.get('is_active')
    if is_active:
        users = users.filter(is_active=is_active == 'true')
    
    search = request.GET.get('search')
    if search:
        users = users.filter(
            Q(username__icontains=search) |
            Q(email__icontains=search) |
            Q(first_name__icontains=search)
        )
    
    # Add enrollment count
    users = users.annotate(
        enrollments_count=Count('enrollments')
    )
    
    context = {
        'users': users,
        'roles': User.ROLE_CHOICES,
    }
    return render(request, 'admin/manage_users.html', context)


@admin_login_required
def edit_user(request, user_id):
    """Edit user details"""
    user = get_object_or_404(User, id=user_id)
    
    if request.method == 'POST':
        user.first_name = request.POST.get('first_name', user.first_name)
        user.last_name = request.POST.get('last_name', user.last_name)
        user.email = request.POST.get('email', user.email)
        user.role = request.POST.get('role', user.role)
        user.is_active = request.POST.get('is_active') == 'on'
        user.is_staff = request.POST.get('is_staff') == 'on'
        
        user.save()
        messages.success(request, 'User updated successfully!')
        return redirect('manage_users')
    
    context = {
        'user': user,
        'roles': User.ROLE_CHOICES,
    }
    return render(request, 'admin/edit_user.html', context)


@admin_login_required
@require_POST
def toggle_user_status(request, user_id):
    """Deactivate/activate a user"""
    user = get_object_or_404(User, id=user_id)
    user.is_active = not user.is_active
    user.save()
    
    status_text = 'activated' if user.is_active else 'deactivated'
    messages.success(request, f'User "{user.username}" has been {status_text}.')
    return redirect('manage_users')


@admin_login_required
def manage_enrollments(request):
    """Manage course enrollments"""
    enrollments = Enrollment.objects.select_related(
        'user', 'course'
    ).prefetch_related('lesson_progress')
    
    # Filters
    course_id = request.GET.get('course_id')
    if course_id:
        enrollments = enrollments.filter(course_id=course_id)
    
    completed = request.GET.get('completed')
    if completed:
        enrollments = enrollments.filter(completed=completed == 'true')
    
    search = request.GET.get('search')
    if search:
        enrollments = enrollments.filter(
            Q(user__username__icontains=search) |
            Q(user__email__icontains=search) |
            Q(course__title__icontains=search)
        )
    
    # Add progress
    enrollments = enrollments.annotate(
        progress=Count('lesson_progress', filter=Q(lesson_progress__completed=True))
    )
    
    courses = Course.objects.all()
    
    context = {
        'enrollments': enrollments,
        'courses': courses,
    }
    return render(request, 'admin/manage_enrollments.html', context)


@admin_login_required
@require_POST
def remove_enrollment(request, enrollment_id):
    """Remove a user from enrollment"""
    enrollment = get_object_or_404(Enrollment, id=enrollment_id)
    user_email = enrollment.user.email
    course_title = enrollment.course.title
    
    enrollment.delete()
    
    messages.success(request, f'Removed {user_email} from "{course_title}".')
    return redirect('manage_enrollments')


@admin_login_required
def course_analytics(request):
    """View detailed course analytics"""
    courses = Course.objects.all().annotate(
        completion_count=Count('enrollments', filter=Q(enrollments__completed=True)),
        avg_rating=Avg('reviews__rating')
    )
    
    context = {
        'courses': courses,
    }
    return render(request, 'admin/course_analytics.html', context)


@admin_login_required
def user_analytics(request):
    """View detailed user analytics"""
    users = User.objects.annotate(
        enrollments_count=Count('enrollments'),
        completed_count=Count('enrollments', filter=Q(enrollments__completed=True)),
        activities_count=Count('activities')
    )
    
    context = {
        'users': users,
    }
    return render(request, 'admin/user_analytics.html', context)


@admin_login_required
def activity_log(request):
    """View all user activities"""
    activities = Activity.objects.select_related('user').order_by('-created_at')
    
    # Filters
    user_id = request.GET.get('user_id')
    if user_id:
        activities = activities.filter(user_id=user_id)
    
    activity_type = request.GET.get('activity_type')
    if activity_type:
        activities = activities.filter(activity_type=activity_type)
    
    users = User.objects.all()
    activity_types = activities.values_list('activity_type', flat=True).distinct()
    
    context = {
        'activities': activities[:100],  # Paginate if needed
        'users': users,
        'activity_types': activity_types,
    }
    return render(request, 'admin/activity_log.html', context)


@admin_login_required
def add_course(request):
    """Create a new course"""
    if request.method == 'POST':
        title = request.POST.get('title')
        description = request.POST.get('description')
        category = request.POST.get('category')
        difficulty = request.POST.get('difficulty', 'beginner')
        price = request.POST.get('price', 0)
        instructor_id = request.POST.get('instructor_id')
        status = request.POST.get('status', 'draft')
        
        # Get or create instructor
        if instructor_id:
            instructor = get_object_or_404(User, id=instructor_id, role='instructor')
        else:
            # Use admin as instructor if not specified
            instructor = request.user
        
        try:
            from courses.models import Category
            category_obj = None
            if category:
                category_obj, _ = Category.objects.get_or_create(name=category)
            
            course = Course.objects.create(
                title=title,
                description=description,
                category=category_obj,
                difficulty=difficulty,
                price=float(price) if price else 0,
                instructor=instructor,
                status=status,
            )
            
            messages.success(request, f'Course "{title}" created successfully!')
            return redirect('edit_course', course_id=course.id)
        except Exception as e:
            messages.error(request, f'Error creating course: {str(e)}')
    
    # Get all instructors
    instructors = User.objects.filter(role='instructor')
    
    context = {
        'instructors': instructors,
        'difficulties': Course.DIFFICULTY_CHOICES,
        'statuses': Course.STATUS_CHOICES,
    }
    return render(request, 'admin/add_course.html', context)


@admin_login_required
def add_enrollment(request):
    """Enroll a student in a course"""
    if request.method == 'POST':
        student_id = request.POST.get('student_id')
        course_id = request.POST.get('course_id')
        
        student = get_object_or_404(User, id=student_id, role='student')
        course = get_object_or_404(Course, id=course_id)
        
        # Check if already enrolled
        existing = Enrollment.objects.filter(user=student, course=course).exists()
        if existing:
            messages.warning(request, f'{student.full_name} is already enrolled in {course.title}')
            return redirect('manage_enrollments')
        
        try:
            enrollment = Enrollment.objects.create(
                user=student,
                course=course
            )
            
            messages.success(request, f'{student.full_name} enrolled in {course.title} successfully!')
        except Exception as e:
            messages.error(request, f'Error enrolling student: {str(e)}')
        
        return redirect('manage_enrollments')
    
    # Get all students and courses
    students = User.objects.filter(role='student')
    courses = Course.objects.filter(status='published')
    
    context = {
        'students': students,
        'courses': courses,
    }
    return render(request, 'admin/add_enrollment.html', context)


@admin_login_required
def edit_enrollment(request, enrollment_id):
    """Edit enrollment details"""
    enrollment = get_object_or_404(Enrollment, id=enrollment_id)
    
    if request.method == 'POST':
        completed = request.POST.get('completed') == 'on'
        
        enrollment.completed = completed
        if completed:
            enrollment.completed_at = timezone.now()
        else:
            enrollment.completed_at = None
        
        enrollment.save()
        messages.success(request, 'Enrollment updated successfully!')
        return redirect('manage_enrollments')
    
    context = {
        'enrollment': enrollment,
    }
    return render(request, 'admin/edit_enrollment.html', context)
