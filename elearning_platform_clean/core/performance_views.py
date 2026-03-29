from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Count, Q, Avg, Sum, Max
from django.utils import timezone
from datetime import timedelta
from collections import Counter
import re

from courses.models import Course, Quiz, QuizAttempt, QuestionAnswer, Question, QuestionChoice
from learning.models import Enrollment, LessonProgress
from core.models import User, Activity
from chatbot.enhanced_recommendations import habit_based_suggestions


_STOPWORDS = {
    'the', 'and', 'for', 'with', 'that', 'this', 'from', 'have', 'you', 'are', 'was', 'were',
    'but', 'not', 'your', 'their', 'they', 'them', 'then', 'than', 'into', 'about', 'what',
    'when', 'where', 'how', 'why', 'can', 'could', 'should', 'would', 'will', 'just',
    'there', 'here', 'also', 'one', 'two', 'three', 'many', 'most', 'some', 'any',
}

_STEP_WORDS = {'first', 'next', 'then', 'after', 'finally', 'step', 'begin', 'conclude'}
_EXAMPLE_WORDS = {'example', 'such', 'as', 'instance', 'case', 'scenario', 'real', 'practical'}


def _tokenize(text: str) -> list[str]:
    if not text:
        return []
    return re.findall(r"[A-Za-z0-9']+", str(text).lower())


def _extract_keywords_from_lessons(lessons) -> set[str]:
    """
    Create a lightweight keyword set from lesson titles + lesson content.
    Used to heuristically grade learner free-text answers.
    """
    keywords = set()
    for lesson in lessons:
        tokens = _tokenize(getattr(lesson, 'title', '') or '')
        tokens += _tokenize(getattr(lesson, 'content', '') or '')
        for t in tokens:
            if len(t) < 4:
                continue
            if t in _STOPWORDS:
                continue
            keywords.add(t)
    return keywords


def _overlap_score(answer: str, keywords: set[str]) -> float:
    if not keywords:
        return 0.0
    ans_tokens = set(_tokenize(answer))
    if not ans_tokens:
        return 0.0
    overlap = len(ans_tokens & keywords)
    return overlap / max(len(keywords), 1)


def _structure_steps_score(answer: str) -> float:
    low = (answer or '').lower()
    found = sum(1 for w in _STEP_WORDS if w in low)
    # Normalize: 0..1
    return min(found / 4.0, 1.0)


def _example_signal_score(answer: str) -> float:
    low = (answer or '').lower()
    found = sum(1 for w in _EXAMPLE_WORDS if w in low)
    return min(found / 2.0, 1.0)


@login_required
def learner_dashboard(request):
    """Performance dashboard for learners"""
    user = request.user
    
    # Get all enrollments
    enrollments = Enrollment.objects.filter(user=user).select_related('course')
    
    # Statistics
    total_enrollments = enrollments.count()
    completed_courses = enrollments.filter(completed=True).count()
    in_progress = total_enrollments - completed_courses
    
    # Calculate average completion progress
    total_lessons = 0
    completed_lessons = 0
    for enrollment in enrollments:
        lessons = LessonProgress.objects.filter(enrollment=enrollment).count()
        completed = LessonProgress.objects.filter(enrollment=enrollment, completed=True).count()
        total_lessons += lessons
        completed_lessons += completed
    
    avg_progress = (completed_lessons / total_lessons * 100) if total_lessons > 0 else 0
    
    # Get quiz statistics
    quiz_attempts = QuizAttempt.objects.filter(user=user)
    total_attempts = quiz_attempts.count()
    passed_attempts = quiz_attempts.filter(passed=True).count()
    avg_score = quiz_attempts.filter(completed_at__isnull=False).aggregate(Avg('percentage'))['percentage__avg'] or 0
    
    # Recent lessons activity
    recent_progress = LessonProgress.objects.filter(
        enrollment__user=user
    ).select_related('lesson', 'enrollment__course').order_by('-last_accessed')[:10]
    
    # Learning time (summing up lesson progress)
    total_time_spent = LessonProgress.objects.filter(
        enrollment__user=user
    ).aggregate(Sum('time_spent'))['time_spent__sum'] or 0
    
    context = {
        'stats': {
            'total_enrollments': total_enrollments,
            'completed_courses': completed_courses,
            'in_progress': in_progress,
            'avg_progress': round(avg_progress, 1),
            'total_attempts': total_attempts,
            'passed_attempts': passed_attempts,
            'avg_score': round(avg_score, 1),
            'total_time_hours': round(total_time_spent / 3600, 1),
        },
        'enrollments': enrollments,
        'recent_activity': recent_progress,
    }
    
    return render(request, 'learner/performance_dashboard.html', context)


