from django.core.management.base import BaseCommand
from courses.models import Course, Module, Lesson
from django.utils.text import slugify


class Command(BaseCommand):
    help = 'Add comprehensive course content to all courses with multiple modules and detailed lessons'

    def handle(self, *args, **options):
        courses = Course.objects.filter(status='published')
        
        if not courses.exists():
            self.stdout.write(self.style.WARNING('No published courses found'))
            return
        
        for course in courses:
            self.stdout.write(f'\nProcessing course: {course.title}')
            self._add_content_to_course(course)
            self.stdout.write(self.style.SUCCESS(f'✓ Completed: {course.title}'))
        
        self.stdout.write(self.style.SUCCESS('\n✓ All courses updated with comprehensive content!'))

    def _add_content_to_course(self, course):
        """Add multiple modules and lessons to a course"""
        
        course_content = self._get_course_structure(course.title)
        
        for module_idx, module_data in enumerate(course_content, 1):
            module, created = Module.objects.get_or_create(
                course=course,
                title=module_data['title'],
                defaults={
                    'order': module_idx,
                    'description': module_data['description']
                }
            )
            
            status = "Created" if created else "Exists"
            self.stdout.write(f'  [{status}] Module: {module.title}')
            
            # Add lessons to this module
            for lesson_idx, lesson_data in enumerate(module_data['lessons'], 1):
                lesson, created = Lesson.objects.get_or_create(
                    module=module,
                    title=lesson_data['title'],
                    defaults={
                        'order': lesson_idx,
                        'description': lesson_data['description'],
                        'content': lesson_data['content'],
                        'duration_minutes': lesson_data['duration'],
                        'is_preview': lesson_data.get('is_preview', False)
                    }
                )
                
                if created:
                    self.stdout.write(f'    ✓ Added: {lesson.title}')

    def _get_course_structure(self, course_title):
        """Generate a comprehensive course structure with modules and lessons"""
        
        base_modules = [
            {
                'title': 'Module 1: Getting Started',
                'description': 'Learn the fundamentals and set up your environment',
                'lessons': [
                    {
                        'title': 'Lesson 1.1: Introduction',
                        'description': 'Overview and course objectives',
                        'duration': 15,
                        'is_preview': True,
                        'content': self._generate_lesson_content('Introduction', 'Learn what this course covers and what you will achieve by the end.')
                    },
                    {
                        'title': 'Lesson 1.2: Setup & Prerequisites',
                        'description': 'Set up your development environment',
                        'duration': 20,
                        'content': self._generate_lesson_content('Setup & Prerequisites', 'Configure your tools and environment for success.')
                    },
                    {
                        'title': 'Lesson 1.3: Key Concepts',
                        'description': 'Understand fundamental concepts',
                        'duration': 25,
                        'content': self._generate_lesson_content('Key Concepts', 'Master the essential terminology and foundational ideas.')
                    },
                    {
                        'title': 'Lesson 1.4: Your First Project',
                        'description': 'Build your first hands-on project',
                        'duration': 30,
                        'content': self._generate_lesson_content('Your First Project', 'Apply concepts to create your first practical project.')
                    },
                ]
            },
            {
                'title': 'Module 2: Core Topics',
                'description': 'Deep dive into core topics and principles',
                'lessons': [
                    {
                        'title': 'Lesson 2.1: Core Concept A',
                        'description': 'Understanding core concept A in detail',
                        'duration': 25,
                        'content': self._generate_lesson_content('Core Concept A', 'Detailed explanation of the first core concept.')
                    },
                    {
                        'title': 'Lesson 2.2: Core Concept B',
                        'description': 'Understanding core concept B in detail',
                        'duration': 25,
                        'content': self._generate_lesson_content('Core Concept B', 'Detailed explanation of the second core concept.')
                    },
                    {
                        'title': 'Lesson 2.3: Core Concept C',
                        'description': 'Understanding core concept C in detail',
                        'duration': 25,
                        'content': self._generate_lesson_content('Core Concept C', 'Detailed explanation of the third core concept.')
                    },
                    {
                        'title': 'Lesson 2.4: Integrating Concepts',
                        'description': 'How concepts work together',
                        'duration': 30,
                        'content': self._generate_lesson_content('Integrating Concepts', 'Learn how these concepts interact and complement each other.')
                    },
                    {
                        'title': 'Lesson 2.5: Practice Problems',
                        'description': 'Solve practice problems to reinforce learning',
                        'duration': 30,
                        'content': self._generate_lesson_content('Practice Problems', 'Work through problems to strengthen your understanding.')
                    },
                ]
            },
            {
                'title': 'Module 3: Intermediate Topics',
                'description': 'Explore more complex applications and advanced patterns',
                'lessons': [
                    {
                        'title': 'Lesson 3.1: Advanced Patterns',
                        'description': 'Learn advanced design patterns',
                        'duration': 30,
                        'content': self._generate_lesson_content('Advanced Patterns', 'Discover proven patterns used by professionals.')
                    },
                    {
                        'title': 'Lesson 3.2: Best Practices',
                        'description': 'Industry best practices and standards',
                        'duration': 25,
                        'content': self._generate_lesson_content('Best Practices', 'Learn the standards and practices followed across the industry.')
                    },
                    {
                        'title': 'Lesson 3.3: Real-World Examples',
                        'description': 'Study real-world applications',
                        'duration': 30,
                        'content': self._generate_lesson_content('Real-World Examples', 'Examine how concepts are applied in production environments.')
                    },
                    {
                        'title': 'Lesson 3.4: Common Pitfalls',
                        'description': 'Avoid common mistakes',
                        'duration': 20,
                        'content': self._generate_lesson_content('Common Pitfalls', 'Learn what to avoid and how to handle edge cases.')
                    },
                    {
                        'title': 'Lesson 3.5: Project 2: Intermediate',
                        'description': 'Build an intermediate-level project',
                        'duration': 45,
                        'content': self._generate_lesson_content('Project 2: Intermediate', 'Apply intermediate skills to build a more complex project.')
                    },
                ]
            },
            {
                'title': 'Module 4: Advanced Topics',
                'description': 'Master advanced techniques and optimization',
                'lessons': [
                    {
                        'title': 'Lesson 4.1: Performance Optimization',
                        'description': 'Optimize for speed and efficiency',
                        'duration': 35,
                        'content': self._generate_lesson_content('Performance Optimization', 'Techniques to improve speed, efficiency, and scalability.')
                    },
                    {
                        'title': 'Lesson 4.2: Scalability',
                        'description': 'Design for scale',
                        'duration': 30,
                        'content': self._generate_lesson_content('Scalability', 'Build systems that grow with your needs.')
                    },
                    {
                        'title': 'Lesson 4.3: Advanced Debugging',
                        'description': 'Master debugging techniques',
                        'duration': 25,
                        'content': self._generate_lesson_content('Advanced Debugging', 'Use professional debugging tools and techniques.')
                    },
                    {
                        'title': 'Lesson 4.4: Security Considerations',
                        'description': 'Build secure systems',
                        'duration': 30,
                        'content': self._generate_lesson_content('Security Considerations', 'Implement security best practices in your projects.')
                    },
                    {
                        'title': 'Lesson 4.5: Testing & QA',
                        'description': 'Comprehensive testing strategies',
                        'duration': 35,
                        'content': self._generate_lesson_content('Testing & QA', 'Implement thorough testing strategies for reliability.')
                    },
                ]
            },
            {
                'title': 'Module 5: Mastery & Capstone',
                'description': 'Reach mastery and complete your capstone project',
                'lessons': [
                    {
                        'title': 'Lesson 5.1: System Design',
                        'description': 'Design complete systems from scratch',
                        'duration': 40,
                        'content': self._generate_lesson_content('System Design', 'Learn to architect and design complete systems.')
                    },
                    {
                        'title': 'Lesson 5.2: Advanced Case Studies',
                        'description': 'In-depth case study analysis',
                        'duration': 35,
                        'content': self._generate_lesson_content('Advanced Case Studies', 'Analyze complex real-world case studies and solutions.')
                    },
                    {
                        'title': 'Lesson 5.3: Industry Tools & Technologies',
                        'description': 'Professional tools and frameworks',
                        'duration': 30,
                        'content': self._generate_lesson_content('Industry Tools & Technologies', 'Master tools used by industry professionals.')
                    },
                    {
                        'title': 'Lesson 5.4: Career Development',
                        'description': 'Advance your career with this knowledge',
                        'duration': 20,
                        'content': self._generate_lesson_content('Career Development', 'Use this knowledge to advance your professional career.')
                    },
                    {
                        'title': 'Lesson 5.5: Capstone Project',
                        'description': 'Build your comprehensive capstone project',
                        'duration': 120,
                        'content': self._generate_lesson_content('Capstone Project', 'Create a comprehensive project showcasing all your skills.')
                    },
                    {
                        'title': 'Lesson 5.6: Course Review & Certification',
                        'description': 'Review, assess, and earn your certificate',
                        'duration': 30,
                        'content': self._generate_lesson_content('Course Review & Certification', 'Complete the course, review key concepts, and earn your certificate.')
                    },
                ]
            },
        ]
        
        return base_modules

    def _generate_lesson_content(self, lesson_title, lesson_description):
        """Generate comprehensive lesson content with enhanced styling"""
        return f"""
<div class="lesson-content">
  <!-- Header Section -->
  <div class="lesson-header" style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 40px; border-radius: 8px; margin-bottom: 30px; color: white;">
    <h1 style="margin: 0; font-size: 2.5em; font-weight: bold;">{lesson_title}</h1>
    <p style="margin: 15px 0 0 0; font-size: 1.1em; opacity: 0.95;">{lesson_description}</p>
  </div>

  <!-- Overview Section -->
  <div class="lesson-overview" style="background: #f8f9ff; border-left: 4px solid #667eea; padding: 20px; margin-bottom: 30px; border-radius: 4px;">
    <h2 style="margin-top: 0; color: #333;">📚 Overview</h2>
    <p style="color: #666; line-height: 1.6;">{lesson_description}</p>
  </div>

  <!-- Learning Objectives -->
  <div class="learning-objectives" style="margin-bottom: 40px;">
    <h2 style="color: #333; border-bottom: 3px solid #667eea; padding-bottom: 10px; display: inline-block;">🎯 Learning Objectives</h2>
    <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 15px; margin-top: 20px;">
      <div style="background: #e8f4f8; padding: 15px; border-radius: 6px; border-left: 3px solid #0ea5e9;">
        <p style="margin: 0; color: #0c4a6e; font-weight: 600;">✓ Understand core concepts</p>
      </div>
      <div style="background: #e8f4f8; padding: 15px; border-radius: 6px; border-left: 3px solid #0ea5e9;">
        <p style="margin: 0; color: #0c4a6e; font-weight: 600;">✓ Apply in practical scenarios</p>
      </div>
      <div style="background: #e8f4f8; padding: 15px; border-radius: 6px; border-left: 3px solid #0ea5e9;">
        <p style="margin: 0; color: #0c4a6e; font-weight: 600;">✓ Solve real problems</p>
      </div>
      <div style="background: #e8f4f8; padding: 15px; border-radius: 6px; border-left: 3px solid #0ea5e9;">
        <p style="margin: 0; color: #0c4a6e; font-weight: 600;">✓ Integrate with prior knowledge</p>
      </div>
    </div>
  </div>

  <!-- Main Content -->
  <div class="main-content" style="margin-bottom: 40px;">
    <h2 style="color: #333; border-bottom: 3px solid #667eea; padding-bottom: 10px; display: inline-block;">📖 Main Content</h2>

    <!-- Section 1 -->
    <div style="margin-top: 30px; padding: 20px; background: #f0f7ff; border-radius: 6px; border-left: 4px solid #3b82f6; margin-bottom: 25px;">
      <h3 style="color: #1e40af; margin-top: 0;">🔍 Section 1: Introduction</h3>
      <p style="color: #333; line-height: 1.8;">This section introduces the key concepts and provides context for understanding {lesson_title.lower()}.</p>
      <div style="background: white; padding: 15px; border-radius: 4px; margin-top: 15px;">
        <h4 style="color: #667eea; margin-top: 0;">Key Points:</h4>
        <ul style="color: #555; line-height: 2; margin: 10px 0;">
          <li>✓ Establish foundational understanding</li>
          <li>✓ Identify use cases and applications</li>
          <li>✓ Understand the importance in the broader domain</li>
          <li>✓ Set expectations for the lesson</li>
        </ul>
      </div>
    </div>

    <!-- Section 2 -->
    <div style="margin: 30px 0; padding: 20px; background: #f0fdf4; border-radius: 6px; border-left: 4px solid #22c55e; margin-bottom: 25px;">
      <h3 style="color: #166534; margin-top: 0;">💡 Section 2: Detailed Explanation</h3>
      <p style="color: #333; line-height: 1.8;">A comprehensive breakdown of the concepts, including explanations, examples, and best practices.</p>
      
      <div style="background: white; padding: 15px; border-radius: 4px; margin: 15px 0;">
        <h4 style="color: #22c55e; margin-top: 0;">Concept A: Core Foundation</h4>
        <p style="color: #555; line-height: 1.8;">Explanation of how concept A works and why it matters in practical scenarios.</p>
        <div style="background: #f5f5f5; padding: 12px; border-radius: 4px; font-family: monospace; overflow-x: auto; margin: 15px 0; border-left: 3px solid #22c55e;">
          <code style="color: #333; line-height: 1.6;">
// Implementation Example<br/>
function initialize() {{ return setup(); }}<br/>
function execute() {{ return process(); }}<br/>
function verify() {{ return validate(); }}<br/>
function optimize() {{ return refine(); }}
          </code>
        </div>
      </div>

      <div style="background: white; padding: 15px; border-radius: 4px; margin: 15px 0;">
        <h4 style="color: #22c55e; margin-top: 0;">Concept B: Advanced Integration</h4>
        <p style="color: #555; line-height: 1.8;">Explanation of how concept B works and its relationship to Concept A.</p>
        <div style="margin: 15px 0; display: grid; grid-template-columns: 1fr 1fr; gap: 10px;">
          <div style="background: #f0fdf4; padding: 12px; border-radius: 4px; border-left: 3px solid #22c55e;">
            <p style="margin: 0; color: #166534; font-weight: 600;">✓ Improved efficiency</p>
          </div>
          <div style="background: #f0fdf4; padding: 12px; border-radius: 4px; border-left: 3px solid #22c55e;">
            <p style="margin: 0; color: #166534; font-weight: 600;">✓ Better maintainability</p>
          </div>
          <div style="background: #f0fdf4; padding: 12px; border-radius: 4px; border-left: 3px solid #22c55e;">
            <p style="margin: 0; color: #166534; font-weight: 600;">✓ Enhanced scalability</p>
          </div>
          <div style="background: #f0fdf4; padding: 12px; border-radius: 4px; border-left: 3px solid #22c55e;">
            <p style="margin: 0; color: #166534; font-weight: 600;">✓ Reduced complexity</p>
          </div>
        </div>
      </div>
    </div>

    <!-- Section 3 -->
    <div style="margin: 30px 0; padding: 20px; background: #fef3c7; border-radius: 6px; border-left: 4px solid #f59e0b; margin-bottom: 25px;">
      <h3 style="color: #92400e; margin-top: 0;">🚀 Section 3: Practical Application</h3>
      <p style="color: #333; line-height: 1.8;">Real-world scenarios where these concepts are applied and create value.</p>
      <div style="background: white; padding: 15px; border-radius: 4px; margin-top: 15px;">
        <div style="display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 15px; margin-top: 15px;">
          <div style="background: #fffbeb; padding: 12px; border-radius: 4px; border: 2px solid #f59e0b;">
            <p style="margin: 0 0 5px 0; font-weight: 600; color: #d97706;">Use Case 1</p>
            <p style="margin: 0; color: #555; font-size: 0.95em;">Development optimization</p>
          </div>
          <div style="background: #fffbeb; padding: 12px; border-radius: 4px; border: 2px solid #f59e0b;">
            <p style="margin: 0 0 5px 0; font-weight: 600; color: #d97706;">Use Case 2</p>
            <p style="margin: 0; color: #555; font-size: 0.95em;">Testing & debugging</p>
          </div>
          <div style="background: #fffbeb; padding: 12px; border-radius: 4px; border: 2px solid #f59e0b;">
            <p style="margin: 0 0 5px 0; font-weight: 600; color: #d97706;">Use Case 3</p>
            <p style="margin: 0; color: #555; font-size: 0.95em;">Enterprise deployment</p>
          </div>
        </div>
      </div>
    </div>

    <!-- Section 4 -->
    <div style="margin: 30px 0; padding: 20px; background: #fce7f3; border-radius: 6px; border-left: 4px solid #ec4899; margin-bottom: 25px;">
      <h3 style="color: #831843; margin-top: 0;">⭐ Section 4: Best Practices</h3>
      <div style="background: white; padding: 15px; border-radius: 4px; margin-top: 15px;">
        <ol style="color: #555; line-height: 2; margin: 10px 0;">
          <li><strong style="color: #667eea;">Start with objectives</strong> - Define clear goals</li>
          <li><strong style="color: #667eea;">Use patterns</strong> - Leverage proven solutions</li>
          <li><strong style="color: #667eea;">Test thoroughly</strong> - Verify implementation</li>
          <li><strong style="color: #667eea;">Document code</strong> - Help future maintainers</li>
          <li><strong style="color: #667eea;">Optimize progressively</strong> - Improve incrementally</li>
        </ol>
      </div>
    </div>

    <!-- Section 5 -->
    <div style="margin: 30px 0; padding: 20px; background: #fee2e2; border-radius: 6px; border-left: 4px solid #ef4444; margin-bottom: 25px;">
      <h3 style="color: #7f1d1d; margin-top: 0;">⚠️ Section 5: Common Mistakes</h3>
      <div style="background: white; padding: 15px; border-radius: 4px; margin-top: 15px;">
        <div style="display: grid; gap: 12px;">
          <div style="background: #fee2e2; padding: 12px; border-radius: 4px; border-left: 3px solid #ef4444;">
            <p style="margin: 0; color: #7f1d1d; font-weight: 600;">❌ Mistake 1</p>
            <p style="margin: 5px 0 0 0; color: #555;">Skipping foundational understanding</p>
          </div>
          <div style="background: #fee2e2; padding: 12px; border-radius: 4px; border-left: 3px solid #ef4444;">
            <p style="margin: 0; color: #7f1d1d; font-weight: 600;">❌ Mistake 2</p>
            <p style="margin: 5px 0 0 0; color: #555;">Ignoring performance considerations</p>
          </div>
          <div style="background: #fee2e2; padding: 12px; border-radius: 4px; border-left: 3px solid #ef4444;">
            <p style="margin: 0; color: #7f1d1d; font-weight: 600;">❌ Mistake 3</p>
            <p style="margin: 5px 0 0 0; color: #555;">Insufficient testing and validation</p>
          </div>
        </div>
      </div>
    </div>
  </div>

  <!-- Exercises Section -->
  <div class="exercises" style="margin: 40px 0; padding: 20px; background: #e0e7ff; border-radius: 6px; border-left: 4px solid #667eea;">
    <h2 style="color: #3730a3; margin-top: 0;">💪 Exercises & Challenges</h2>
    <div style="display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 15px; margin-top: 20px;">
      <div style="background: white; padding: 15px; border-radius: 4px;">
        <h4 style="color: #667eea; margin-top: 0;">Exercise 1</h4>
        <p style="margin: 10px 0; color: #555; font-size: 0.95em;"><strong>Level:</strong> <span style="background: #d1d5db; padding: 2px 8px; border-radius: 3px;">Beginner</span></p>
        <p style="margin: 10px 0; color: #555; font-size: 0.95em;"><strong>Time:</strong> 15 mins</p>
        <p style="margin: 10px 0; color: #666;">Apply concepts to solve a practical problem.</p>
      </div>
      <div style="background: white; padding: 15px; border-radius: 4px;">
        <h4 style="color: #667eea; margin-top: 0;">Exercise 2</h4>
        <p style="margin: 10px 0; color: #555; font-size: 0.95em;"><strong>Level:</strong> <span style="background: #fcd34d; padding: 2px 8px; border-radius: 3px;">Intermediate</span></p>
        <p style="margin: 10px 0; color: #555; font-size: 0.95em;"><strong>Time:</strong> 30 mins</p>
        <p style="margin: 10px 0; color: #666;">Create an advanced implementation combining concepts.</p>
      </div>
      <div style="background: white; padding: 15px; border-radius: 4px;">
        <h4 style="color: #667eea; margin-top: 0;">Exercise 3</h4>
        <p style="margin: 10px 0; color: #555; font-size: 0.95em;"><strong>Level:</strong> <span style="background: #fca5a5; padding: 2px 8px; border-radius: 3px;">Advanced</span></p>
        <p style="margin: 10px 0; color: #555; font-size: 0.95em;"><strong>Time:</strong> 45 mins</p>
        <p style="margin: 10px 0; color: #666;">Optimize and improve an existing implementation.</p>
      </div>
    </div>
  </div>

  <!-- Summary Section -->
  <div class="summary" style="margin: 40px 0; padding: 20px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); border-radius: 6px; color: white;">
    <h2 style="margin-top: 0; color: white;">📋 Key Takeaways</h2>
    <ul style="line-height: 2; font-size: 1.05em;">
      <li>✓ Master the fundamental concepts first</li>
      <li>✓ Understand practical applications</li>
      <li>✓ Practice with real-world examples</li>
      <li>✓ Continuously refine your understanding</li>
    </ul>
  </div>

  <!-- Resources Section -->
  <div class="resources" style="margin: 40px 0; padding: 20px; background: #f0f5ff; border-radius: 6px; border: 2px solid #667eea;">
    <h2 style="color: #667eea; margin-top: 0;">📚 Resources & Further Learning</h2>
    <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 15px; margin-top: 20px;">
      <div>
        <h4 style="color: #333; margin-top: 0;">Internal Resources</h4>
        <ul style="color: #555; line-height: 2;">
          <li>📖 Related course modules</li>
          <li>📝 Practice problems</li>
          <li>💬 Community discussions</li>
        </ul>
      </div>
      <div>
        <h4 style="color: #333; margin-top: 0;">External Resources</h4>
        <ul style="color: #555; line-height: 2;">
          <li>🔗 Official documentation</li>
          <li>📰 Research papers</li>
          <li>🎓 Advanced courses</li>
        </ul>
      </div>
    </div>
  </div>

  <!-- Footer -->
  <div class="lesson-footer" style="margin-top: 40px; padding-top: 20px; border-top: 2px solid #e5e7eb; text-align: center; color: #999; font-size: 0.9em;">
    <p style="margin: 5px 0;">⏱️ Completion Time: 30-45 minutes | 📊 Difficulty: Intermediate</p>
    <p style="margin: 5px 0;">Last Updated: 2026 | Actively Maintained ✓</p>
    <p style="margin: 5px 0;">Questions? Check the review section above or ask in the community forum.</p>
  </div>
</div>

<style>
  .lesson-content {{
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
    line-height: 1.6;
    max-width: 1000px;
    margin: 0 auto;
  }}
  
  .lesson-content h2 {{
    font-size: 1.8em;
    margin: 30px 0 15px 0;
    color: #333;
  }}
  
  .lesson-content h3 {{
    font-size: 1.4em;
    margin: 20px 0 10px 0;
  }}
  
  .lesson-content p {{
    margin: 15px 0;
    color: #555;
  }}
  
  .lesson-content ul, .lesson-content ol {{
    margin: 15px 0;
    padding-left: 25px;
  }}
  
  .lesson-content li {{
    margin: 8px 0;
  }}
  
  @media (max-width: 768px) {{
    .lesson-content div[style*="grid"] {{
      grid-template-columns: 1fr !important;
    }}
  }}
</style>
"""
