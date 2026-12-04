# NetPulse Django

This is a separate local Django application and database; it does not use the
FastAPI or React application. From this directory on Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py seed_devices
python manage.py runserver 127.0.0.1:8085
```

On Windows activate with `.venv\Scripts\Activate.ps1`. Create the admin
account interactively and do not share its password. Open `/admin/`, `/` for
the dashboard and `/devices/` for the inventory. This is a development setup;
do not expose it publicly. The local Django signing key is generated in the
ignored `.django-secret-key` file; `DJANGO_SECRET_KEY` overrides it.

The seed command creates 15 devices (11 online, four offline, five locations)
on an empty database. Repeating it skips existing IDs and does not overwrite
them; existing records change the totals. Validate with `python manage.py check`
and `python manage.py test`. Migrations define the SQLite schema; use
`python manage.py makemigrations --check --dry-run` to check model changes.

Django's request flow is browser -> URL -> view -> model/ORM -> SQLite ->
template -> browser. The ORM maps querysets such as `Device.objects.all()`,
`.count()`, `.filter(status='online')`, `.filter(device_type='router')`,
`.filter(location='Chennai')`, and `.filter(device_name__icontains='router')`
to SQL queries.

For evidence, capture the admin CRUD page, dashboard counts, search/filter
results, two seed runs and passing tests without showing credentials.
