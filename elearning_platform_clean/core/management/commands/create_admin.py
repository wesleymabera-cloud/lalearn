"""
Django management command to create default admin account
Usage: python manage.py create_admin
"""

from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth import get_user_model

User = get_user_model()


class Command(BaseCommand):
    help = 'Creates a default admin account for development'

    def add_arguments(self, parser):
        parser.add_argument(
            '--username',
            type=str,
            default='admin',
            help='Admin username (default: admin)'
        )
        parser.add_argument(
            '--password',
            type=str,
            default='admin',
            help='Admin password (default: admin)'
        )
        parser.add_argument(
            '--email',
            type=str,
            default='admin@example.com',
            help='Admin email (default: admin@example.com)'
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Force delete and recreate if admin exists'
        )

    def handle(self, *args, **options):
        username = options['username']
        password = options['password']
        email = options['email']
        force = options['force']

        # Check if user exists
        try:
            user = User.objects.get(username=username)
            if force:
                self.stdout.write(
                    self.style.WARNING(f'Deleting existing user: {username}')
                )
                user.delete()
            else:
                self.stdout.write(
                    self.style.WARNING(
                        f'User "{username}" already exists. '
                        'Use --force to overwrite.'
                    )
                )
                return
        except User.DoesNotExist:
            pass

        # Create admin user
        try:
            admin = User.objects.create_superuser(
                email=email,
                username=username,
                password=password
            )
            admin.first_name = 'Admin'
            admin.last_name = 'User'
            admin.role = 'admin'
            admin.is_staff = True
            admin.is_superuser = True
            admin.save()

            self.stdout.write(
                self.style.SUCCESS('✓ Admin account created successfully!')
            )
            self.stdout.write(f'  Username: {username}')
            self.stdout.write(f'  Password: {password}')
            self.stdout.write(f'  Email: {email}')
            self.stdout.write(
                self.style.WARNING(
                    '\n⚠️  This is a development account. '
                    'Change this password in production!'
                )
            )
            self.stdout.write(
                self.style.SUCCESS(
                    '\n✓ Access admin at: http://localhost:8000/admin/login/'
                )
            )

        except Exception as e:
            raise CommandError(f'Error creating admin account: {str(e)}')