@login_required
def course_performance(request, course_id):
    """Detailed performance for a specific course"""
    user = request.user
    course = get_object_or_404(Course, id=course_id)
    
    # Get enrollment
    enrollment = get_object_or_404(Enrollment, user=user, course=course)
    
    # Lesson progress
    lesson_progress = LessonProgress.objects.filter(
        enrollment=enrollment
    ).select_related('lesson').order_by('lesson__module', 'lesson__order')
    
    # Quiz performance
    quizzes = Quiz.objects.filter(lesson__module__course=course)
    quiz_stats = []
    
    for quiz in quizzes:
        attempts = QuizAttempt.objects.filter(quiz=quiz, user=user)
        if attempts.exists():
            best_attempt = attempts.filter(completed_at__isnull=False).order_by('-percentage').first()
            quiz_stats.append({
                'quiz': quiz,
                'attempts': attempts.count(),
                'best_score': best_attempt.percentage if best_attempt else None,
                'passed': best_attempt.passed if best_attempt else False,
            })
    
    # Course progress
    total_lessons = LessonProgress.objects.filter(enrollment=enrollment).count()
    completed_lessons = LessonProgress.objects.filter(
        enrollment=enrollment, completed=True
    ).count()
    progress_percentage = (completed_lessons / total_lessons * 100) if total_lessons > 0 else 0
    
    # Time spent
    time_spent = LessonProgress.objects.filter(
        enrollment=enrollment
    ).aggregate(Sum('time_spent'))['time_spent__sum'] or 0
    
    context = {
        'course': course,
        'enrollment': enrollment,
        'lesson_progress': lesson_progress,
        'quiz_stats': quiz_stats,
        'progress_percentage': round(progress_percentage, 1),
        'time_spent_hours': round(time_spent / 3600, 1),
        'total_lessons': total_lessons,
        'completed_lessons': completed_lessons,
    }
    
    return render(request, 'learner/course_performance.html', context)


@login_required
def learning_analytics(request):
    """Comprehensive learning analytics for the user"""
    user = request.user
    
    # Date range
    today = timezone.now().date()
    last_7_days = today - timedelta(days=7)
    last_30_days = today - timedelta(days=30)
    
    # Activity in last 7 days
    weekly_activity = Activity.objects.filter(
        user=user,
        created_at__date__gte=last_7_days
    ).extra(select={'date': 'date(created_at)'}).values('date').annotate(count=Count('id'))
    
    # Activity in last 30 days
    monthly_activity = Activity.objects.filter(
        user=user,
        created_at__date__gte=last_30_days
    ).extra(select={'date': 'date(created_at)'}).values('date').annotate(count=Count('id'))
    
    # Learning statistics
    enrollments = Enrollment.objects.filter(user=user)
    in_progress = enrollments.filter(completed=False).values_list('course_id', flat=True)
    completed = enrollments.filter(completed=True).values_list('course_id', flat=True)
    
    # Quiz performance
    quiz_attempts = QuizAttempt.objects.filter(user=user, completed_at__isnull=False)
    best_quiz_score = quiz_attempts.aggregate(
        best=Max('percentage')
    )['best'] or 0
    avg_quiz_score = quiz_attempts.aggregate(
        avg=Avg('percentage')
    )['avg'] or 0
    
    context = {
        'enrollments': enrollments,
        'in_progress_count': in_progress.count(),
        'completed_count': completed.count(),
        'weekly_activity': list(weekly_activity),
        'monthly_activity': list(monthly_activity),
        'best_quiz_score': round(best_quiz_score, 1),
        'avg_quiz_score': round(avg_quiz_score, 1),
        'total_quizzes': quiz_attempts.count(),
    }
    
    return render(request, 'learner/analytics.html', context)


