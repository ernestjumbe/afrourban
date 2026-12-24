# Working with emails

## Add an email

1. In your app, add `templates/<app>/emails/<name>.html` and `<name>.txt`. Copy
   [email_verification.html](../../users/templates/users/emails/email_verification.html) and its `.txt` file.
2. Say the same thing in both. Use sentence case, one button, and no email address.
3. Call `email_send(to=…, subject=…, template="<app>/emails/<name>", context={"user": user, …})` from a service. Send after the
   database commit (`transaction.on_commit`) when the email depends on saved data.
4. Add an entry to [samples.py](../samples.py). The tests fail until you do.
5. Run `poetry run pytest apps/emails`.

`_button.html` takes a `width` in pixels. Only desktop Outlook uses it, so set it a little wider than the label.

## Preview

With the local stack running, from the repository root:

```bash
docker compose -f infra/docker-compose.yml -f infra/docker-compose.local.yml exec backend python manage.py send_sample_emails --to test@example.com
```

Open Mailpit at `http://localhost:8025`. The command needs `DEBUG`, saves nothing, and uses made-up links.

Check day and night colours, 375px and desktop width, and with images blocked. Gmail ignores the night styles, so the day version must work alone.
