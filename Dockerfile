FROM python:3.13-alpine
WORKDIR /app
COPY process_forms.py process_execution.py process_foundation.py form_lifecycle.py audit_integrity.py verify_upgrade.py server.py workflow_engine.py forms_engine.py form_connections.py manage.py excel_export.py data_setup.py durable_queue.py m365_connector.py m365_auth.py m365_live_probe.py m365_mirrors.py m365_form_mirrors.py ops_health.py ops_monitor.py closure_verify.py acceptance_v51.py incoming_webhooks.py external_integrations.py ./
COPY static ./static
RUN mkdir -p /app/data
EXPOSE 8000
CMD ["python","server.py","--host","0.0.0.0","--port","8000"]
