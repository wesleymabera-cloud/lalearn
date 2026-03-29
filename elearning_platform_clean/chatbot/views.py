import json
import re
from datetime import timedelta
from rest_framework import viewsets, status
from rest_framework.decorators import action, api_view
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.utils import timezone

from core.models import User, Activity
from courses.models import Course
from learning.models import Enrollment
from .models import ChatSession, ChatMessage, ChatbotKnowledge, LearningRecommendation
from .serializers import (
    ChatSessionSerializer, ChatMessageSerializer, ChatRequestSerializer,
    ChatbotKnowledgeSerializer, LearningRecommendationSerializer
)
from .recommendation_utils import (
    get_resources_for_category, get_recommendations_with_resources,
    get_resources_for_enrolled_courses, generate_recommendations_for_user
)


class ChatSessionViewSet(viewsets.ModelViewSet):
    """ViewSet for chat sessions"""
    serializer_class = ChatSessionSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        return ChatSession.objects.filter(user=self.request.user)
    
    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class ChatbotViewSet(viewsets.ViewSet):
    """ViewSet for chatbot interactions"""
    permission_classes = [IsAuthenticated]
    
    @action(detail=False, methods=['post'])
    def chat(self, request):
        """Send a message to the chatbot and get a response"""
        serializer = ChatRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        message = serializer.validated_data['message']
        session_id = serializer.validated_data.get('session_id')
        
        user = request.user
        
        # Get or create session
        if session_id:
            try:
                session = ChatSession.objects.get(id=session_id, user=user)
            except ChatSession.DoesNotExist:
                session = ChatSession.objects.create(user=user, title=message[:50])
        else:
            session = ChatSession.objects.create(user=user, title=message[:50])
        
        # Save user message
        ChatMessage.objects.create(session=session, role='user', content=message)
        
        # Generate response
        response_text, recommendations = self.generate_response(user, message, session=session)
        
        # Generate learner-habit notification as a separate API field
        habit_notification = self.build_habit_notification(user)
        
        # Save assistant response
        ChatMessage.objects.create(session=session, role='assistant', content=response_text)
        
        # Update session title if first message
        if session.messages.count() == 2:
            session.title = message[:50]
            session.save()
        
        # Log activity
        Activity.objects.create(
            user=user,
            activity_type='chatbot',
            description=f'Chatbot interaction: {message[:100]}'
        )
        
        return Response({
            'response': response_text,
            'session_id': session.id,
            'recommendations': recommendations,
            'habit_notification': habit_notification
        })
    
    def generate_response(self, user, message, session=None):
        """Generate a response based on user message and context"""
        message_lower = message.lower()
        recommendations = []
        
        try:
            # Get user's enrollments for context
            enrollments = Enrollment.objects.filter(user=user).select_related('course')
            enrolled_courses = [e.course for e in enrollments]
            
            # Check knowledge base first
            knowledge_response = self.check_knowledge_base(message)
            if knowledge_response:
                return knowledge_response, recommendations
            
            # If the previous assistant message asked diagnostic questions, treat this
            # user message as the answer and provide adapted recommendations.
            pending_topic = self.get_pending_diagnostic_topic(session)
            if pending_topic:
                return self.handle_diagnostic_answer(
                    user=user,
                    message=message,
                    enrolled_courses=enrolled_courses,
                    topic=pending_topic
                )

            # If the previous assistant message asked for subject/detail clarification
            # for a "What is X?" question, treat this user message as that clarification.
            pending_explain = self.get_pending_explain_topic(session)
            if pending_explain:
                return self.handle_explain_followup(
                    user=user,
                    message=message,
                    enrolled_courses=enrolled_courses,
                    topic=pending_explain
                )
            
            # Check for MORE SPECIFIC queries first (before generic ones)
            # Recommendation queries (MORE SPECIFIC - check before generic course)
            if any(word in message_lower for word in ['recommend', 'suggest', 'recommendation']):
                return self.handle_recommendation_query(user, message, enrolled_courses)
            
            # Progress-related queries (SPECIFIC)
            if any(word in message_lower for word in ['progress', 'completion', 'complete', 'done']):
                return self.handle_progress_query(user, enrolled_courses)
            
            # Online learning links query (SPECIFIC)
            if any(word in message_lower for word in ['link', 'links', 'resource', 'resources', 'platform']):
                return self.handle_learning_resources_query(user, enrolled_courses)
            
            # Help queries (SPECIFIC)
            if any(word in message_lower for word in ['help', 'how to', 'how', 'guide', 'assist', 'support']):
                return self.handle_help_query(message)
            
            # Course-related queries (LESS SPECIFIC - check after more specific ones)
            if any(word in message_lower for word in ['course', 'courses', 'learn', 'study', 'class', 'subject']):
                return self.handle_course_query(user, message, enrolled_courses)
            
            # General question handler (catch-all for any question)
            return self.handle_general_question(user, message, enrolled_courses)
        except Exception as e:
            print(f"Error generating response: {str(e)}")
            return f"I encountered an error processing your request: {str(e)}. Please try again.", []
    
    def build_habit_notification(self, user):
        """Generate a short learner-habit notification message."""
        since = timezone.now() - timedelta(days=14)
        recent_progress = (
            Enrollment.objects
            .filter(user=user)
            .values_list('lesson_progress__last_accessed', 'lesson_progress__time_spent')
        )
        
        sessions = [
            (last_accessed, time_spent)
            for last_accessed, time_spent in recent_progress
            if last_accessed and last_accessed >= since
        ]
        if not sessions:
            return "🔔 Habit Insight: Start a 15-minute study block today to build consistency."
        
        active_days = len({dt.date() for dt, _ in sessions})
        avg_minutes = round(sum((ts or 0) for _, ts in sessions) / max(len(sessions), 1) / 60, 1)
        
        hour_buckets = {'morning': 0, 'afternoon': 0, 'evening': 0, 'night': 0}
        for dt, _ in sessions:
            hour = dt.hour
            if 5 <= hour < 12:
                hour_buckets['morning'] += 1
            elif 12 <= hour < 17:
                hour_buckets['afternoon'] += 1
            elif 17 <= hour < 22:
                hour_buckets['evening'] += 1
            else:
                hour_buckets['night'] += 1
        preferred_time = max(hour_buckets, key=hour_buckets.get)
        
        if active_days >= 8:
            cadence = "great consistency"
        elif active_days >= 4:
            cadence = "steady progress"
        else:
            cadence = "needs more consistency"
        
        return (
            f"🔔 Habit Insight: You studied on {active_days} day(s) in the last 14 days "
            f"with ~{avg_minutes} min/session. Your strongest learning window is {preferred_time}. "
            f"Current habit trend: {cadence}."
        )
    
    def get_pending_diagnostic_topic(self, session):
        """Return pending topic if previous assistant message requested diagnostics."""
        if not session:
            return None
        recent_messages = list(session.messages.order_by('-created_at')[:4])
        for msg in recent_messages:
            if msg.role != 'assistant':
                continue
            if "Quick check before I recommend" in msg.content:
                match = re.search(r"Topic focus:\s*(.+)", msg.content)
                return match.group(1).strip() if match else "this topic"
            # Stop early if we reached an older assistant answer unrelated to diagnostics
            break
        return None

    def get_pending_explain_topic(self, session):
        """Return topic if previous assistant message requested explain-clarification."""
        if not session:
            return None
        recent_messages = list(session.messages.order_by('-created_at')[:6])
        for msg in recent_messages:
            if msg.role != 'assistant':
                continue
            if "Share one more detail so I can explain precisely" in msg.content:
                match = re.search(r"\*\*About\s+(.+?)\*\*", msg.content)
                if match:
                    return match.group(1).strip().strip('"').strip("'").strip('?').strip()
                # Fallback: try to parse "About X" without markdown
                match2 = re.search(r"About\s+(.+?)\n", msg.content)
                return match2.group(1).strip() if match2 else "this topic"
            break
        return None

    def handle_explain_followup(self, user, message, enrolled_courses, topic):
        """Continue an explanation after the user clarifies subject/detail."""
        msg = (message or "").strip().lower()
        prefer = None
        if msg in {"science", "math", "programming"}:
            prefer = msg
        detail = "simple" if "simple" in msg else ("detailed" if "detail" in msg else None)

        # Reuse the "what is" explainer path by synthesizing a message.
        synthetic = f"what is {topic}"
        response, recs = self.handle_general_question(user, synthetic, enrolled_courses)
        if detail == "detailed" and "Share one more detail" in response:
            # If we still couldn't explain, don't loop endlessly—give a safe generic answer.
            return f"Tell me the exact term you mean by '{topic}' and I’ll explain it in {prefer or 'a clear'} way.", []
        return response, recs
    
    def extract_topic_from_message(self, message, enrolled_courses):
        """Infer topic keyword for diagnostic + recommendation."""
        cleaned = message.lower()
        cleaned = re.sub(r'[^a-z0-9\s]', ' ', cleaned)
        stop_words = {
            'recommend', 'recommendation', 'suggest', 'course', 'courses', 'video',
            'videos', 'about', 'for', 'on', 'the', 'a', 'an', 'me', 'please', 'to'
        }
        tokens = [t for t in cleaned.split() if len(t) > 2 and t not in stop_words]
        if tokens:
            return " ".join(tokens[:3])
        
        if enrolled_courses:
            course = enrolled_courses[0]
            if course.category and course.category.name:
                return course.category.name
            return course.title
        return "your learning topic"
    
    def get_diagnostic_questions(self, topic):
        """Return a short set of diagnostic questions."""
        return [
            f"1) In one sentence, what do you already understand about {topic}?",
            "2) Which part feels hardest right now?",
            "3) Rate your confidence from 1-5 and share one example you can solve."
        ]
    
    def infer_understanding_level(self, message):
        """Heuristic understanding level from user's diagnostic answer."""
        message_lower = message.lower()
        if any(k in message_lower for k in ['advanced', 'optimize', 'architecture', 'tradeoff', 'confident 5', 'confident: 5']):
            return 'advanced'
        if any(k in message_lower for k in ['beginner', 'confused', "don't understand", 'hard', 'stuck', 'confident 1', 'confident 2']):
            return 'beginner'
        return 'intermediate'
    
    def get_topic_video_recommendations(self, topic, user, level='intermediate'):
        """Build video-first recommendations for the same topic."""
        enrolled_ids = Enrollment.objects.filter(user=user).values_list('course_id', flat=True)
        matching_courses = Course.objects.filter(
            status='published',
            title__icontains=topic
        ).exclude(id__in=enrolled_ids)[:2]
        
        recs = []
        # Strong same-topic video suggestions
        recs.append({
            'title': f'YouTube: {topic} {"beginner" if level == "beginner" else "tutorial"}',
            'url': f'https://www.youtube.com/results?search_query={topic.replace(" ", "+")}+{"beginner" if level == "beginner" else "tutorial"}',
            'description': 'Video walkthroughs focused on the same topic.'
        })
        recs.append({
            'title': f'Khan Academy: {topic}',
            'url': f'https://www.khanacademy.org/search?page_search_query={topic.replace(" ", "+")}',
            'description': 'Structured topic explanations with guided practice.'
        })
        
        for course in matching_courses:
            if course.preview_video:
                recs.append({
                    'title': f'{course.title} preview video',
                    'url': course.preview_video,
                    'description': 'Course preview focused on related content.'
                })
        
        return recs[:4]
    
    def handle_diagnostic_answer(self, user, message, enrolled_courses, topic):
        """Use diagnostic answer to return adapted recommendations."""
        level = self.infer_understanding_level(message)
        videos = self.get_topic_video_recommendations(topic, user, level=level)
        
        level_message = {
            'beginner': "I see foundational gaps, so I’m recommending beginner-friendly explainers first.",
            'intermediate': "You have a base understanding, so I’m recommending mixed concept + practice videos.",
            'advanced': "You seem comfortable, so I’m recommending advanced and application-focused videos."
        }[level]
        
        response = (
            f"Thanks for sharing your understanding of **{topic}**.\n\n"
            f"{level_message}\n\n"
            "🎥 **Recommended videos on the same content:**\n"
        )
        for idx, item in enumerate(videos, 1):
            response += f"\n{idx}. **{item['title']}**\n   🌐 {item['url']}\n   {item['description']}\n"
        
        recommendations = [{
            'title': item['title'],
            'relevance': 0.9 if idx == 1 else 0.8,
            'resources': [item]
        } for idx, item in enumerate(videos, 1)]
        
        return response, recommendations
    
    def check_knowledge_base(self, message):
        """Check if the message matches any knowledge base entries"""
        message_words = set(re.findall(r'\w+', message.lower()))
        
        knowledge_entries = ChatbotKnowledge.objects.filter(is_active=True)
        
        for entry in knowledge_entries:
            keywords = entry.keywords if isinstance(entry.keywords, list) else []
            if keywords:
                keyword_set = set(k.lower() for k in keywords)
                if message_words & keyword_set:
                    return entry.content
        
        return None
    
    def handle_learning_resources_query(self, user, enrolled_courses):
        """Handle queries for online learning links and resources"""
        response = "🔗 **Recommended Online Learning Resources:**\n\n"
        
        if not enrolled_courses:
            # If no enrolled courses, provide general resources
            from .recommendation_utils import CATEGORY_RESOURCE_MAPPING
            all_resources = CATEGORY_RESOURCE_MAPPING['default']
            response += "Here are some popular learning platforms for you:\n\n"
        else:
            # Get resources related to user's enrolled courses
            resources_by_category = get_resources_for_enrolled_courses(user)
            all_resources = []
            
            response += f"Based on your {len(enrolled_courses)} enrolled course(s), here are relevant learning resources:\n\n"
            
            # Collect resources from all categories
            seen_urls = set()
            for category, data in resources_by_category.items():
                all_resources.extend(data.get('resources', []))
        
        # Add resources to response (limit to 5)
        seen_urls = set()
        resource_count = 0
        
        for resource in all_resources:
            if isinstance(resource, dict) and resource.get('url') not in seen_urls and resource_count < 5:
                title = resource.get('title', 'Resource')
                url = resource.get('url', '#')
                description = resource.get('description', 'Learning resource')
                
                response += f"{resource_count + 1}. **{title}**\n"
                response += f"   🌐 {url}\n"
                response += f"   {description}\n\n"
                
                seen_urls.add(url)
                resource_count += 1
        
        if resource_count == 0:
            response += "No specific resources found. Check out Coursera, edX, Khan Academy, or Udemy for comprehensive learning content!"
        
        return response, []
    
    def handle_course_query(self, user, message, enrolled_courses):
        """Handle course-related queries with recommendations and resources"""
        all_courses = Course.objects.filter(status='published')
        message_lower = message.lower()

        # "Missing courses" query: courses the user is not enrolled in yet
        if any(word in message_lower for word in ['missing', 'not enrolled', 'haven’t enrolled', "havent enrolled"]):
            enrolled_ids = Enrollment.objects.filter(user=user).values_list('course_id', flat=True)
            if not enrolled_courses:
                missing = all_courses.exclude(id__in=enrolled_ids)[:8]
                if not missing:
                    return "I couldn't find any published courses right now.", []
                course_list = '\n'.join([f"- 📚 {c.title} ({c.difficulty})" for c in missing])
                return (
                    "You’re not enrolled in any courses yet. Here are some courses you can start with:\n"
                    f"{course_list}\n\n"
                    "Tell me what topic you want (e.g. maths / science / programming) and I’ll narrow it down."
                ), []

            # Prefer courses in the same categories as enrolled courses
            enrolled_category_ids = [
                c.category_id for c in enrolled_courses if getattr(c, 'category_id', None)
            ]
            qs = all_courses.exclude(id__in=enrolled_ids)
            if enrolled_category_ids:
                qs = qs.filter(category_id__in=enrolled_category_ids)
            missing = qs[:8]
            if not missing:
                # Fallback: show any other published courses not enrolled
                missing = all_courses.exclude(id__in=enrolled_ids)[:8]

            if not missing:
                return "Looks like you’re enrolled in all currently published courses.", []

            course_list = '\n'.join([f"- 📚 {c.title} ({c.difficulty})" for c in missing])
            return (
                "Here are courses you’re **missing** (not enrolled in yet), based on your current enrollments:\n"
                f"{course_list}\n\n"
                "If you tell me which one you want next, I can recommend the best starting order."
            ), []
        
        # Check for enrolled courses query
        if any(word in message_lower for word in ['enrolled', 'my', 'taking', 'currently', 'login']):
            if enrolled_courses:
                course_list = '\n'.join([f"- 📚 {c.title}" for c in enrolled_courses])
                response = f"You are enrolled in {len(enrolled_courses)} course(s):\n{course_list}"
                
                # Add learning resources for enrolled courses
                response += "\n\n🔗 **Recommended Learning Resources for Your Courses:**"
                resources_by_category = get_resources_for_enrolled_courses(user)
                
                seen_urls = set()
                resource_count = 0
                for category, data in resources_by_category.items():
                    for resource in data.get('resources', [])[:2]:  # Top 2 per category
                        if resource.get('url') not in seen_urls and resource_count < 5:
                            response += f"\n- **{resource.get('title')}**: {resource.get('description')}"
                            response += f" ({resource.get('url')})"
                            seen_urls.add(resource.get('url'))
                            resource_count += 1
                
                return response, []
            return "You haven't enrolled in any courses yet. Would you like me to recommend some courses?", []
        
        # Check for available courses query
        if any(word in message_lower for word in ['available', 'all', 'list', 'show', 'browse']):
            course_list = '\n'.join([f"- 📚 {c.title} ({c.difficulty})" for c in all_courses[:5]])
            response = f"Here are some available courses:\n{course_list}\n\nWould you like more details about any specific course?"
            
            # Add general resources
            response += "\n\n🔗 **Popular Learning Platforms:**"
            from .recommendation_utils import CATEGORY_RESOURCE_MAPPING
            default_resources = CATEGORY_RESOURCE_MAPPING['default'][:3]
            for i, resource in enumerate(default_resources, 1):
                response += f"\n{i}. **{resource['title']}**: {resource['description']}"
            
            return response, []
        
        # Default: show available courses or ask for more info
        if all_courses.exists():
            course_list = '\n'.join([f"- 📚 {c.title}" for c in all_courses[:5]])
            response = f"📚 **Available Courses:**\n{course_list}\n\nWould you like to:\n- Enroll in a course?\n- Learn about a specific course?\n- See your enrolled courses?"
            return response, []
        
        return "I can help you with course-related questions. Ask me about available courses or your learning progress!", []
    
    def handle_progress_query(self, user, enrolled_courses):
        """Handle progress-related queries and suggest next steps"""
        if not enrolled_courses:
            return "You haven't enrolled in any courses yet. Your progress will be tracked once you start learning.", []
        
        progress_info = []
        completed_courses = []
        
        for enrollment in Enrollment.objects.filter(user=user).select_related('course'):
            progress = enrollment.progress_percentage
            if enrollment.completed:
                status = "✅ Completed"
                completed_courses.append(enrollment.course)
            else:
                status = f"📊 {progress}% complete"
            progress_info.append(f"- {enrollment.course.title}: {status}")
        
        response = "Here's your learning progress:\n" + "\n".join(progress_info)
        
        # Automatically suggest next courses based on completed courses
        recommendations = []
        if completed_courses:
            auto_recs = LearningRecommendation.objects.filter(
                user=user,
                recommendation_type='course',
                is_dismissed=False
            ).select_related('course__category')[:3]
            
            if auto_recs.exists():
                response += "\n\n🎯 **Personalized Recommendations Based on Your Progress:**"
                for rec in auto_recs:
                    course_title = rec.course_id and Course.objects.filter(id=rec.course_id).values_list('title', flat=True).first()
                    if course_title:
                        response += f"\n- {course_title}: {rec.description[:80]}..."
                        recommendations.append({
                            'id': rec.id,
                            'title': course_title,
                            'course_id': rec.course_id,
                            'relevance': rec.relevance_score
                        })
        
        return response, recommendations
    
    def handle_recommendation_query(self, user, message, enrolled_courses):
        """Handle recommendation queries with AI-generated suggestions and external resources"""
        topic = self.extract_topic_from_message(message, enrolled_courses)
        questions = self.get_diagnostic_questions(topic)
        diagnostic_prompt = (
            "Quick check before I recommend the best resources for you.\n"
            f"Topic focus: {topic}\n\n"
            "Please answer these first questions so I can personalize your path:\n"
            f"- {questions[0]}\n"
            f"- {questions[1]}\n"
            f"- {questions[2]}\n\n"
            "After your reply, I will give recommendations (including videos on the same topic)."
        )
        return diagnostic_prompt, []
        
        enrolled_ids = [c.id for c in enrolled_courses]
        
        # Generate recommendations for user if none exist
        if not LearningRecommendation.objects.filter(user=user, is_dismissed=False).exists():
            generate_recommendations_for_user(user, limit=3)
        
        # Get AI-generated recommendations based on enrolled courses
        ai_recommendations = LearningRecommendation.objects.filter(
            user=user,
            recommendation_type='course',
            is_dismissed=False
        ).order_by('-relevance_score')[:3]
        
        recommendations = []
        external_resources = []
        response = ""
        
        if ai_recommendations.exists():
            response = "🤖 **AI-Powered Recommendations Based on Your Learning:**\n\n"
            
            for rec in ai_recommendations:
                if rec.course_id:
                    course = Course.objects.filter(id=rec.course_id).first()
                    if course:
                        response += f"📚 **{course.title}** (Relevance: {int(rec.relevance_score * 100)}%)\n"
                        response += f"   {rec.description}\n\n"
                        
                        # Collect external resources from this recommendation
                        if rec.external_resources:
                            external_resources.extend(rec.external_resources)
                        
                        recommendations.append({
                            'id': rec.id,
                            'title': course.title,
                            'course_id': course.id,
                            'relevance': rec.relevance_score,
                            'resources': rec.external_resources if rec.external_resources else []
                        })
            
            response += "These recommendations are based on your completed courses and learning interests!\n"
        else:
            # Fallback to general recommendations if no AI recommendations yet
            general_recommended = Course.objects.filter(
                status='published'
            ).exclude(id__in=enrolled_ids)[:3]
            
            if general_recommended:
                response = "Here are some courses we recommend for you:\n\n"
                for c in general_recommended:
                    response += f"📚 **{c.title}**\n"
                    response += f"   {c.description[:150]}...\n\n"
                    
                    # Get resources for this course's category
                    category_resources = []
                    if c.category:
                        category_resources = get_resources_for_category(c.category.name)
                        external_resources.extend(category_resources)
                    
                    recommendations.append({
                        'title': c.title,
                        'course_id': c.id,
                        'relevance': 0.5,
                        'resources': category_resources
                    })
            else:
                response = "You're all caught up! You've explored most of our courses. Check back soon for new content!"
        
        # Add external resources section if we have any
        if external_resources or enrolled_courses:
            response += "\n\n🔗 **Recommended Learning Resources for Your Topics:**\n"
            
            # Get unique resources and remove duplicates
            seen_urls = set()
            unique_resources = []
            for resource in external_resources:
                if isinstance(resource, dict) and resource.get('url') not in seen_urls:
                    unique_resources.append(resource)
                    seen_urls.add(resource.get('url'))
            
            # If not enough resources from recommendations, get from enrolled courses
            if len(unique_resources) < 5:
                resources_by_category = get_resources_for_enrolled_courses(user)
                for category, data in list(resources_by_category.items())[:2]:
                    for resource in data.get('resources', []):
                        if resource.get('url') not in seen_urls:
                            unique_resources.append(resource)
                            seen_urls.add(resource.get('url'))
            
            # Add top 5 resources to response
            for i, resource in enumerate(unique_resources[:5], 1):
                response += f"\n{i}. **{resource.get('title', 'Resource')}**\n"
                response += f"   🌐 {resource.get('url', '#')}\n"
                response += f"   {resource.get('description', 'Learning resource')}\n"
        
        return response, recommendations
    
    def handle_help_query(self, message):
        """Handle help-related queries"""
        help_topics = """I'm here to help you with your learning journey! Here's what I can assist with:

📚 **Courses**: Ask about available courses, your enrollments, or course details
📈 **Progress**: Check your learning progress and completion status
💡 **Recommendations**: Get personalized course recommendations based on your interests
🔗 **Learning Resources**: Get links to online learning platforms relevant to your courses
❓ **Questions**: Ask me anything about the platform and I'll help!

**Example questions you can ask:**
- "What courses do you recommend?"
- "What is my learning progress?"
- "Generate 5 online learning links for me"
- "Help me with my studies"
- "What are my enrolled courses?"

Just type your question and I'll do my best to help!
"""
        return help_topics, []
    
    def handle_general_question(self, user, message, enrolled_courses):
        """Handle general questions about learning, studying, or any topic"""
        message_lower = message.lower()
        
        # Main topic areas - elaborate on these when asked
        if any(word in message_lower for word in ['learning tip', 'study method', 'memory technique', 'study help']):
            response = """📚 **Learning Tips & Study Methods**

I can help you master different study techniques to improve your learning efficiency!

**1. ACTIVE LEARNING TECHNIQUES**
- Practice testing: Test yourself frequently without looking at notes
- Elaboration: Explain concepts in your own words
- Interleaving: Mix different topics and problem types
- Spaced repetition: Review material at increasing intervals

**2. MEMORY TECHNIQUES**
- **Mnemonics**: Create acronyms or phrases to remember info
- **Method of Loci**: Associate information with physical locations
- **Chunking**: Break information into smaller, manageable pieces
- **Association**: Link new information to existing knowledge
- **Visualization**: Create mental images of concepts

**3. ACTIVE NOTE-TAKING**
- Cornell Method: Divide page into notes, cues, and summary
- Mind Mapping: Create visual connections between concepts
- Outline Method: Organize by main points and sub-points
- Sketchnoting: Use drawings and visuals with text

**4. FOCUS & CONCENTRATION STRATEGIES**
- Pomodoro Technique: 25-min focus + 5-min break
- Single-tasking: Focus on one task at a time
- Eliminate distractions: Phone off, quiet space
- Environment optimization: Good lighting, comfortable temperature

**5. DIFFERENT LEARNING STYLES**
- Visual: Use diagrams, videos, color-coding
- Auditory: Explain aloud, listen to lectures, podcasts
- Reading/Writing: Take detailed notes, read textbooks
- Kinesthetic: Hands-on practice, real-world application

Which technique interests you? I can provide more details!"""
            return response, []
        
        if any(word in message_lower for word in ['motivation', 'procrastination', 'overcome', 'lazy', 'unmotivated']):
            response = """💪 **Motivation & Overcoming Procrastination**

**WHY PROCRASTINATION HAPPENS:**
- Fear of failure
- Perfectionism (waiting for perfect conditions)
- Task overwhelm (too big/complex)
- Low confidence
- Lack of clear goals

**STRATEGIES TO OVERCOME PROCRASTINATION:**

**1. BREAK IT DOWN**
- Divide large goals into tiny, manageable steps
- Create a checklist of small tasks
- Celebrate completing each small task

**2. THE 2-MINUTE RULE**
- If a task takes less than 2 minutes, do it now!
- Use this for quick wins to build momentum
- Builds a sense of accomplishment

**3. SET SPECIFIC, MEASURABLE GOALS**
- Instead of: "Learn Python"
- Say: "Complete 3 Python lessons by Thursday"
- Makes goals concrete and achievable

**4. ACCOUNTABILITY SYSTEMS**
- Study partner or group
- Tell someone about your goal
- Public commitment increases follow-through

**5. REWARD YOURSELF**
- Small rewards for completing tasks
- Creates positive association with learning
- Builds intrinsic motivation over time

**6. THE POMODORO TECHNIQUE**
- 25 minutes focused work
- 5 minutes break
- After 4 cycles, take longer 15-30 min break
- Makes tasks feel less overwhelming

**7. CHANGE YOUR ENVIRONMENT**
- Study in different location
- Eliminate phone/notifications
- Use website blockers (Freedom, Cold Turkey)
- Library, café, study hall

**8. IDENTIFY YOUR "WHY"**
- Connect learning to personal goals
- Link to bigger life vision
- Visualize success regularly

**9. START WITH INTEREST**
- Begin with topics you enjoy
- Build habits and momentum
- Gradually tackle harder material

**10. BE KIND TO YOURSELF**
- Perfectionism is procrastination's friend
- Progress > Perfection
- Learn from setbacks, don't dwell

What's stopping you from learning? Let's tackle it together!"""
            return response, []
        
        if any(word in message_lower for word in ['course guidance', 'finding course', 'course recommendation', 'learning path', 'course selection']):
            response = """🎯 **Course Guidance & Learning Paths**

**HOW TO CHOOSE THE RIGHT COURSE:**

**1. ASSESS YOUR CURRENT LEVEL**
- Beginner (no prior knowledge needed)
- Intermediate (basic understanding required)
- Advanced (extensive background needed)
- Match course difficulty to your level

**2. DEFINE YOUR GOALS**
- Career advancement? (IT, business, creative)
- Personal enrichment? (hobby, interest)
- Skill development? (specific technical skill)
- Different goals → different course types

**3. EVALUATE COURSE QUALITY**
- Check instructor credentials
- Read student reviews and ratings
- Preview course content/syllabus
- Look for active Q&A support
- Check course duration and commitment required

**4. POPULAR LEARNING PLATFORMS**
- **Coursera**: University-backed, certificates, wide variety
- **edX**: Harvard, MIT, Berkeley courses, high quality
- **Udemy**: Affordable, practical skills, huge catalog
- **Khan Academy**: Free, foundations, excellent explanations
- **Skillshare**: Creative skills, project-based
- **Pluralsight**: Tech/IT professional development
- **LinkedIn Learning**: Business & professional skills

**5. LEARNING PATH STRATEGIES**
- Foundation → Intermediate → Advanced
- Prerequisites: Check what skills you need first
- Create a sequence of courses
- Example: HTML → CSS → JavaScript → React

**6. TIME & COMMITMENT PLANNING**
- Self-paced vs scheduled courses
- Weekly time requirement
- Certification timeline
- Balance with other commitments

**7. RECOMMENDED LEARNING SEQUENCES**

**Programming Path**:
1. Fundamentals (Python or JavaScript)
2. Data structures & algorithms
3. Web development or specialization
4. Build projects

**Data Science Path**:
1. Statistics & Math basics
2. Python/R programming
3. Data analysis tools
4. Machine learning
5. Projects & portfolio

**Web Development Path**:
1. HTML, CSS, JavaScript
2. Frontend framework (React, Vue, Angular)
3. Backend development (Node.js, Django, etc.)
4. Full-stack project

**8. OUR PLATFORM COURSES**
We offer curated, high-quality courses. Ask me:
- "What courses do you recommend for [topic]?"
- "Show me beginner JavaScript courses"
- "What's next after Python?"

**9. CREATE YOUR LEARNING PLAN**
- Set specific milestones
- Schedule learning time
- Track progress
- Adjust as needed

Want help finding the right course path for your goals?"""
            return response, []
        
        if any(word in message_lower for word in ['resource', 'platform', 'tool', 'software', 'learning material']):
            response = """🔧 **Learning Resources, Tools & Platforms**

**ONLINE LEARNING PLATFORMS**

**General (Multiple Subjects)**:
- Coursera - University courses with certificates
- edX - MIT, Harvard, Berkeley courses
- Khan Academy - Free fundamentals
- Udemy - Affordable, wide variety
- Skillshare - Creative and practical skills
- LinkedIn Learning - Professional development
- MasterClass - Expert-taught courses

**Programming & Tech**:
- Codecademy - Interactive coding lessons
- LeetCode - Algorithm practice and interviews
- HackerRank - Coding challenges
- Treehouse - Web & app development
- Pluralsight - Professional IT training
- Frontend Masters - Advanced web courses

**Data Science & AI**:
- Kaggle - Datasets, competitions, learning
- Fast.ai - Practical deep learning
- DataCamp - Data science focused
- Coursera ML Specialization

**Languages**:
- Duolingo - Gamified language learning
- Babbel - Interactive language courses
- Rosetta Stone - Immersive learning
- Forvo - Pronunciation guide
- Language subreddits - Community learning

**PRODUCTIVITY & NOTE-TAKING**:
- Notion - All-in-one workspace
- Obsidian - Knowledge management
- Evernote - Note capture and organization
- OneNote - Microsoft's note-taking
- Roam Research - Knowledge graphs

**FOCUS & TIME MANAGEMENT**:
- Forest - Gamified focus timer
- Focus@Will - Concentration music
- Toggl - Time tracking
- Pomodone - Pomodoro timer
- Cold Turkey - Website blocker

**PRACTICE & QUIZ**:
- Anki - Spaced repetition flashcards
- Quizlet - Interactive study sets
- Memrise - Vocabulary and language
- Spaced Repetition - Science-based learning

**CODE & DEVELOPMENT**:
- GitHub - Code sharing and collaboration
- Stack Overflow - Q&A for programmers
- Dev.to - Developer community & articles
- Medium - Long-form tech articles

**COMMUNITY & SUPPORT**:
- Discord - Learning communities
- Reddit - Subreddits for every topic
- Study.com - Tutoring and Q&A
- Chegg - Textbook help and tutors

**YOUTUBE CHANNELS** (free tutorials):
- Programming: Traversy Media, Fireship, Kevin Powell
- Math: 3Blue1Brown, PatrickJMT
- Science: Kurzgesagt, Veritasium, PBS Space Time
- Languages: Easy Languages, Steve Kaufmann
- General: TED-Ed, Crash Course, Vox

**BOOKS & REFERENCES**:
- O'Reilly Online - Technical books
- MIT OpenCourseWare - Free academic materials
- Project Gutenberg - Free ebooks
- Google Scholar - Academic papers

**AI & RESEARCH**:
- Papers with Code - Research + implementations
- Hugging Face - AI models and datasets
- Google Colab - Free Python notebooks
- Kaggle Notebooks - Data science projects

**WHICH SHOULD YOU USE?**
- For formal credentials: Coursera, edX
- For practice: LeetCode, HackerRank
- For community: Discord, Reddit, Stack Overflow
- For notes: Notion, Obsidian
- For focus: Forest, Toggl
- For review: Anki, Quizlet
- For reference: YouTube, Medium, Dev.to

What type of resource are you looking for? I can give specific recommendations!"""
            return response, []
        
        if any(word in message_lower for word in ['time management', 'schedule', 'organize time', 'busy schedule']):
            response = """⏰ **Time Management for Effective Learning**

**THE PROBLEM:**
- Too many goals, too little time
- Distractions and interruptions
- Unclear priorities
- Task overwhelm
- Procrastination cycles

**TIME MANAGEMENT FRAMEWORKS**

**1. TIME BLOCKING**
- Assign specific time blocks for learning
- E.g., Monday 8-9am: Python, 9-10am: Math
- Treat learning blocks like appointments
- Don't reschedule without good reason
- Consistency builds habits

**2. POMODORO TECHNIQUE (25 mins focus)**
- Work 25 minutes with full focus
- 5-minute break
- After 4 cycles, 15-30 min long break
- Prevents burnout and maintains focus
- Great for building momentum

**3. EISENHOWER MATRIX (Priority Grid)**
- Urgent & Important: Do first
- Important but not urgent: Schedule it
- Urgent but not important: Delegate
- Neither: Eliminate
- Focus on important, not just urgent

**4. THE "2-HOUR" RULE**
- Study in 2-hour blocks with 15-min breaks
- Optimal for deep learning
- Longer than Pomodoro, prevents fatigue
- Give full attention during work blocks

**5. BATCH LEARNING**
- Group similar tasks together
- Reduces context-switching cost
- E.g., Math on Mondays, Writing on Tuesdays
- Brain efficiency increases 40%

**6. BACKWARDS PLANNING**
- Start with deadline (goal date)
- Work backwards to today
- Allocate specific time for each phase
- Ensure realistic timeline

**7. THE "ONE BIG ROCK" METHOD**
- Identify your main learning goal
- Schedule time for it first
- Then fill in other activities
- Ensures priority gets attention

**SCHEDULING YOUR LEARNING**

**Daily Schedule Example:**
- Morning (8-9am): Review yesterday's material (20 mins)
- Morning (9-11am): New concepts (2 hours with breaks)
- Afternoon: Practice problems (1-2 hours)
- Evening: Summary & next day prep (20 mins)

**Weekly Planning:**
- Monday/Wednesday/Friday: Concepts & lectures
- Tuesday/Thursday: Practice & problem-solving
- Saturday: Review & week summary
- Sunday: Rest + light review

**TIME AUDIT WORKSHEET**
- Track how you spend 24 hours
- Identify time wasters (social media, TV)
- Find hidden time slots for learning
- Calculate realistic study time available

**REALISTIC TIME ESTIMATES**
- Learning new concept: 2-3 hours
- Mastering concept: 10-20 hours
- Building proficiency: 100+ hours
- Expert level: 10,000 hours (Malcolm Gladwell)

**TIPS FOR BUSY PEOPLE**

**Micro-Learning (10-15 mins)**
- YouTube videos while commuting
- Podcast during exercise
- Flashcards during meals
- Add up to significant learning

**Combine Activities**
- Learn while exercising (audio content)
- Study while waiting (phone-based apps)
- Teach others while explaining (solidifies learning)

**Protect Learning Time**
- Turn off notifications during study blocks
- Use website blockers (Cold Turkey, Freedom)
- Tell people you're unavailable
- Treat it as non-negotiable

**Track Progress**
- Use time tracking (Toggl)
- Maintain a learning journal
- Set weekly/monthly goals
- Celebrate milestones

**OVERCOMING TIME CONSTRAINTS**

**Work/Life Balance**
- Quality > Quantity
- 1 focused hour beats 3 distracted hours
- Consistency matters more than duration
- Small daily progress beats cramming

**Energy Management**
- Learn during peak hours (morning for most)
- Save admin tasks for low-energy times
- Use breaks wisely (walk, water, not social media)
- Adequate sleep improves learning 40%

**WHAT TO CUT OUT**
- Multi-tasking (huge productivity killer)
- Social media during learning time
- Perfectionism on early practice
- Comparing to others' progress

What's your current schedule constraint? Let's find time for learning!"""
            return response, []
        
        if any(word in message_lower for word in ['study advice', 'difficult topic', 'understanding', 'learn better', 'comprehension']):
            response = """🧠 **Advanced Study Advice & Understanding Complex Topics**

**WHY TOPICS FEEL "DIFFICULT"**
- New vocabulary/concepts
- Prerequisites missing
- Wrong learning approach
- Unrealistic pace
- Lack of real-world connection
- Insufficient practice

**STRATEGIES FOR DIFFICULT TOPICS**

**1. BUILD FOUNDATIONAL KNOWLEDGE**
- Identify prerequisite concepts
- Ensure you understand the foundation
- Don't skip "boring" basics
- Gaps = future confusion
- Use Khan Academy for fundamentals

**2. MULTIPLE EXPLANATIONS APPROACH**
- Watch 2-3 different explanations
- Different instructors highlight different aspects
- New perspective makes it click
- Reduces panic about "not getting it"
- Try YouTube, blogs, different courses

**3. CONNECT TO REAL WORLD**
- Find practical applications
- Ask "why does this matter?"
- Concrete examples > abstract theory
- Connection increases retention 50%
- Seek projects that use the concept

**4. BREAK INTO MICRO-CONCEPTS**
- Large topics = overwhelming
- Divide into smaller sub-concepts
- Master each piece before combining
- Progressive complexity (easy → hard)
- Creates confidence

**5. ACTIVE ENGAGEMENT (NOT PASSIVE READING)**
- Highlight, annotate, question
- Create concept maps
- Explain to someone else (rubber duck method)
- Teach the material (best learning)
- Write summaries in your own words

**6. SPACED REPETITION FOR MASTERY**
- Day 1: Learn concept
- Day 2: Review & practice
- Day 4: Review & harder practice
- Day 8: Challenge problems
- Day 16: Application projects
- Spacing: doubles retention vs cramming

**7. HANDS-ON PRACTICE**
- Theory alone isn't enough
- Write code, solve problems, do exercises
- Make mistakes in practice (safer than real world)
- 80% practice : 20% theory ratio
- Progressive difficulty (easy → medium → hard)

**8. LEARN FROM MISTAKES**
- Mistakes are learning opportunities
- Analyze wrong answers
- Ask: "Why was I wrong?"
- Prevents repeating same errors
- Builds deeper understanding

**9. CREATE A CONCEPT HIERARCHY**
- Map relationships between concepts
- See how pieces fit together
- Reduces cognitive load
- Makes complex topics manageable
- Visual understanding

**10. TEACH THE CONCEPT**
- Explain to someone else (or imagine explaining)
- Identifies gaps in your understanding
- Clarifies fuzzy areas
- Strongest learning method
- Try explaining without notes

**SPECIFIC TACTICS**

**For Math/Logic Heavy Topics:**
- Do example problems step-by-step
- Create formula cards with explanations
- Practice progressively harder problems
- Understand "why", not just "how"
- Daily short practice sessions

**For Language Learning:**
- Immerse when possible (watch content, listen)
- Speak aloud yourself (even alone)
- Use in context (conversations)
- Active production, not just reception
- Consistent daily exposure

**For Programming:**
- Type out code, don't copy-paste
- Understand every line
- Modify and experiment with code
- Debug your own mistakes
- Build small projects

**For Conceptual Subjects:**
- Question assumptions
- Seek opposing viewpoints
- Find real-world examples
- Connect to existing knowledge
- Discuss with others

**MENTAL BLOCKS & SOLUTIONS**

**Block: "I'm not smart enough"**
→ Solution: Everyone struggles. Intelligence is developed through effort.

**Block: "Everyone else gets it"**
→ Solution: They probably don't. This is normal confusion in learning.

**Block: "I spent time but nothing stuck"**
→ Solution: Passive reading doesn't work. Use active learning.

**Block: "This is too boring"**
→ Solution: Find relevance or change learning method. Boredom = wrong approach.

**Block: "I'm running out of time"**
→ Solution: Quality learning > speed. Slow and steady wins.

**WHEN TO GET HELP**
- Stuck on same concept for 2+ hours
- Tried multiple approaches unsuccessfully
- Need expert explanation
- Want feedback on your understanding
- Resources: Tutors, communities, instructors, forums

How can I help you understand a specific topic?"""
            return response, []
        
        # Learning and study tips
        study_tips = {
            'study': "Study effectively by: 1) Taking breaks every 25 minutes (Pomodoro technique), 2) Creating a distraction-free environment, 3) Reviewing material regularly, 4) Combining different learning methods (reading, writing, video), 5) Testing yourself frequently",
            'motivation': "Staying motivated for learning: Set clear goals, break them into smaller milestones, celebrate small wins, find the 'why' behind your learning, connect with others learning the same subject, and remember that consistency matters more than perfection!",
            'retain': "Better information retention: Use active recall (test yourself), spaced repetition (review at intervals), teach others what you learn, create mental associations, use multiple senses, and apply what you learn immediately",
            'brain': "Boost your brain power: Get quality sleep (7-9 hours), exercise regularly, eat healthy (brain foods like nuts, fish, blueberries), stay hydrated, meditate/manage stress, and challenge yourself with new learning",
            'focus': "Improve focus and concentration: Minimize distractions, use the Pomodoro technique, practice meditation, stay hydrated, get proper sleep, exercise, and avoid multitasking on cognitively demanding tasks",
            'procrastination': "overcome procrastination: Break tasks into smaller steps, use the 2-minute rule (start with just 2 minutes), set accountability, understand your procrastination triggers, reward progress, and practice self-compassion",
            'tired': "If you're tired while learning: Take a short 20-minute power nap, do light exercise, go for a walk, drink water, get some sunlight, change your environment, or switch to a different type of learning material",
            'forget': "Combat forgetfulness: Use spaced repetition, create memory aids (mnemonics), teach the material to someone else, create visual maps, take notes by hand, and review regularly",
            'understand': "Improve understanding: Read actively with questions, summarize in your own words, ask 'why' questions, connect to prior knowledge, teach others, and apply concepts to real situations",
            'difficult': "Tackle difficult topics: Break them into smaller concepts, look for different explanations, use visual aids, find real-world examples, teach someone else, and don't rush the learning process",
        }
        
        # Check for study tip keywords
        for keyword, tip in study_tips.items():
            if keyword in message_lower:
                return f"💡 **Tip on {keyword.title()}:**\n\n{tip}", []
        
        # Learning philosophies and advice
        if any(word in message_lower for word in ['best way', 'how learn', 'learning method', 'technique']):
            response = """🎯 **Effective Learning Methods:**

1. **Active Learning**: Engage with material through practice, discussion, and problem-solving
2. **Spaced Repetition**: Review material at increasing intervals for long-term retention
3. **Interleaving**: Mix different topics/skills to improve learning transfer
4. **Elaboration**: Connect new information to what you already know
5. **Retrieval Practice**: Self-test frequently to strengthen memory
6. **Teaching Others**: Explain concepts in your own words to someone else
7. **Real-world Application**: Apply what you learn to practical situations

Different people learn differently - experiment to find what works best for you!"""
            return response, []
        
        # Questions about specific topics
        if any(word in message_lower for word in ['what is', 'explain', 'define', "what's", 'tell me about']):
            # Extract the topic they're asking about
            topic = (message
                    .replace('What is ', '').replace('what is ', '')
                    .replace('What\'s ', '').replace('what\'s ', '')
                    .replace('What are ', '').replace('what are ', '')
                    .replace('Explain ', '').replace('explain ', '')
                    .replace('Define ', '').replace('define ', '')
                    .replace('Tell me about ', '').replace('tell me about ', '')
                    .strip())
            
            if not topic or len(topic) < 2:
                topic = "that topic"

            # Try to link directly to a relevant course on the platform
            matched_course = Course.objects.filter(
                status='published',
                title__icontains=topic
            ).first()

            # Provide an actual explanation first (high-signal, short).
            expl = None
            t = topic.strip().lower().strip('"').strip("'").strip("?").strip(".")
            if 'photosynthesis' in t:
                expl = (
                    "Photosynthesis is the process plants, algae, and some bacteria use to convert **light energy** "
                    "into **chemical energy** (sugar).\n\n"
                    "**In simple terms:** they take in **carbon dioxide (CO₂)** and **water (H₂O)**, use sunlight, "
                    "and make **glucose (sugar)** and **oxygen (O₂)**.\n\n"
                    "**Overall equation:**\n"
                    "6CO₂ + 6H₂O + light → C₆H₁₂O₆ + 6O₂\n\n"
                    "**Main stages:**\n"
                    "- Light-dependent reactions (in chloroplast thylakoids): capture light, produce ATP/NADPH, release O₂.\n"
                    "- Calvin cycle (in stroma): uses ATP/NADPH to build sugars from CO₂.\n\n"
                    "**Why it matters:** it’s the main source of oxygen in Earth’s atmosphere and the base of most food chains."
                )
            elif t == "python" or t.startswith("python "):
                expl = (
                    "Python is a **high-level programming language** known for readable syntax and a huge ecosystem.\n\n"
                    "**What it’s used for:**\n"
                    "- Web apps (e.g., Django, Flask)\n"
                    "- Data analysis & AI (e.g., pandas, NumPy, PyTorch)\n"
                    "- Automation/scripting (files, reports, tasks)\n"
                    "- APIs and backend services\n\n"
                    "**Why people like it:** it’s beginner-friendly, expressive, and widely used in industry.\n\n"
                    "**Tiny example:**\n"
                    "`print('Hello, world!')` prints text to the screen."
                )

            lines = [f"📖 **About {topic.title()}**"]
            if expl:
                lines.append(f"\n{expl}")
            else:
                lines.append(
                    "\nShare one more detail so I can explain precisely:\n"
                    "- Is this **science**, **math**, or **programming**?\n"
                    "- And do you want a **simple explanation** or a **more detailed one**?"
                )

            if matched_course:
                lines.append(
                    f"\nWe have a course that covers this: **{matched_course.title}**.\n"
                    f"- You can open it from the Courses page or ask: \"Show details for {matched_course.title}\"."
                )

            if expl:
                lines.append(
                    "\nTo deepen your understanding:\n"
                    "1. Sketch the equation and label inputs/outputs.\n"
                    "2. Explain where oxygen comes from.\n"
                    "3. Do one question: “What happens if light is removed?” and justify."
                )

            return "\n".join(lines), []
        
        # Motivation and mindset
        if any(word in message_lower for word in ['scared', 'anxious', 'nervous', 'worried', 'stressed', 'overwhelmed']):
            response = """😊 **You've Got This!**

Learning something new can feel challenging, but that's completely normal! Here's what helps:

✅ **Remember**: Everyone feels this way when learning something new
✅ **Start small**: Break big goals into tiny, manageable steps
✅ **Celebrate wins**: Acknowledge progress, no matter how small
✅ **Be patient**: Learning takes time - there's no rush
✅ **Community**: Connect with others learning the same thing
✅ **Growth mindset**: Challenges are opportunities to grow, not signs of failure

What specific topic are you finding challenging? I can help you find the right resources!"""
            return response, []
        
        # Default: short capability summary instead of a long generic message
        default_text = self.get_default_response(user)
        return default_text, []
    
    def get_default_response(self, user):
        """Get default response when no specific match"""
        # Check if user has completed courses
        completed_count = Enrollment.objects.filter(user=user, completed=True).count()
        
        base_response = f"Hello {user.first_name or user.username}! I'm your AI learning assistant. I can help you with:\n\n- Course information and enrollment\n- Learning progress tracking\n- Personalized recommendations\n- Answering your questions"
        
        if completed_count > 0:
            base_response += f"\n\n✨ You've completed {completed_count} course(s)! I've generated personalized recommendations for you. Ask me about 'recommendations' to see what's next!"
        
        base_response += "\n\nWhat would you like to know?"
        return base_response


