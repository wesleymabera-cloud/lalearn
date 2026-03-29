from django.core.management.base import BaseCommand
from courses.models import Lesson


class Command(BaseCommand):
    help = 'Update all lesson content to change publication year to 2026'

    def handle(self, *args, **options):
        lessons = Lesson.objects.all()
        total = lessons.count()
        
        if total == 0:
            self.stdout.write(self.style.WARNING('No lessons found to update'))
            return
        
        updated_count = 0
        
        for lesson in lessons:
            if lesson.content and 'Last Updated: 2024' in lesson.content:
                lesson.content = lesson.content.replace('Last Updated: 2024', 'Last Updated: 2026')
                lesson.save()
                updated_count += 1
                
                if updated_count % 10 == 0:
                    self.stdout.write(f'Updated {updated_count} lessons...')
        
        self.stdout.write(self.style.SUCCESS(f'\n✓ Successfully updated {updated_count} lessons to year 2026!'))
