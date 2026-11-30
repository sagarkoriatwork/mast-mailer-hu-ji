import os
import csv
import smtplib
import random
import time
import base64
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from dotenv import load_dotenv

# Standalone referral campaign for Zomato contacts. Kept separate from
# bulk_mailer.py / recipientsFinal.csv so it never collides with the daily
# apply/reminder job. Reads recipientsReferral.csv (email, name, sent) and
# marks each row sent=true immediately after a successful send (crash-safe,
# no re-sends). Set DRY_RUN=1 to preview without sending.

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

load_dotenv()

SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", 587))
SMTP_USER = os.getenv("SMTP_USER")
SMTP_PASS = os.getenv("SMTP_PASS")
SENDER_NAME = os.getenv("SENDER_NAME", "Sagar Kori")
DRY_RUN = os.getenv("DRY_RUN", "false").strip().lower() in ("true", "1", "yes")

# Open-tracking: same pixel scheme as bulk_mailer.py so opens land in the same
# "Email opens" sheet (open_tracker.gs). Leave TRACKING_URL unset to disable.
TRACKING_URL = os.getenv("TRACKING_URL", "").strip()

# Which sheet to run, and the company used in the copy when a row has no
# `company` column (older sheets were Zomato-only).
CSV_FILE = os.getenv("CSV_FILE", "recipientsReferral.csv")
DEFAULT_COMPANY = os.getenv("DEFAULT_COMPANY", "Zomato")

FIELDNAMES = ["email", "name", "sent"]


def _truthy(value):
    return str(value or "").strip().lower() in ("true", "1", "yes", "y")


def _inject_tracking(html_content, to_email):
    """Embed a per-recipient open-tracking pixel if TRACKING_URL is configured."""
    if not TRACKING_URL:
        return html_content
    tid = base64.urlsafe_b64encode((to_email or "").encode("utf-8")).decode("ascii").rstrip("=")
    sep = "&" if "?" in TRACKING_URL else "?"
    pixel = (f'<img src="{TRACKING_URL}{sep}id={tid}" width="1" height="1" alt=""'
             f' style="border:0;width:1px;height:1px;">')
    if "</body>" in html_content:
        return html_content.replace("</body>", pixel + "</body>", 1)
    return html_content + pixel


def create_referral_content(name, company=DEFAULT_COMPANY):
    """Referral-request email. Greets by first name when we have one, else 'Hi,'."""
    greeting = f"Hi {name}," if (name or "").strip() else "Hi,"
    company = (company or "").strip() or DEFAULT_COMPANY
    subject = f"Referral request — SDE-1 role at {company}"

    html_content = f"""
    <html>
    <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
        <p>{greeting}</p>

        <p>I'm <strong>Sagar Kori</strong>, a 2026 IIIT-Jabalpur grad and currently a <strong>Full Stack Engineer at Akatsuki</strong> (a Japan-based AI startup). <strong>Could you please refer me for the SDE-1 role at {company}?</strong></p>

        <p>A little about my work: at Akatsuki I deploy <strong>LLMs (Qwen Code 2.5, Deepseek) on GCP Vertex AI</strong> — containerized with <strong>Docker</strong> and load-balanced across <strong>Cloud Run</strong> behind <strong>NGINX</strong> — and I built a Node.js/TypeScript CLI assistant with OIDC auth used by 50+ engineers.</p>

        <p>Beyond that I build <strong>event-driven, distributed systems</strong>: an AI job platform on Next.js/Node using <strong>Kafka, Redis, Elasticsearch, and pgvector</strong>, and a microservices app with <strong>Spring Boot, Kubernetes, RabbitMQ, and Jenkins</strong>. I'm strong in <strong>system design</strong>, a <strong>GSoC '25</strong> contributor, and have solved <strong>1000+ DSA</strong> problems.</p>

        <p>A referral from you would genuinely mean a lot. My resume is attached.</p>

        <p>Thank you so much for your time!</p>

        <p style="margin: 4px 0;">Sagar Kori</p>

        <hr style="margin: 20px 0; border: none; border-top: 1px solid #ddd;">

        <div style="margin-top: 20px;">
            <p style="margin: 5px 0;">📄 <strong>Resume</strong> (attached)</p>
            <p style="margin: 5px 0;">🔗 <a href="https://linkedin.com/in/sagarkori143" target="_blank">LinkedIn</a> | 💻 <a href="https://github.com/sagarkori143" target="_blank">GitHub</a></p>
            <p style="margin: 5px 0;">📍 Bengaluru, India | 📱 +91-9917870933</p>
        </div>
    </body>
    </html>
    """
    return subject, html_content