@login_required
def learner_recommendations(request):
    """Recommendation page with learner analysis and weak-area insights."""
    user = request.user
    now = timezone.now()
    last_14_days = now - timedelta(days=14)

    enrollments = Enrollment.objects.filter(user=user).select_related('course')
    progress_records = LessonProgress.objects.filter(
        enrollment__user=user
    ).select_related('lesson', 'lesson__module__course')

    quiz_attempts = QuizAttempt.objects.filter(
        user=user,
        completed_at__isnull=False
    ).select_related('quiz', 'quiz__lesson', 'quiz__lesson__module__course')

    answers = QuestionAnswer.objects.filter(
        quiz_attempt__user=user,
        quiz_attempt__completed_at__isnull=False
    ).select_related('question', 'quiz_attempt__quiz', 'quiz_attempt__quiz__lesson__module__course')

    # Interaction topics from chatbot activity text
    interaction_logs = Activity.objects.filter(
        user=user,
        activity_type='chatbot',
        created_at__gte=last_14_days
    ).values_list('description', flat=True)
    topic_counter = Counter()
    stop_words = {
        'chatbot', 'interaction', 'what', 'about', 'with', 'this', 'that',
        'have', 'from', 'your', 'you', 'are', 'and', 'for', 'the', 'how'
    }
    for desc in interaction_logs:
        text = (desc or "").lower()
        for token in text.replace(':', ' ').replace(',', ' ').replace('.', ' ').split():
            if len(token) > 3 and token not in stop_words:
                topic_counter[token] += 1
    interaction_topics = topic_counter.most_common(8)

    # Study habits
    recent_progress = progress_records.filter(last_accessed__gte=last_14_days)
    active_days = len({row.last_accessed.date() for row in recent_progress if row.last_accessed})
    total_time = recent_progress.aggregate(total=Sum('time_spent'))['total'] or 0
    avg_minutes_per_session = round((total_time / max(recent_progress.count(), 1)) / 60, 1)

    time_buckets = {'morning': 0, 'afternoon': 0, 'evening': 0, 'night': 0}
    for record in recent_progress:
        if not record.last_accessed:
            continue
        hour = record.last_accessed.hour
        if 5 <= hour < 12:
            time_buckets['morning'] += 1
        elif 12 <= hour < 17:
            time_buckets['afternoon'] += 1
        elif 17 <= hour < 22:
            time_buckets['evening'] += 1
        else:
            time_buckets['night'] += 1
    preferred_study_time = max(time_buckets, key=time_buckets.get) if recent_progress.exists() else 'n/a'

    # Interest areas (from enrollments + chatbot interaction topics)
    enrolled_interest_areas = []
    for c in [e.course for e in enrollments]:
        if getattr(c, 'category', None) and getattr(c.category, 'name', None):
            enrolled_interest_areas.append(c.category.name)
    enrolled_interest_areas = list(dict.fromkeys(enrolled_interest_areas))[:5]
    interaction_interest_areas = [t for t, _cnt in interaction_topics[:5]]

    # Nature of study + what to adjust
    if not recent_progress.exists():
        study_nature = "Not started"
        adjust_recommendations = ["Start with a 15-minute study block today to build consistency."]
    else:
        if active_days >= 8:
            cadence_label = "Consistent"
        elif active_days >= 4:
            cadence_label = "Moderately consistent"
        else:
            cadence_label = "Inconsistent"

        if avg_minutes_per_session >= 25:
            session_label = "Long sessions"
        elif avg_minutes_per_session >= 12:
            session_label = "Medium sessions"
        else:
            session_label = "Short sessions"

        study_nature = f"{cadence_label}, {session_label}, prefers {preferred_study_time}"

        adjust_recommendations = []
        if active_days < 4:
            adjust_recommendations.append("Increase consistency: aim for 4 study days/week (even 15 minutes each).")
        if avg_minutes_per_session < 10:
            adjust_recommendations.append("Increase depth: extend sessions to 15–25 minutes and add a short recap at the end.")
        if preferred_study_time != 'n/a':
            adjust_recommendations.append(f"Schedule your hardest topic during your preferred window: {preferred_study_time}.")
        if not adjust_recommendations:
            adjust_recommendations.append("Keep your current cadence and add more practice questions to improve retention.")

    # Progress by course
    course_progress = []
    for enrollment in enrollments:
        course_progress.append({
            'course': enrollment.course,
            'progress': enrollment.progress_percentage,
            'completed': enrollment.completed,
        })
    course_progress.sort(key=lambda item: item['progress'])

    # Topic-specific time analysis (topic mapped to course)
    selected_topic_id = request.GET.get('topic') or request.POST.get('topic')
    topic_options = [
        {'id': e.course.id, 'title': e.course.title}
        for e in enrollments
    ]
    selected_enrollment = None
    if selected_topic_id:
        selected_enrollment = enrollments.filter(course_id=selected_topic_id).first()
    if not selected_enrollment:
        selected_enrollment = enrollments.first()

    topic_time_analysis = None
    topic_questions = []
    notes_based_quiz = []
    topic_video_recommendations = []
    topic_answer_result = None
    topic_answers = {'answer_1': '', 'answer_2': '', 'answer_3': ''}
    has_study_activity = progress_records.filter(time_spent__gt=0).exists()
    if selected_enrollment:
        topic_course = selected_enrollment.course
        topic_progress = progress_records.filter(enrollment=selected_enrollment)
        actual_seconds = topic_progress.aggregate(total=Sum('time_spent'))['total'] or 0

        # Expected time from lesson duration metadata (in minutes).
        lesson_durations = topic_course.modules.values_list('lessons__duration_minutes', flat=True)
        expected_seconds = sum([(d or 15) * 60 for d in lesson_durations if d is not None]) or 0
        if expected_seconds == 0:
            # Fallback: baseline expectation when durations are not configured.
            lesson_count = topic_course.total_lessons or 1
            expected_seconds = lesson_count * 15 * 60

        time_ratio = (actual_seconds / expected_seconds) if expected_seconds else 0
        if actual_seconds <= 0:
            pace_status = "not_started"
            pace_message = "You have not studied this topic yet. Not yet studying to get recommendations."
        elif time_ratio < 0.4:
            pace_status = "too_fast"
            pace_message = "Very quick pass detected. Slow down and revisit key concepts before moving forward."
        elif time_ratio < 0.75:
            pace_status = "fast"
            pace_message = "You are moving a bit fast. Add one short recap and one practice question per lesson."
        elif time_ratio <= 1.5:
            pace_status = "adequate"
            pace_message = "Good learning pace. Your study time is in the expected range for understanding."
        else:
            pace_status = "deep"
            pace_message = "Great depth of study time. Focus now on accuracy and retention checks."

        topic_time_analysis = {
            'topic': topic_course.title,
            'actual_minutes': round(actual_seconds / 60, 1),
            'expected_minutes': round(expected_seconds / 60, 1),
            'time_ratio': round(time_ratio * 100, 1),
            'pace_status': pace_status,
            'pace_message': pace_message,
        }

        if actual_seconds > 0:
            lesson_titles = list(
                topic_progress.values_list('lesson__title', flat=True).distinct()[:3]
            )
            anchor = lesson_titles[0] if lesson_titles else topic_course.title
            topic_questions = [
                f"Explain the core concept of '{anchor}' in your own words.",
                f"What is one real example where {topic_course.title} is applied?",
                f"Solve one practice task from {topic_course.title} and explain each step."
            ]

        # Access learner notes/content from lessons in this topic and generate quiz.
        topic_lessons = topic_course.modules.prefetch_related('lessons').all()
        covered_lessons = []
        for module in topic_lessons:
            for lesson in module.lessons.all():
                covered_lessons.append(lesson)

        note_lessons = []
        for lesson in covered_lessons:
            title_text = (lesson.title or "").lower()
            has_note_title = "note" in title_text or "summary" in title_text
            has_note_content = bool((lesson.content or "").strip())
            if has_note_title or has_note_content:
                note_lessons.append(lesson)
        if not note_lessons:
            note_lessons = covered_lessons[:5]

        if actual_seconds > 0:
            for lesson in note_lessons[:5]:
                snippet = (lesson.content or "").strip()
                snippet = snippet.replace("\n", " ")
                concept_hint = snippet[:120] + "..." if len(snippet) > 120 else snippet
                notes_based_quiz.append({
                    'topic': topic_course.title,
                    'lesson': lesson.title,
                    'question': f"From your notes on '{lesson.title}', explain the main idea and one practical use.",
                    'follow_up': f"What key point from this note can be confusing, and how would you clarify it?",
                    'hint': concept_hint or "Review this lesson note and summarize it first."
                })

        # Video recommender on same topic
        if actual_seconds > 0:
            for lesson in covered_lessons[:8]:
                if lesson.video_url:
                    topic_video_recommendations.append({
                        'title': lesson.title,
                        'url': lesson.video_url,
                        'source': 'Course video'
                    })
            if len(topic_video_recommendations) < 4:
                topic_slug = topic_course.title.replace(" ", "+")
                topic_video_recommendations.extend([
                    {
                        'title': f"YouTube explanation for {topic_course.title}",
                        'url': f'https://www.youtube.com/results?search_query={topic_slug}+concept+explained',
                        'source': 'YouTube'
                    },
                    {
                        'title': f"YouTube practice for {topic_course.title}",
                        'url': f'https://www.youtube.com/results?search_query={topic_slug}+practice+questions',
                        'source': 'YouTube'
                    },
                    {
                        'title': f'Khan Academy resources for {topic_course.title}',
                        'url': f'https://www.khanacademy.org/search?page_search_query={topic_slug}',
                        'source': 'Khan Academy'
                    },
                ])
            topic_video_recommendations = topic_video_recommendations[:5]

        # Persist generated quiz in DB when requested.
        if request.method == 'POST' and request.POST.get('action') == 'generate_topic_quiz':
            if actual_seconds <= 0:
                messages.warning(request, "Study this topic first to generate recommendation quiz content.")
                return redirect(f"/recommendations/?topic={topic_course.id}")
            if not note_lessons:
                messages.warning(request, "No lesson notes found for this topic. Add notes first.")
                return redirect(f"/recommendations/?topic={topic_course.id}")

            target_lesson = note_lessons[0]
            quiz_title = f"{topic_course.title} - Notes Quiz"
            quiz = Quiz.objects.create(
                lesson=target_lesson,
                title=quiz_title,
                description="Auto-generated quiz from learner topic notes.",
                difficulty='medium',
                passing_score=70,
                total_points=min(len(note_lessons[:5]) * 10, 100),
                time_limit_minutes=15,
                is_graded=True,
                order=999
            )

            for index, lesson in enumerate(note_lessons[:5], start=1):
                question = Question.objects.create(
                    quiz=quiz,
                    question_type='multiple_choice',
                    question_text=f"Which statement best reflects the main concept in '{lesson.title}'?",
                    instructions="Select the best summary based on your notes.",
                    points=10,
                    order=index - 1,
                    explanation=f"Review your notes for '{lesson.title}' and connect concept to application."
                )

                QuestionChoice.objects.create(
                    question=question,
                    choice_text=f"It explains key ideas and practical use of {lesson.title}.",
                    is_correct=True,
                    order=0
                )
                QuestionChoice.objects.create(
                    question=question,
                    choice_text=f"It is unrelated to the core concepts of {lesson.title}.",
                    is_correct=False,
                    order=1
                )
                QuestionChoice.objects.create(
                    question=question,
                    choice_text=f"It only defines terms and does not apply them.",
                    is_correct=False,
                    order=2
                )
                QuestionChoice.objects.create(
                    question=question,
                    choice_text=f"It focuses on a different topic outside this lesson.",
                    is_correct=False,
                    order=3
                )

            messages.success(
                request,
                f"Quiz generated successfully: '{quiz.title}' with {quiz.question_count} questions."
            )
            return redirect(f"/recommendations/?topic={topic_course.id}")

        if request.method == 'POST' and request.POST.get('action') == 'submit_topic_answers' and actual_seconds > 0:
            topic_answers = {
                'answer_1': (request.POST.get('answer_1') or '').strip(),
                'answer_2': (request.POST.get('answer_2') or '').strip(),
                'answer_3': (request.POST.get('answer_3') or '').strip(),
            }
            topic_keywords = _extract_keywords_from_lessons(covered_lessons)

            # Length normalization: reward clarity, not just short answers.
            a1_len = len(_tokenize(topic_answers['answer_1']))
            a2_len = len(_tokenize(topic_answers['answer_2']))
            a3_len = len(_tokenize(topic_answers['answer_3']))
            length_score_1 = min(a1_len / 120.0, 1.0)
            length_score_2 = min(a2_len / 120.0, 1.0)
            length_score_3 = min(a3_len / 140.0, 1.0)

            overlap_1 = _overlap_score(topic_answers['answer_1'], topic_keywords)
            overlap_2 = _overlap_score(topic_answers['answer_2'], topic_keywords)
            overlap_3 = _overlap_score(topic_answers['answer_3'], topic_keywords)

            structure_3 = _structure_steps_score(topic_answers['answer_3'])
            example_signal_2 = _example_signal_score(topic_answers['answer_2'])

            # Heuristic per-question scoring (0..100).
            a1_score = round(100 * ((0.70 * overlap_1) + (0.30 * length_score_1)), 1)
            a2_score = round(100 * ((0.55 * overlap_2) + (0.25 * example_signal_2) + (0.20 * length_score_2)), 1)
            a3_score = round(100 * ((0.50 * overlap_3) + (0.30 * structure_3) + (0.20 * length_score_3)), 1)

            understanding_pct = round((a1_score + a2_score + a3_score) / 3.0, 1)
            if understanding_pct >= 75:
                level = "strong"
                comment = "Strong understanding shown. Your answers capture key ideas and apply them clearly."
            elif understanding_pct >= 50:
                level = "developing"
                comment = "Understanding is developing. Strengthen missing key concepts and add more concrete examples/steps."
            else:
                level = "needs_support"
                comment = "You need more support on this topic. Revisit the lesson and answer again with more key terms and structure."

            # Identify a few missing keywords for actionable feedback.
            missing_feedback_terms = []
            if topic_keywords:
                for key in list(topic_keywords)[:25]:
                    # Collect only a small sample; ordering is arbitrary.
                    missing_feedback_terms.append(key)
                    if len(missing_feedback_terms) >= 8:
                        break

            per_answer = [
                {
                    'key': 'answer_1',
                    'label': 'Core Concept',
                    'score': a1_score,
                    'comment': (
                        "Good concept coverage." if a1_score >= 70
                        else ("Partially covered. Add more topic key terms and explain in your own words."
                              if a1_score >= 45
                              else "Missing several key terms. Re-read the lesson and try again.")
                    ),
                },
                {
                    'key': 'answer_2',
                    'label': 'Real Example',
                    'score': a2_score,
                    'comment': (
                        "Example is clear and relevant." if a2_score >= 70
                        else ("Add a more practical scenario and connect it to the topic keywords."
                              if a2_score >= 45
                              else "Example is too vague. Use a specific real-world or practical case.")
                    ),
                },
                {
                    'key': 'answer_3',
                    'label': 'Steps / Practice Task',
                    'score': a3_score,
                    'comment': (
                        "Your steps are well structured." if a3_score >= 70
                        else ("Improve step-by-step order (first/next/then/finally) and restate the key ideas."
                              if a3_score >= 45
                              else "Add clearer steps and reasoning, and include the key topic terms while solving.")
                    ),
                },
            ]

            pace_hint = topic_time_analysis.get('pace_message') if topic_time_analysis else ""
            topic_answer_result = {
                'score': understanding_pct,
                'level': level,
                'comment': comment,
                'pace_hint': pace_hint,
                'details': per_answer,
                'missing_terms_sample': missing_feedback_terms,
            }

    # Weak area analysis: incorrect quiz answers + high time spent
    weak_area_scores = Counter()
    if has_study_activity:
        for ans in answers:
            if ans.is_correct is False:
                topic = ans.quiz_attempt.quiz.lesson.module.course.title
                weak_area_scores[topic] += 2

        slow_lessons = progress_records.filter(completed=False, time_spent__gte=600)
        for record in slow_lessons:
            weak_area_scores[record.lesson.module.course.title] += 1

    weak_areas = weak_area_scores.most_common(5) if has_study_activity else []

    # Topic-based recommendation questions for coverage + remediation
    recommendation_questions = []
    if has_study_activity:
        for topic, _score in weak_areas[:3]:
            recommendation_questions.append({
                'topic': topic,
                'questions': [
                    f"What are the 3 key concepts you learned in {topic}?",
                    f"Which part of {topic} do you still find difficult and why?",
                    f"Solve one small practice problem from {topic} and explain your steps."
                ]
            })

    # Additional recommendations based on covered topics
    topic_recommendations = []
    if has_study_activity:
        covered_topics = [item[0] for item in interaction_topics[:3]]
        for topic in covered_topics:
            topic_recommendations.append(
                f"Watch one video lesson on {topic} and complete a short self-test after it."
            )

    avg_quiz_score = quiz_attempts.aggregate(avg=Avg('percentage'))['avg'] or 0

    context = {
        'interaction_topics': interaction_topics,
        'course_progress': course_progress,
        'study_habits': {
            'active_days': active_days,
            'avg_minutes_per_session': avg_minutes_per_session,
            'preferred_study_time': preferred_study_time,
            'total_hours_14d': round(total_time / 3600, 1),
        },
        'student_analysis': {
            'preferred_time': preferred_study_time,
            'study_nature': study_nature,
            'interest_areas': (enrolled_interest_areas + interaction_interest_areas)[:6],
            'adjustments': adjust_recommendations[:5],
        },
        'habit_suggestions': habit_based_suggestions(user),
        'weak_areas': weak_areas,
        'recommendation_questions': recommendation_questions,
        'topic_recommendations': topic_recommendations,
        'avg_quiz_score': round(avg_quiz_score, 1),
        'topic_options': topic_options,
        'selected_topic_id': int(selected_enrollment.course.id) if selected_enrollment else None,
        'topic_time_analysis': topic_time_analysis,
        'topic_questions': topic_questions,
        'topic_answers': topic_answers,
        'topic_answer_result': topic_answer_result,
        'notes_based_quiz': notes_based_quiz,
        'topic_video_recommendations': topic_video_recommendations,
        'has_study_activity': has_study_activity,
    }
    return render(request, 'learner/recommendations.html', context)
