# Cloud Deployment

Use the cloud monitor when you want HFCL Gmail alerts even while your laptop is off.

## What Runs

The container starts:

```powershell
python hfcl_monitor.py --no-laptop
```

That means:

- It keeps checking the HFCL signal monitor.
- It sends Gmail alerts only for trade-ready buy or sell setups.
- It does not try to show Windows notifications in the cloud.
- It waits outside Indian market hours.

## Required Cloud Secrets

Add these as environment variables in the cloud host:

```text
GMAIL_SENDER=
GMAIL_APP_PASSWORD=
GMAIL_ALERT_TO=
```

Use a Gmail app password, not your normal Gmail password.

## Railway Note

Some cloud hosts block outbound SMTP on low-cost plans. If Gmail SMTP is blocked, use a VPS or switch the alert sender to an HTTP email provider.

If your host supports Docker and outbound SMTP:

1. Create a new project from this repository.
2. Let the host build the repo from `Dockerfile`.
3. Add the three Gmail environment variables above to the service.
4. Deploy.
5. Open service logs and confirm you see:

```text
HFCL monitor running. Alerts fire only for BUY/SELL setup-ready signals.
```

## Other Docker Hosts

Any always-on Docker host can use the same files:

```powershell
docker build -t hfcl-monitor .
docker run --env-file .env hfcl-monitor
```

For a real cloud host, set secrets in the provider dashboard or secret manager instead of uploading `.env`.

## Alert Test

To test Gmail from a cloud shell or one-off container:

```powershell
python hfcl_monitor.py --test-notification --no-laptop
```
