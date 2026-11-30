# 📧 Bulk Mailer with GitHub Actions

Automated bulk email sender that runs daily at 10:30 AM (Monday-Friday) using GitHub Actions.

## 🚀 Features

- **Dynamic Email Content**: Personalized emails with company names
- **HTML Formatting**: Professional email layout
- **Resume Attachment**: Automatically attaches your resume
- **Automated Scheduling**: Runs Monday-Friday at 10:30 AM
- **Comprehensive Logging**: Detailed console logs and artifacts
- **Spam Protection**: Random delays between emails

## 📋 Setup Instructions

### 1. Repository Setup (Private Repo)
1. Ensure your repository is set to **Private**
2. Push this code to your GitHub repository (including `recipients.csv` and `resume.pdf`)
3. Go to your repository settings → Secrets and variables → Actions

### 2. Required GitHub Secrets
Add only the email configuration secrets (same values as in `.env.example`):

#### Email Configuration:
- `SMTP_HOST`: `smtp.gmail.com`
- `SMTP_PORT`: `587`
- `SMTP_USER`: Your Gmail address (e.g., `sagarkoriatwork@gmail.com`)
- `SMTP_PASS`: Your Gmail App Password (16-character password)
- `SENDER_NAME`: `"Sagar Kori"`

💡 **Tip:** Use the same values from your local `.env` file

### 3. Files in Repository
Since this is a **private repository**, these files are committed directly:
- ✅ `recipients.csv`: Your recipient list with company names
- ✅ `resume.pdf`: Your resume file (automatically attached to emails)

### 3. Schedule Configuration

The workflow runs at **10:30 AM UTC** Monday-Friday. To adjust timezone:

```yaml
# For IST (UTC+5:30), run at 5:00 AM UTC to get 10:30 AM IST
- cron: '0 5 * * 1-5'

# For EST (UTC-5), run at 3:30 PM UTC to get 10:30 AM EST  
- cron: '30 15 * * 1-5'
```

### 4. Manual Trigger
You can manually trigger the workflow:
1. Go to Actions tab in your repository
2. Select "Daily Bulk Mailer"
3. Click "Run workflow"

## 📁 File Structure

```
bulk-mailer/
├── .github/
│   └── workflows/
│       └── daily-mailer.yml    # GitHub Actions workflow
├── bulk_mailer.py              # Main script
├── requirements.txt            # Python dependencies
├── .env                        # Local environment (not in repo)
├── recipients.csv              # Recipients list (in private repo)
├── resume.pdf                  # Resume file (in private repo)
├── .gitignore                  # Git ignore rules
└── README.md                   # This file
```

## 🔧 Local Development

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Create `.env` file from example:**
   ```bash
   # Copy the example file
   cp .env.example .env
   
   # Edit .env with your actual values
   # Fill in your Gmail credentials and app password
   ```

3. **Create `recipients.csv`:**
   ```csv
   email,company_name
   test@example.com,Test Company
   ```

4. **Run locally:**
   ```bash
   python bulk_mailer.py
   ```

## 📊 Monitoring

- **Logs**: Check the Actions tab for detailed execution logs
- **Artifacts**: Download log files from completed workflow runs
- **Email Status**: Each email attempt is logged with success/failure status

## ⚡ Email Content

**Subject:** `Important: Regarding opportunities at [Company Name]`

**Content:** Professional introduction highlighting:
- Google Summer of Code 2025 selection
- EkStep Foundation internship via C4GT 2024
- 1000+ DSA problems solved
- Resume attachment
- Contact information

## 🔒 Security Notes

- All sensitive data is stored in GitHub Secrets
- CSV files and credentials are in `.gitignore`
- App passwords are used instead of account passwords
- Base64 encoding for file attachments

## 🚨 Important Reminders

1. **Gmail App Password**: Must have 2FA enabled to generate app passwords
2. **Rate Limiting**: Random delays prevent spam filter triggers
3. **Timezone**: Adjust cron schedule for your timezone
4. **Monitoring**: Check Actions tab regularly for any failures