def send_email(to_email, name, resume_path=None, company=DEFAULT_COMPANY):
    subject, html_content = create_referral_content(name, company)
    html_content = _inject_tracking(html_content, to_email)

    if DRY_RUN:
        greeting = f"Hi {name}," if (name or "").strip() else "Hi,"
        logging.info(f"🧪 DRY_RUN — would send to {to_email} | '{greeting}' | company: {company}")
        return True

    try:
        msg = MIMEMultipart("mixed")
        msg["From"] = f"{SENDER_NAME} <{SMTP_USER}>"
        msg["To"] = to_email
        msg["Subject"] = subject

        msg.attach(MIMEText(html_content, "html"))

        if resume_path and os.path.exists(resume_path):
            with open(resume_path, "rb") as attachment:
                part = MIMEBase("application", "octet-stream")
                part.set_payload(attachment.read())
            encoders.encode_base64(part)
            part.add_header(
                "Content-Disposition",
                'attachment; filename= "Sagar_Kori_Resume.pdf"',
            )
            msg.attach(part)

        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as smtp:
            smtp.starttls()
            smtp.login(SMTP_USER, SMTP_PASS)
            smtp.send_message(msg)

        logging.info(f"✅ Referral email sent to {to_email}")
        return True

    except Exception as e:
        logging.error(f"❌ Failed to send to {to_email}: {e}")
        return False


def read_recipients(csv_path):
    """Return (rows, fieldnames). Fieldnames come from the file itself so an
    optional `company` column round-trips instead of being dropped on save."""
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or FIELDNAMES)
        rows = list(reader)
    for r in rows:
        if not (r.get("sent") or "").strip():
            r["sent"] = "false"
    return rows, fieldnames


def save_recipients(csv_path, rows, fieldnames=None):
    fieldnames = fieldnames or FIELDNAMES
    tmp_path = csv_path + ".tmp"
    with open(tmp_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for r in rows:
            writer.writerow({k: r.get(k, "") for k in fieldnames})
    os.replace(tmp_path, csv_path)


def process(csv_path, resume_path=None, min_delay=2, max_delay=5, email_limit=475):
    logging.info(f"📂 Reading recipients from: {csv_path}")
    rows, fieldnames = read_recipients(csv_path)

    targets = [r for r in rows if not _truthy(r.get("sent"))]
    logging.info(f"📨 Referral round — {len(targets)} pending, sending up to {email_limit}")
    if DRY_RUN:
        logging.info("🧪 DRY_RUN is ON — no emails will actually be sent, no status written.")

    successful, failed = 0, 0
    for index, row in enumerate(targets, 1):
        if successful >= email_limit:
            logging.info(f"🛑 Email limit of {email_limit} reached! Stopping...")
            break

        email_addr = (row.get("email") or "").strip()
        name = (row.get("name") or "").strip()
        company = (row.get("company") or "").strip() or DEFAULT_COMPANY
        if not email_addr:
            continue

        logging.info(f"📧 [{index}/{len(targets)}] → {email_addr} (Hi {name or '—'} | {company}) - Sent: {successful}")

        if send_email(email_addr, name, resume_path, company):
            successful += 1
            if not DRY_RUN:
                row["sent"] = "true"
                save_recipients(csv_path, rows, fieldnames)
        else:
            failed += 1

        if index < len(targets) and successful < email_limit:
            wait_time = random.randint(min_delay, max_delay)
            logging.info(f"⏳ Waiting {wait_time}s before next email...")
            time.sleep(wait_time)

    if not DRY_RUN:
        save_recipients(csv_path, rows, fieldnames)

    sent_total = sum(1 for r in rows if _truthy(r.get("sent")))
    logging.info("📈 Referral round complete!")
    logging.info(f"✅ Sent this run: {successful}  |  ❌ Failed: {failed}")
    logging.info(f"📊 Total sent: {sent_total}/{len(rows)}")


if __name__ == "__main__":
    logging.info("🚀 Referral mailer started")
    logging.info(f"📧 Sender: {SENDER_NAME} <{SMTP_USER}>")

    csv_file = CSV_FILE
    resume_path = "resume.pdf"

    if resume_path and os.path.exists(resume_path):
        logging.info(f"📎 Resume found: {resume_path}")
    else:
        logging.warning(f"⚠️  Resume not found: {resume_path} - emails will be sent without attachment")
        resume_path = None

    process(csv_file, resume_path, min_delay=35, max_delay=45, email_limit=475)
    logging.info("🏁 Referral mailer finished")
