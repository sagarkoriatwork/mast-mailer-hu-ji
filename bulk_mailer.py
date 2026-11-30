import os
import csv
import sys
import html
import smtplib
import random
import time
import base64
import logging
from datetime import datetime, timedelta, timezone
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from dotenv import load_dotenv

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

# Load environment variables
load_dotenv()

SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", 587))
SMTP_USER = os.getenv("SMTP_USER")
SMTP_PASS = os.getenv("SMTP_PASS")
SENDER_NAME = os.getenv("SENDER_NAME", "Sagar Kori")

# Second sender is optional. When SMTP_USER_2 / SMTP_PASS_2 are set, emails alternate
# between the two accounts (1st address -> account 1, 2nd -> account 2, ...).
SMTP_USER_2 = os.getenv("SMTP_USER_2")
SMTP_PASS_2 = os.getenv("SMTP_PASS_2")
ACCOUNTS = [(SMTP_USER, SMTP_PASS)]
if SMTP_USER_2 and SMTP_PASS_2:
    ACCOUNTS.append((SMTP_USER_2, SMTP_PASS_2))

# Recipient queue. Each run emails the first BATCH_SIZE rows of SOURCE_CSV and moves
# every address it handled into USED_CSV, so nobody is ever emailed twice.
SOURCE_CSV = "queue.csv"
USED_CSV = "queue_used.csv"
SOURCE_FIELDS = ["email", "company_name"]
USED_FIELDS = ["email", "company_name", "sent_at", "status"]
BATCH_SIZE = 50
# Stop the run early after this many back-to-back failures (bad login, network, quota).
MAX_CONSECUTIVE_FAILURES = 3

# Send only around Japan's working day: weekdays 06:00–19:59 JST. Japan has no daylight saving, so a fixed UTC+9 offset is exact.
# The GitHub Actions cron targets the same window; this check also catches runs that
# GitHub starts late. Set IGNORE_SEND_WINDOW=true to send outside it (manual runs).
JST = timezone(timedelta(hours=9), "JST")
SEND_START_HOUR_JST = 6
SEND_END_HOUR_JST = 20  # exclusive
IGNORE_SEND_WINDOW = os.getenv("IGNORE_SEND_WINDOW", "false").strip().lower() in ("true", "1", "yes")

# Optional open-tracking. Set TRACKING_URL to your Apps Script web-app URL to embed
# a 1x1 pixel keyed to each recipient, so opens get logged to your Sheet. Leave it
# unset (the default) to disable — no pixel is added and behaviour is unchanged.
TRACKING_URL = os.getenv("TRACKING_URL", "").strip()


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


def _display_company(company_name):
    return "your company" if company_name in ("NA", "", None) else company_name


def create_apply_content(company_name):
    """The application email (plain Gmail-style layout, key phrases in bold)."""
    has_company = company_name not in ("NA", "", None)
    subject = f"AI Engineer | Sagar Kori | {company_name}" if has_company else "AI Engineer | Sagar Kori"
    company = html.escape(_display_company(company_name))

    html_content = f"""
    <html>
    <body style="font-family: Arial, Helvetica, sans-serif; font-size: 14px; line-height: 1.5; color: #222;">
        <p>Hi,</p>

        <p>I’m interested in the <b>Software/AI Engineer</b> role at <b>{company}</b>.</p>

        <p>• <b>~2 years</b> hands on software engineering experience including internships.</p>

        <p>• Strong <b>system design and backend engineering</b> experience, building <b>high performance and scalable applications</b> using <b>Node.js, Python, Go, Java, Next.js, PostgreSQL, MongoDB, DynamoDB, Redis, Kafka, Docker and Kubernetes</b>.</p>

        <p>• Built a <b>Claude Code alternative</b> for my company from scratch, used by <b>500+ engineers</b>.</p>

        <p>• Built <b>Beacon</b> from scratch, an <b>Agentic AI + RAG platform</b> with <b>document processing, OCR, embeddings, hybrid search, context management, tool calling and agent workflows</b>.</p>

        <p>• Built <b>DataDawg</b>, a <b>real time AI observability SDK</b> for tracking <b>LLM latency, hallucinations, loops, token usage, cost and failures</b>, identify unexpected usage in real-time and avoid sudden increases in <b>AI costs</b>.</p>

        <p>• Solved <b>1000+ DSA problems.</b></p>

        <p>• <b>Google Summer of Code 2025 selected.</b></p>

        <p>I’d really appreciate a <b>referral or profile consideration.</b></p>

        <p>Thanks,<br>Sagar Kori</p>
    </body>
    </html>
    """
    return subject, html_content


