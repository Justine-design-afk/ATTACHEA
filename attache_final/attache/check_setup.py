"""Run this from the project folder:   python check_setup.py
It looks for missing files, files that still hold old or default code, and leftovers
from the removed payments feature. It changes nothing."""
from pathlib import Path

root = Path(__file__).resolve().parent

REQUIRED = [
    'manage.py',
    'requirements.txt',
    '.env.example',
    'accounts/__init__.py',
    'accounts/admin.py',
    'accounts/apps.py',
    'accounts/context_processors.py',
    'accounts/forms.py',
    'accounts/models.py',
    'accounts/tests.py',
    'accounts/urls.py',
    'accounts/views.py',
    'config/__init__.py',
    'config/asgi.py',
    'config/settings.py',
    'config/urls.py',
    'config/wsgi.py',
    'core/__init__.py',
    'core/apps.py',
    'core/forms.py',
    'core/management/__init__.py',
    'core/management/commands/__init__.py',
    'core/management/commands/seed_demo.py',
    'core/notifications.py',
    'core/sample_data.py',
    'core/tests.py',
    'core/urls.py',
    'core/views.py',
    'opportunities/__init__.py',
    'opportunities/admin.py',
    'opportunities/apps.py',
    'opportunities/forms.py',
    'opportunities/models.py',
    'opportunities/tests.py',
    'opportunities/urls.py',
    'opportunities/views.py',
    'static/css/style.css',
    'templates/base.html',
    'templates/core/about.html',
    'templates/core/home.html',
    'templates/core/organisations.html',
    'templates/core/staff_overview.html',
    'templates/opportunities/applicants.html',
    'templates/opportunities/apply.html',
    'templates/opportunities/dashboard.html',
    'templates/opportunities/detail.html',
    'templates/opportunities/list.html',
    'templates/opportunities/mine.html',
    'templates/opportunities/opportunity_form.html',
    'templates/registration/login.html',
    'templates/registration/org_register.html',
    'templates/registration/password_reset_complete.html',
    'templates/registration/password_reset_confirm.html',
    'templates/registration/password_reset_done.html',
    'templates/registration/password_reset_email.html',
    'templates/registration/password_reset_form.html',
    'templates/registration/password_reset_subject.txt',
    'templates/registration/signup.html',
]

MUST_CONTAIN = {
    'config/urls.py': ["include('core.urls')", "include('accounts.urls')", "include('opportunities.urls')"],
    'config/settings.py': ["'core'", "'accounts'", "'opportunities'", "BASE_DIR / 'templates'",
                           'STATICFILES_DIRS', 'AUTO_APPROVE_ORGANISATIONS', 'user_role'],
    'accounts/models.py': ['class Organisation', 'class StudentProfile'],
    'opportunities/models.py': ['class Opportunity', 'class Application', 'def open'],
    'opportunities/views.py': ['def org_dashboard', 'def apply', 'def withdraw_application'],
    'core/views.py': ['def staff_overview', 'def home'],
    'core/notifications.py': ['def new_application', 'def welcome_student'],
    'templates/base.html': ['{% block content %}', "{% url 'org_dashboard' %}"],
}

LEFTOVER_WORDS = ['payments', 'mpesa', 'access_for', 'PAYMENTS_ENABLED']

problems = 0

print('--- Missing files ---')
for rel in REQUIRED:
    if not (root / rel).is_file():
        print('MISSING:', rel)
        problems += 1

print('--- Files that do not have the expected code (not replaced yet?) ---')
for rel, needles in MUST_CONTAIN.items():
    path = root / rel
    if path.is_file():
        text = path.read_text(encoding='utf-8', errors='ignore')
        for needle in needles:
            if needle not in text:
                print(f'WRONG CONTENT: {rel} does not contain  {needle}')
                problems += 1

print('--- Leftovers from the removed payments feature ---')
for folder in ['payments', 'templates/payments']:
    if (root / folder).exists():
        print('DELETE THIS FOLDER:', folder)
        problems += 1
for path in sorted(root.rglob('*')):
    if not path.is_file() or path.suffix not in ('.py', '.html', '.txt', '.example'):
        continue
    if {'.venv', 'venv', '.idea', '__pycache__', 'migrations'} & set(path.parts):
        continue
    if path.name in ('check_setup.py', 'tests.py'):
        continue
    text = path.read_text(encoding='utf-8', errors='ignore')
    for word in LEFTOVER_WORDS:
        if word in text:
            print(f'LEFTOVER: {path.relative_to(root)} still mentions  {word}')
            problems += 1

print('--- Misplaced folders and wrongly named files ---')
for bad in ['config/templates', 'core/templates', 'templates/templates', 'config/static', 'static/static']:
    if (root / bad).exists():
        print('MISPLACED:', bad)
        problems += 1
for path in root.rglob('*.txt.txt'):
    print('BAD NAME:', path.relative_to(root))
    problems += 1

print('--- Settings file ---')
if not (root / '.env').is_file():
    print('NOTE: there is no .env file yet. Copy .env.example to .env (see the steps).')

print()
print('Everything looks right.' if problems == 0 else f'{problems} problem(s) found. Fix them, then run this again.')