class RecommendationViewSet(viewsets.ReadOnlyModelViewSet):
    """ViewSet for learning recommendations"""
    serializer_class = LearningRecommendationSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        return LearningRecommendation.objects.filter(
            user=self.request.user,
            is_dismissed=False
        )
    
    @action(detail=True, methods=['post'])
    def dismiss(self, request, pk=None):
        """Dismiss a recommendation"""
        recommendation = self.get_object()
        recommendation.is_dismissed = True
        recommendation.save()
        return Response({'status': 'dismissed'})


@api_view(['POST'])
def generate_online_links(request):
    """Generate 5 online learning resource links based on user's interests"""
    user = request.user
    topic = request.data.get('topic', '')
    
    # Get user's enrolled courses for context
    enrollments = Enrollment.objects.filter(user=user).select_related('course')
    interests = [e.course.category.name for e in enrollments if e.course.category]
    
    # Generate relevant online links (these are real educational platforms)
    links = [
        {"title": "Coursera - Online Courses", "url": "https://www.coursera.org", "description": "World-class learning from top universities"},
        {"title": "edX - Free Online Courses", "url": "https://www.edx.org", "description": "Courses from Harvard, MIT, and more"},
        {"title": "Khan Academy", "url": "https://www.khanacademy.org", "description": "Free courses for everyone"},
        {"title": "Udemy - Online Learning", "url": "https://www.udemy.com", "description": "Wide variety of professional courses"},
        {"title": "MIT OpenCourseWare", "url": "https://ocw.mit.edu", "description": "Free MIT course materials"},
    ]
    
    return Response({
        "links": links,
        "topic": topic,
        "based_on_interests": list(set(interests))
    })