def send_email(to_email, company_name, resume_path=None, account=None):
    """Send the application email via SMTP.

    Returns "sent"; "rejected" when the server refuses this address (retrying won't
    help); or "error" for anything else (login, network, quota) worth retrying later.
    """
    smtp_user, smtp_pass = account or ACCOUNTS[0]
    subject, html_content = create_apply_content(company_name)
    html_content = _inject_tracking(html_content, to_email)

    try:
        # Create message (use 'mixed' for attachments, not 'alternative')
        msg = MIMEMultipart('mixed')
        msg['From'] = f"{SENDER_NAME} <{smtp_user}>"
        msg['To'] = to_email
        msg['Subject'] = subject

        # Attach HTML content
        html_part = MIMEText(html_content, 'html')
        msg.attach(html_part)

        # Attach resume if provided
        if resume_path and os.path.exists(resume_path):
            with open(resume_path, "rb") as attachment:
                part = MIMEBase('application', 'octet-stream')
                part.set_payload(attachment.read())
            encoders.encode_base64(part)
            part.add_header(
                'Content-Disposition',
                'attachment; filename= "Sagar_Kori_Resume.pdf"'
            )
            msg.attach(part)

        # Connect and send
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as smtp:
            smtp.starttls()
            smtp.login(smtp_user, smtp_pass)
            smtp.send_message(msg)

        logging.info(f"✅ Sent to {to_email} ({company_name}) from {smtp_user}")
        return "sent"

    except smtplib.SMTPRecipientsRefused as e:
        logging.error(f"🚫 Address refused, won't retry: {to_email} ({company_name}): {e}")
        return "rejected"
    except Exception as e:
        logging.error(f"❌ Failed to send to {to_email} ({company_name}): {e}")
        return "error"


def read_rows(csv_path):
    """Read a CSV into a list of dicts (empty list if the file doesn't exist)."""
    if not os.path.exists(csv_path):
        return []
    with open(csv_path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_rows(csv_path, fieldnames, rows):
    """Atomically rewrite a CSV."""
    tmp_path = csv_path + ".tmp"
    with open(tmp_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    os.replace(tmp_path, csv_path)


def in_send_window(now=None):
    """True on weekdays between SEND_START_HOUR_JST and SEND_END_HOUR_JST, Japan time."""
    now_jst = (now or datetime.now(timezone.utc)).astimezone(JST)
    return now_jst.weekday() < 5 and SEND_START_HOUR_JST <= now_jst.hour < SEND_END_HOUR_JST


def send_batch(source_csv, used_csv, resume_path=None, batch_size=BATCH_SIZE, min_delay=30, max_delay=30):
    """Email the next `batch_size` addresses in the queue and move each one to the used list.

    Both files are saved after every send, so a crash can never cause a re-send. An
    address that fails with a temporary error stays in the queue for the next run.
    """
    queue = read_rows(source_csv)
    used = read_rows(used_csv)
    used_emails = {(r.get("email") or "").strip().lower() for r in used}

    # Drop blank rows and any address already in the used list (e.g. a run that was
    # interrupted between saving the two files).
    pending = [r for r in queue
               if (r.get("email") or "").strip() and (r.get("email") or "").strip().lower() not in used_emails]
    if len(pending) != len(queue):
        logging.info(f"🧹 Removed {len(queue) - len(pending)} blank/already-used rows from {source_csv}")
        write_rows(source_csv, SOURCE_FIELDS, pending)

    logging.info(f"📂 {len(pending)} addresses left in {source_csv}; sending up to {batch_size} this run")
    if not pending:
        logging.info("✅ Queue is empty. Nothing to send.")
        return 0

    sent = consecutive_failures = attempt = 0
    for row in list(pending):
        if sent >= batch_size:
            break

        email_addr = row["email"].strip()
        company_name = (row.get("company_name") or "").strip() or "NA"
        account = ACCOUNTS[attempt % len(ACCOUNTS)]
        attempt += 1
        status = send_email(email_addr, company_name, resume_path, account)

        if status in ("sent", "rejected"):
            consecutive_failures = 0
            sent += status == "sent"
            pending.remove(row)
            used.append({
                "email": email_addr,
                "company_name": company_name,
                "sent_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "status": status,
            })
            # Save the used list first: if the run dies between the two writes, the
            # address is in both files and gets cleaned out of the queue next run.
            write_rows(used_csv, USED_FIELDS, used)
            write_rows(source_csv, SOURCE_FIELDS, pending)
        else:
            consecutive_failures += 1
            if consecutive_failures >= MAX_CONSECUTIVE_FAILURES:
                logging.error(f"🛑 {consecutive_failures} failures in a row; stopping this run.")
                break

        # Fixed 30-second gap between emails
        if sent < batch_size and pending:
            time.sleep(random.randint(min_delay, max_delay))

    logging.info(f"📈 Sent this run: {sent} | Left in {source_csv}: {len(pending)} | Total in {used_csv}: {len(used)}")
    return sent


if __name__ == "__main__":
    now_jst = datetime.now(timezone.utc).astimezone(JST)
    logging.info(f"🚀 Bulk mailer started ({now_jst:%a %Y-%m-%d %H:%M} JST)")

    if not IGNORE_SEND_WINDOW and not in_send_window():
        logging.info(f"🌙 Outside the send window (weekdays {SEND_START_HOUR_JST:02d}:00–"
                     f"{SEND_END_HOUR_JST:02d}:00 JST). Nothing sent.")
        sys.exit(0)

    logging.info(f"📧 Sender: {SENDER_NAME} <{', '.join(u for u, _ in ACCOUNTS)}>")

    resume_path = "resume.pdf"  # Set to None if no resume
    if resume_path and os.path.exists(resume_path):
        logging.info(f"📎 Resume found: {resume_path}")
    else:
        logging.warning(f"⚠️  Resume not found: {resume_path} - emails will be sent without attachment")
        resume_path = None

    send_batch(SOURCE_CSV, USED_CSV, resume_path)
    logging.info("🏁 Bulk mailer finished")
