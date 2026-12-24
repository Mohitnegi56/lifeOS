## Task email reminders

Apply the database migrations before starting the backend:

```powershell
cd backend
alembic upgrade head
```

Configure SMTP in the repository-root `.env` file to send task reminders:

```env
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_USERNAME=your-smtp-username
SMTP_PASSWORD=your-smtp-password
SMTP_FROM_EMAIL=lifeos@example.com
SMTP_USE_TLS=true
REMINDER_POLL_SECONDS=60
```

Do not commit SMTP credentials. In the task form, enable **Email me 15 minutes
before the deadline** for any task that has a deadline. The backend checks for
reminders once per minute by default; reminders are sent to the task owner's
registered email address. When SMTP is not configured, reminders remain disabled
and the backend logs which configuration is missing. Restart the backend after
changing SMTP settings.