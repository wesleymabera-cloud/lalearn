from datetime import datetime

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth import authenticate, login, get_user_model
from django.utils.http import url_has_allowed_host_and_scheme
from django.http import HttpResponse
from django.contrib import messages
from django.views.decorators.http import require_POST
from django.utils import timezone
from courses.models import Course, Module, Lesson
from learning.models import Enrollment, LessonProgress
from core.models import Category


def login_page(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    next_url = request.GET.get('next') or request.POST.get('next') or ''

    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')

        user = authenticate(request, email=email, password=password)
        if user is not None:
            login(request, user)
            messages.success(request, 'Logged in successfully.')
            if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts=None):
                return redirect(next_url)
            return redirect('dashboard')

        messages.error(request, 'Invalid email or password.')

    return render(request, 'registration/login.html', {'next': next_url})


def register_page(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        password2 = request.POST.get('password2', '')

        # Validation
        if not all([first_name, last_name, username, email, password, password2]):
            messages.error(request, 'All fields are required.')
            return render(request, 'registration/register.html', request.POST)

        if password != password2:
            messages.error(request, 'Passwords do not match.')
            return render(request, 'registration/register.html', request.POST)

        if len(password) < 8:
            messages.error(request, 'Password must be at least 8 characters long.')
            return render(request, 'registration/register.html', request.POST)

        # Check if user already exists
        User = get_user_model()

        if User.objects.filter(username=username).exists():
            messages.error(request, 'Username already taken.')
            return render(request, 'registration/register.html', request.POST)

        if User.objects.filter(email=email).exists():
            messages.error(request, 'Email already registered.')
            return render(request, 'registration/register.html', request.POST)

        # Create user
        try:
            user = User.objects.create_user(
                email=email,
                username=username,
                password=password,
                first_name=first_name,
                last_name=last_name
            )
            messages.success(request, 'Account created successfully! Please log in.')
            return redirect('login')
        except Exception as e:
            messages.error(request, f'Error creating account: {str(e)}')
            return render(request, 'registration/register.html', request.POST)

    return render(request, 'registration/register.html')


@login_required
def dashboard(request):
    user = request.user
    
    # Redirect admin users to admin dashboard
    if user.is_superuser or user.role == 'admin':
        return redirect('admin_dashboard')
    
    enrollments = Enrollment.objects.filter(user=user).select_related('course', 'course__instructor')
    
    # Statistics
    total_courses = enrollments.count()
    completed_courses = enrollments.filter(completed=True).count()
    in_progress = total_courses - completed_courses
    
    # Get recommended courses
    enrolled_ids = enrollments.values_list('course_id', flat=True)
    recommended = Course.objects.filter(status='published').exclude(id__in=enrolled_ids)[:3]
    
    context = {
        'stats': {
            'total_courses': total_courses,
            'completed_courses': completed_courses,
            'in_progress': in_progress,
        },
        'enrollments': enrollments,
        'recommended': recommended,
    }
    return render(request, 'dashboard.html', context)


def course_list(request):
    courses = Course.objects.filter(status='published').select_related('category', 'instructor')
    categories = Category.objects.all()
    return render(request, 'courses/course_list.html', {'courses': courses, 'categories': categories})


def course_detail(request, course_id):
    course = get_object_or_404(Course, id=course_id, status='published')
    modules = Module.objects.filter(course=course).prefetch_related('lessons')
    is_enrolled = False
    progress = 0
    
    if request.user.is_authenticated:
        try:
            enrollment = Enrollment.objects.get(user=request.user, course=course)
            is_enrolled = True
            progress = enrollment.progress_percentage
        except Enrollment.DoesNotExist:
            pass
    
    context = {
        'course': course,
        'modules': modules,
        'is_enrolled': is_enrolled,
        'progress': progress,
    }
    return render(request, 'courses/course_detail.html', context)


@login_required
@require_POST
def enroll_course(request, course_id):
    course = get_object_or_404(Course, id=course_id, status='published')
    enrollment, created = Enrollment.objects.get_or_create(
        user=request.user,
        course=course
    )
    if created:
        messages.success(request, f'Successfully enrolled in "{course.title}"!')
    else:
        messages.info(request, 'You are already enrolled in this course.')
    return redirect('learn_course', course_id=course.id)


def _record_elapsed_time_for_previous_lesson(request, enrollment, course):
    """
    Persist elapsed study time from session timer into LessonProgress.
    """
    session_key = f'lesson_timer_{enrollment.id}'
    timer = request.session.get(session_key) or {}
    lesson_id = timer.get('lesson_id')
    started_at_raw = timer.get('started_at')
    if not lesson_id or not started_at_raw:
        return

    try:
        started_at = datetime.fromisoformat(started_at_raw)
    except (ValueError, TypeError):
        request.session.pop(session_key, None)
        return

    if timezone.is_naive(started_at):
        started_at = timezone.make_aware(started_at, timezone.get_current_timezone())

    elapsed_seconds = int((timezone.now() - started_at).total_seconds())
    # Ignore noisy values (tiny tab switches) and unrealistic long idle sessions.
    if elapsed_seconds < 5 or elapsed_seconds > 7200:
        return

    lesson = Lesson.objects.filter(id=lesson_id, module__course=course).first()
    if not lesson:
        return

    progress, _ = LessonProgress.objects.get_or_create(enrollment=enrollment, lesson=lesson)
    progress.time_spent += elapsed_seconds
    progress.last_accessed = timezone.now()
    progress.save(update_fields=['time_spent', 'last_accessed'])


@login_required
def course_learn(request, course_id):
    course = get_object_or_404(Course, id=course_id)
    
    # Check enrollment
    try:
        enrollment = Enrollment.objects.get(user=request.user, course=course)
    except Enrollment.DoesNotExist:
        messages.warning(request, 'Please enroll in the course first.')
        return redirect('course_detail', course_id=course_id)
    
    modules = Module.objects.filter(course=course).prefetch_related('lessons')
    
    # Get current lesson
    lesson_id = request.GET.get('lesson')
    lessons = Lesson.objects.filter(module__course=course).order_by('module__order', 'order')
    
    if lessons.exists():
        if lesson_id:
            current_lesson = get_object_or_404(Lesson, id=lesson_id, module__course=course)
        else:
            current_lesson = lessons.first()
        
        # Get previous and next lessons
        lesson_list = list(lessons)
        current_index = lesson_list.index(current_lesson)
        prev_lesson = lesson_list[current_index - 1] if current_index > 0 else None
        next_lesson = lesson_list[current_index + 1] if current_index < len(lesson_list) - 1 else None
    else:
        current_lesson = None
        prev_lesson = None
        next_lesson = None
    
    # Get completed lessons
    completed_lessons = LessonProgress.objects.filter(
        enrollment=enrollment, completed=True
    ).values_list('lesson_id', flat=True)
    
    # Calculate progress
    progress = enrollment.progress_percentage
    
    context = {
        'course': course,
        'modules': modules,
        'enrollment': enrollment,
        'current_lesson': current_lesson,
        'prev_lesson': prev_lesson,
        'next_lesson': next_lesson,
        'completed_lessons': list(completed_lessons),
        'progress': progress,
    }

    if current_lesson:
        _record_elapsed_time_for_previous_lesson(request, enrollment, course)
        request.session[f'lesson_timer_{enrollment.id}'] = {
            'lesson_id': current_lesson.id,
            'started_at': timezone.now().isoformat(),
        }

    return render(request, 'courses/learn.html', context)


@login_required
@require_POST
def complete_lesson(request, course_id, lesson_id):
    course = get_object_or_404(Course, id=course_id)
    lesson = get_object_or_404(Lesson, id=lesson_id, module__course=course)
    
    try:
        enrollment = Enrollment.objects.get(user=request.user, course=course)
    except Enrollment.DoesNotExist:
        messages.error(request, 'You are not enrolled in this course.')
        return redirect('course_detail', course_id=course_id)
    
    progress, created = LessonProgress.objects.get_or_create(
        enrollment=enrollment,
        lesson=lesson
    )
    submitted_time = request.POST.get('time_spent', '0')
    try:
        submitted_time_int = int(submitted_time)
    except (TypeError, ValueError):
        submitted_time_int = 0
    submitted_time_int = max(0, min(submitted_time_int, 7200))

    # Fallback: if the browser timer didn't submit (0), compute from session.
    if submitted_time_int == 0:
        session_key = f'lesson_timer_{enrollment.id}'
        timer = request.session.get(session_key) or {}
        timer_lesson_id = timer.get('lesson_id')
        started_at_raw = timer.get('started_at')
        if timer_lesson_id == lesson.id and started_at_raw:
            try:
                started_at = datetime.fromisoformat(started_at_raw)
                if timezone.is_naive(started_at):
                    started_at = timezone.make_aware(started_at, timezone.get_current_timezone())
                computed_seconds = int((timezone.now() - started_at).total_seconds())
                computed_seconds = max(0, min(computed_seconds, 7200))
                submitted_time_int = computed_seconds
            except (ValueError, TypeError):
                submitted_time_int = 0
        # Clear timer after completion to avoid double-counting.
        request.session.pop(session_key, None)

    if submitted_time_int > 0:
        progress.time_spent += submitted_time_int
    progress.last_accessed = timezone.now()
    
    if not progress.completed:
        progress.completed = True
        progress.completed_at = timezone.now()
        progress.save()
        messages.success(request, f'Lesson "{lesson.title}" completed!')
    else:
        progress.save(update_fields=['time_spent', 'last_accessed'])
    
    # Check if all lessons are completed
    total_lessons = Lesson.objects.filter(module__course=course).count()
    completed_lessons = enrollment.lesson_progress.filter(completed=True).count()
    
    # Mark course as completed if all lessons are done
    if total_lessons > 0 and completed_lessons == total_lessons:
        if not enrollment.completed:
            enrollment.completed = True
            enrollment.completed_at = timezone.now()
            enrollment.save(update_fields=['completed', 'completed_at'])
            messages.success(request, f'🎉 Congratulations! You\'ve completed "{course.title}"! AI Assistant is generating personalized recommendations...')
    
    # Redirect to next lesson or back to current
    next_lesson = Lesson.objects.filter(
        module__course=course, 
        id__gt=lesson_id
    ).order_by('id').first()
    
    if next_lesson:
        return redirect(f'/learn/{course_id}/?lesson={next_lesson.id}')
    return redirect('learn_course', course_id=course_id)


@login_required
def my_learning(request):
    enrollments = Enrollment.objects.filter(user=request.user).select_related('course')
    return render(request, 'courses/my_learning.html', {'enrollments': enrollments})


@login_required
def chat(request):
    return render(request, 'chat.html')


@login_required
def profile(request):
    return render(request, 'profile.html')


@login_required
def logout_view(request):
    from django.contrib.auth import logout
    logout(request)
    messages.info(request, 'You have been logged out.')
    return redirect('login')