"""
email_alert.py
--------------
Send automated email notifications when a HIGH severity anomaly is detected.

Configuration (via environment variables)
-----------------------------------------
ALERT_EMAIL_FROM     – sender address
ALERT_EMAIL_TO       – comma-separated list of recipient addresses
ALERT_EMAIL_PASSWORD – SMTP password / app-specific password
SMTP_HOST            – SMTP server host  (default: smtp.gmail.com)
SMTP_PORT            – SMTP server port  (default: 587)
"""

import os
import logging
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text      import MIMEText
from datetime             import datetime

log = logging.getLogger(__name__)

# ─── SMTP Configuration ───────────────────────────────────────────────────────
SMTP_HOST = os.getenv("SMTP_HOST",            "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT",        "587"))
FROM_ADDR = os.getenv("ALERT_EMAIL_FROM",     "your_email@gmail.com")
TO_ADDRS  = os.getenv("ALERT_EMAIL_TO",       "admin@hospital.com").split(",")
PASSWORD  = os.getenv("ALERT_EMAIL_PASSWORD", "your_app_password")


def _build_html_body(vitals: dict, anomaly_score: float) -> str:
    """Return a styled HTML email body for a HIGH severity alert."""
    ts = vitals.get("timestamp", datetime.utcnow().isoformat())
    pid = vitals.get("patient_id", "UNKNOWN")

    return f"""
    <html>
    <head>
      <style>
        body  {{ font-family: Arial, sans-serif; background: #f4f4f4; margin: 0; padding: 20px; }}
        .card {{ background: #fff; border-radius: 8px; padding: 24px; max-width: 600px;
                 margin: auto; box-shadow: 0 2px 12px rgba(0,0,0,.12); }}
        h2    {{ color: #d32f2f; margin-top: 0; }}
        .badge{{ display: inline-block; background: #d32f2f; color: #fff;
                 padding: 4px 12px; border-radius: 12px; font-weight: bold; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 16px; }}
        th, td{{ text-align: left; padding: 10px 12px; border-bottom: 1px solid #eee; }}
        th    {{ background: #fafafa; color: #555; font-size: 0.85em; }}
        .score{{ color: #d32f2f; font-weight: bold; font-size: 1.2em; }}
        .footer{{ margin-top: 20px; font-size: 0.8em; color: #888; text-align: center; }}
      </style>
    </head>
    <body>
      <div class="card">
        <h2>🚨 CRITICAL PATIENT ALERT</h2>
        <p>A <span class="badge">HIGH</span> severity anomaly has been detected.</p>

        <table>
          <tr><th>Patient ID</th>   <td>{pid}</td></tr>
          <tr><th>Timestamp</th>    <td>{ts}</td></tr>
          <tr><th>Heart Rate</th>   <td>{vitals.get('heart_rate', 'N/A')} bpm</td></tr>
          <tr><th>SpO₂</th>         <td>{vitals.get('spo2', 'N/A')} %</td></tr>
          <tr><th>Temperature</th>  <td>{vitals.get('temperature', 'N/A')} °C</td></tr>
          <tr><th>Blood Pressure</th><td>{vitals.get('blood_pressure', 'N/A')} mmHg</td></tr>
          <tr><th>Anomaly Score</th><td class="score">{anomaly_score:.4f}</td></tr>
          <tr><th>Severity</th>     <td><span class="badge">HIGH</span></td></tr>
        </table>

        <p style="margin-top:20px;color:#d32f2f;font-weight:bold;">
          Immediate clinical intervention is required.
        </p>

        <div class="footer">
          Healthcare AI Anomaly Detection System &bull; Automated Alert
        </div>
      </div>
    </body>
    </html>
    """


def send_high_severity_alert(vitals: dict, anomaly_score: float) -> bool:
    """
    Compose and send an HTML email alert for a HIGH severity anomaly event.

    Parameters
    ----------
    vitals        : dict containing patient vital-sign values
    anomaly_score : combined ML anomaly score

    Returns
    -------
    bool – True if sent successfully, False otherwise
    """
    patient_id = vitals.get("patient_id", "UNKNOWN")
    subject    = f"[CRITICAL] HIGH Severity Anomaly Detected – Patient {patient_id}"

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = FROM_ADDR
    msg["To"]      = ", ".join(TO_ADDRS)

    # Plain-text fallback
    plain = (
        f"CRITICAL ALERT\n"
        f"Patient: {patient_id}\n"
        f"Heart Rate: {vitals.get('heart_rate')} bpm\n"
        f"SpO2: {vitals.get('spo2')} %\n"
        f"Temperature: {vitals.get('temperature')} °C\n"
        f"Blood Pressure: {vitals.get('blood_pressure')} mmHg\n"
        f"Anomaly Score: {anomaly_score:.4f}\n"
        f"Severity: HIGH\n"
        f"Immediate intervention required."
    )
    msg.attach(MIMEText(plain, "plain"))
    msg.attach(MIMEText(_build_html_body(vitals, anomaly_score), "html"))

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15) as server:
            server.ehlo()
            server.starttls()
            server.login(FROM_ADDR, PASSWORD)
            server.sendmail(FROM_ADDR, TO_ADDRS, msg.as_string())
        log.info("Email alert sent for patient %s  score=%.4f", patient_id, anomaly_score)
        return True
    except smtplib.SMTPAuthenticationError:
        log.error("SMTP authentication failed – check ALERT_EMAIL_FROM / ALERT_EMAIL_PASSWORD.")
    except smtplib.SMTPException as exc:
        log.error("SMTP error: %s", exc)
    except Exception as exc:
        log.error("Unexpected error sending email: %s", exc)
    return False
