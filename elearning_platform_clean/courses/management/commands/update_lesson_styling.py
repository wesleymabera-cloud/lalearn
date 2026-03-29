from django.core.management.base import BaseCommand
from courses.models import Lesson


class Command(BaseCommand):
    help = 'Update all lesson content with improved HTML styling'

    def handle(self, *args, **options):
        lessons = Lesson.objects.all()
        total = lessons.count()
        
        if total == 0:
            self.stdout.write(self.style.WARNING('No lessons found to update'))
            return
        
        updated_count = 0
        
        for lesson in lessons:
            # Extract the lesson title and generate new styled content
            new_content = self._generate_styled_content(lesson.title, lesson.description or "")
            lesson.content = new_content
            lesson.save()
            updated_count += 1
            
            if updated_count % 10 == 0:
                self.stdout.write(f'Updated {updated_count}/{total} lessons...')
        
        self.stdout.write(self.style.SUCCESS(f'\n✓ Successfully updated {updated_count} lessons with new styling!'))

    def _generate_styled_content(self, lesson_title, lesson_description):
        """Generate beautifully styled lesson content"""
        return f"""
<div class="lesson-content">
  <!-- Header Section -->
  <div class="lesson-header" style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 40px; border-radius: 8px; margin-bottom: 30px; color: white;">
    <h1 style="margin: 0; font-size: 2.5em; font-weight: bold;">{lesson_title}</h1>
    <p style="margin: 15px 0 0 0; font-size: 1.1em; opacity: 0.95;">{lesson_description if lesson_description else "Learn this important topic"}</p>
  </div>

  <!-- Overview Section -->
  <div class="lesson-overview" style="background: #f8f9ff; border-left: 4px solid #667eea; padding: 20px; margin-bottom: 30px; border-radius: 4px;">
    <h2 style="margin-top: 0; color: #333;">📚 Overview</h2>
    <p style="color: #666; line-height: 1.6;">{lesson_description if lesson_description else 'This lesson covers important concepts and practical applications.'}</p>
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

    <!-- Section 1: Introduction -->
    <div style="margin-top: 30px; padding: 20px; background: #f0f7ff; border-radius: 6px; border-left: 4px solid #3b82f6; margin-bottom: 25px;">
      <h3 style="color: #1e40af; margin-top: 0;">🔍 Introduction</h3>
      <p style="color: #333; line-height: 1.8;">This section introduces the key concepts and provides context for understanding {lesson_title.lower()}.</p>
      <div style="background: white; padding: 15px; border-radius: 4px; margin-top: 15px;">
        <h4 style="color: #667eea; margin-top: 0;">Key Points</h4>
        <ul style="color: #555; line-height: 2; margin: 10px 0;">
          <li>✓ Establish foundational understanding</li>
          <li>✓ Identify use cases and applications</li>
          <li>✓ Understand the importance in the broader domain</li>
          <li>✓ Set expectations for the lesson</li>
        </ul>
      </div>
    </div>

    <!-- Section 2: Core Concepts -->
    <div style="margin: 30px 0; padding: 20px; background: #f0fdf4; border-radius: 6px; border-left: 4px solid #22c55e; margin-bottom: 25px;">
      <h3 style="color: #166534; margin-top: 0;">💡 Core Concepts & Detailed Explanation</h3>
      <p style="color: #333; line-height: 1.8;">A comprehensive breakdown of the concepts, including explanations and best practices.</p>
      
      <div style="background: white; padding: 15px; border-radius: 4px; margin: 15px 0;">
        <h4 style="color: #22c55e; margin-top: 0;">Concept A: Foundation</h4>
        <p style="color: #555; line-height: 1.8;">Understanding the fundamental principles and how they apply to real-world scenarios.</p>
        <div style="background: #f5f5f5; padding: 12px; border-radius: 4px; font-family: monospace; overflow-x: auto; margin: 15px 0; border-left: 3px solid #22c55e;">
          <code style="color: #333; line-height: 1.6; display: block; white-space: pre;">// Example Implementation
function initialize() {{ return setup(); }}
function execute() {{ return process(); }}
function verify() {{ return validate(); }}
function optimize() {{ return refine(); }}</code>
        </div>
      </div>

      <div style="background: white; padding: 15px; border-radius: 4px; margin: 15px 0;">
        <h4 style="color: #22c55e; margin-top: 0;">Concept B: Advanced Applications</h4>
        <p style="color: #555; line-height: 1.8;">How concepts work together and create synergies for more powerful solutions.</p>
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

    <!-- Section 3: Practical Applications -->
    <div style="margin: 30px 0; padding: 20px; background: #fef3c7; border-radius: 6px; border-left: 4px solid #f59e0b; margin-bottom: 25px;">
      <h3 style="color: #92400e; margin-top: 0;">🚀 Practical Applications</h3>
      <p style="color: #333; line-height: 1.8;">Real-world scenarios where these concepts are applied and create measurable value.</p>
      <div style="background: white; padding: 15px; border-radius: 4px; margin-top: 15px;">
        <div style="display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 15px; margin-top: 15px;">
          <div style="background: #fffbeb; padding: 12px; border-radius: 4px; border: 2px solid #f59e0b;">
            <p style="margin: 0 0 5px 0; font-weight: 600; color: #d97706;">🔧 Use Case 1</p>
            <p style="margin: 0; color: #555; font-size: 0.95em;">Development optimization</p>
          </div>
          <div style="background: #fffbeb; padding: 12px; border-radius: 4px; border: 2px solid #f59e0b;">
            <p style="margin: 0 0 5px 0; font-weight: 600; color: #d97706;">🧪 Use Case 2</p>
            <p style="margin: 0; color: #555; font-size: 0.95em;">Testing & debugging</p>
          </div>
          <div style="background: #fffbeb; padding: 12px; border-radius: 4px; border: 2px solid #f59e0b;">
            <p style="margin: 0 0 5px 0; font-weight: 600; color: #d97706;">🏢 Use Case 3</p>
            <p style="margin: 0; color: #555; font-size: 0.95em;">Enterprise deployment</p>
          </div>
        </div>
      </div>
    </div>

    <!-- Section 4: Best Practices -->
    <div style="margin: 30px 0; padding: 20px; background: #fce7f3; border-radius: 6px; border-left: 4px solid #ec4899; margin-bottom: 25px;">
      <h3 style="color: #831843; margin-top: 0;">⭐ Best Practices</h3>
      <div style="background: white; padding: 15px; border-radius: 4px; margin-top: 15px;">
        <ol style="color: #555; line-height: 2; margin: 10px 0;">
          <li><strong style="color: #667eea;">Start with clear objectives</strong> - Define measurable goals</li>
          <li><strong style="color: #667eea;">Use established patterns</strong> - Leverage proven solutions</li>
          <li><strong style="color: #667eea;">Test thoroughly</strong> - Verify implementation quality</li>
          <li><strong style="color: #667eea;">Document comprehensively</strong> - Help future maintainers</li>
          <li><strong style="color: #667eea;">Optimize progressively</strong> - Improve incrementally based on feedback</li>
        </ol>
      </div>
    </div>

    <!-- Section 5: Common Pitfalls -->
    <div style="margin: 30px 0; padding: 20px; background: #fee2e2; border-radius: 6px; border-left: 4px solid #ef4444; margin-bottom: 25px;">
      <h3 style="color: #7f1d1d; margin-top: 0;">⚠️ Common Mistakes to Avoid</h3>
      <div style="background: white; padding: 15px; border-radius: 4px; margin-top: 15px;">
        <div style="display: grid; gap: 12px;">
          <div style="background: #fee2e2; padding: 12px; border-radius: 4px; border-left: 3px solid #ef4444;">
            <p style="margin: 0; color: #7f1d1d; font-weight: 600;">❌ Skipping fundamentals</p>
            <p style="margin: 5px 0 0 0; color: #555;">Rushing through basics leads to gaps in understanding</p>
          </div>
          <div style="background: #fee2e2; padding: 12px; border-radius: 4px; border-left: 3px solid #ef4444;">
            <p style="margin: 0; color: #7f1d1d; font-weight: 600;">❌ Ignoring edge cases</p>
            <p style="margin: 5px 0 0 0; color: #555;">Not considering edge cases causes problems in production</p>
          </div>
          <div style="background: #fee2e2; padding: 12px; border-radius: 4px; border-left: 3px solid #ef4444;">
            <p style="margin: 0; color: #7f1d1d; font-weight: 600;">❌ Insufficient testing</p>
            <p style="margin: 5px 0 0 0; color: #555;">Inadequate testing leads to bugs and reliability issues</p>
          </div>
        </div>
      </div>
    </div>
  </div>

  <!-- Exercises Section -->
  <div class="exercises" style="margin: 40px 0; padding: 20px; background: #e0e7ff; border-radius: 6px; border-left: 4px solid #667eea;">
    <h2 style="color: #3730a3; margin-top: 0;">💪 Exercises & Challenges</h2>
    <p style="color: #554; line-height: 1.8;">Test your understanding with these progressive exercises:</p>
    <div style="display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 15px; margin-top: 20px;">
      <div style="background: white; padding: 15px; border-radius: 4px;">
        <h4 style="color: #667eea; margin-top: 0;">Exercise 1</h4>
        <p style="margin: 10px 0; color: #555; font-size: 0.95em;"><strong>Difficulty:</strong> <span style="background: #d1d5db; padding: 2px 8px; border-radius: 3px; font-size: 0.85em;">Beginner</span></p>
        <p style="margin: 10px 0; color: #555; font-size: 0.95em;"><strong>⏱️ Time:</strong> 15 mins</p>
        <p style="margin: 10px 0; color: #666;">Apply basic concepts to solve a practical problem.</p>
      </div>
      <div style="background: white; padding: 15px; border-radius: 4px;">
        <h4 style="color: #667eea; margin-top: 0;">Exercise 2</h4>
        <p style="margin: 10px 0; color: #555; font-size: 0.95em;"><strong>Difficulty:</strong> <span style="background: #fcd34d; padding: 2px 8px; border-radius: 3px; font-size: 0.85em;">Intermediate</span></p>
        <p style="margin: 10px 0; color: #555; font-size: 0.95em;"><strong>⏱️ Time:</strong> 30 mins</p>
        <p style="margin: 10px 0; color: #666;">Combine multiple concepts in an advanced implementation.</p>
      </div>
      <div style="background: white; padding: 15px; border-radius: 4px;">
        <h4 style="color: #667eea; margin-top: 0;">Exercise 3</h4>
        <p style="margin: 10px 0; color: #555; font-size: 0.95em;"><strong>Difficulty:</strong> <span style="background: #fca5a5; padding: 2px 8px; border-radius: 3px; font-size: 0.85em;">Advanced</span></p>
        <p style="margin: 10px 0; color: #555; font-size: 0.95em;"><strong>⏱️ Time:</strong> 45 mins</p>
        <p style="margin: 10px 0; color: #666;">Optimize and innovate on existing implementations.</p>
      </div>
    </div>
  </div>

  <!-- Key Takeaways -->
  <div class="summary" style="margin: 40px 0; padding: 20px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); border-radius: 6px; color: white;">
    <h2 style="margin-top: 0; color: white;">📋 Key Takeaways</h2>
    <ul style="line-height: 2.2; font-size: 1.05em;">
      <li>✓ Master the fundamental concepts and their applications</li>
      <li>✓ Understand when and how to apply these techniques</li>
      <li>✓ Learn from real-world examples and case studies</li>
      <li>✓ Practice continuously to refine your skills</li>
      <li>✓ Share knowledge with peers and seek feedback</li>
    </ul>
  </div>

  <!-- Resources Section -->
  <div class="resources" style="margin: 40px 0; padding: 20px; background: #f0f5ff; border-radius: 6px; border: 2px solid #667eea;">
    <h2 style="color: #667eea; margin-top: 0;">📚 Resources & Further Learning</h2>
    <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-top: 20px;">
      <div>
        <h4 style="color: #333; margin-top: 0;">📖 Internal Resources</h4>
        <ul style="color: #555; line-height: 2.2;">
          <li>📝 Related course modules</li>
          <li>💪 Practice problems & exercises</li>
          <li>💬 Community discussion forums</li>
          <li>🎥 Related video tutorials</li>
        </ul>
      </div>
      <div>
        <h4 style="color: #333; margin-top: 0;">🔗 External Resources</h4>
        <ul style="color: #555; line-height: 2.2;">
          <li>📚 Official documentation</li>
          <li>📰 Research papers & articles</li>
          <li>🎓 Advanced courses & certifications</li>
          <li>👥 Professional communities</li>
        </ul>
      </div>
    </div>
  </div>

  <!-- Next Steps -->
  <div style="margin: 40px 0; padding: 20px; background: #f0fdf4; border: 2px solid #22c55e; border-radius: 6px;">
    <h3 style="color: #166534; margin-top: 0;">🎯 Next Steps</h3>
    <ul style="color: #555; line-height: 2.2;">
      <li>✅ Complete all exercises in this lesson</li>
      <li>✅ Review difficult concepts if needed</li>
      <li>✅ Compare your solutions with provided examples</li>
      <li>✅ Move forward to the next lesson</li>
      <li>✅ Apply concepts to your own projects</li>
    </ul>
  </div>

  <!-- Footer -->
  <div class="lesson-footer" style="margin-top: 50px; padding-top: 30px; border-top: 3px solid #e5e7eb; text-align: center; color: #999; font-size: 0.9em;">
    <p style="margin: 8px 0;"><strong>Completion Estimate:</strong> 30-45 minutes</p>
    <p style="margin: 8px 0;"><strong>📊 Difficulty Level:</strong> Intermediate | <strong>Prerequisites:</strong> Foundation modules</p>
    <p style="margin: 8px 0;">Last Updated: 2026 | ✅ Actively Maintained | Questions? Ask in the forum!</p>
  </div>
</div>

<style>
  .lesson-content {{
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
    line-height: 1.6;
    color: #333;
  }}
  
  .lesson-content h1 {{
    font-size: 2.5em;
    font-weight: 700;
    margin: 0;
  }}
  
  .lesson-content h2 {{
    font-size: 1.8em;
    margin: 30px 0 15px 0;
    color: #333;
    font-weight: 600;
  }}
  
  .lesson-content h3 {{
    font-size: 1.4em;
    margin: 20px 0 10px 0;
    font-weight: 600;
  }}
  
  .lesson-content h4 {{
    font-size: 1.1em;
    margin: 15px 0 10px 0;
    font-weight: 600;
  }}
  
  .lesson-content p {{
    margin: 12px 0;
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
