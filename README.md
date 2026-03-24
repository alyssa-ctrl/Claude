# AI Gmail Email Agent

This is your personal AI email assistant. Every time you run it, it will:

1. **Read** your unread inbox emails (not archived — inbox only)
2. **Prioritize** them (Urgent / High / Normal / Low)
3. **Summarize** what action each email needs
4. **Draft replies** for emails that need a response and save them to your Gmail Drafts

You review and send the drafts — the agent never sends anything automatically.

---

## Setup Guide (Step by Step)

### What you need
- A Mac or PC
- Python 3.9 or newer ([download here](https://www.python.org/downloads/))
- A free Anthropic API key
- Your Gmail account

---

### Step 1 — Get your Anthropic API key

1. Go to [console.anthropic.com](https://console.anthropic.com/)
2. Create a free account and log in
3. Click **API Keys** → **Create Key**
4. Copy the key (it starts with `sk-ant-...`)

---

### Step 2 — Set up Google Gmail access

This lets the agent read and draft emails on your behalf.

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Click **Select a project** → **New Project** → name it `email-agent` → **Create**
3. In the search bar, search **Gmail API** → click it → click **Enable**
4. Go to **APIs & Services** → **OAuth consent screen**
   - Choose **External** → **Create**
   - Fill in App name: `Email Agent`, your email, and your email again for support
   - Click **Save and Continue** through all steps
   - On the **Test users** screen, add your Gmail address → **Save**
5. Go to **APIs & Services** → **Credentials** → **Create Credentials** → **OAuth client ID**
   - Application type: **Desktop app**
   - Name: `Email Agent`
   - Click **Create**
6. Click **Download JSON** — save this file as `credentials.json` in the same folder as this project

---

### Step 3 — Download this project

```bash
git clone https://github.com/alyssa-ctrl/claude.git
cd claude
```

---

### Step 4 — Install Python dependencies

Open Terminal (Mac) or Command Prompt (Windows) in the project folder:

```bash
# Create a virtual environment (keeps things tidy)
python3 -m venv .venv

# Activate it
source .venv/bin/activate          # Mac/Linux
# OR
.venv\Scripts\activate             # Windows

# Install required packages
pip install -r requirements.txt
```

---

### Step 5 — Add your API key

1. Copy the example file:
   ```bash
   cp .env.example .env
   ```
2. Open `.env` in any text editor
3. Replace `your_anthropic_api_key_here` with your actual key from Step 1
4. Save the file

---

### Step 6 — First run (authorize Gmail)

```bash
python email_agent.py
```

A browser window will open asking you to log in to Google and grant permission.
After you approve, the agent will start running automatically.

> **Note:** You may see "Google hasn't verified this app" — click **Advanced** → **Go to Email Agent (unsafe)**. This is normal for personal apps you build yourself.

---

## Running the agent

After the first setup, just run:

```bash
source .venv/bin/activate    # activate environment first
python email_agent.py
```

Or use the shortcut:

```bash
chmod +x run.sh   # only needed once
./run.sh
```

---

## Schedule it to run automatically

### Mac — every morning at 8am

```bash
crontab -e
```

Add this line (replace `/path/to/claude` with your actual folder path):

```
0 8 * * * cd /path/to/claude && .venv/bin/python email_agent.py >> agent.log 2>&1
```

### Windows — Task Scheduler

1. Open **Task Scheduler** from the Start Menu
2. Click **Create Basic Task** → name it `Email Agent`
3. Set trigger to **Daily** at your preferred time
4. Action: **Start a program** → browse to `.venv\Scripts\python.exe`, argument: `email_agent.py`, start-in: your project folder

---

## Customize the agent

Open `email_agent.py` and find the `main()` function at the bottom:

```python
def main():
    agent = GmailEmailAgent()
    agent.run(
        max_emails=20,    # Process more or fewer emails
        auto_draft=True,  # Set False to skip draft creation
        mark_read=False,  # Set True to mark emails as read after processing
    )
```

---

## What the agent does NOT do

- It **never sends emails** — only saves drafts for you to review
- It **never deletes emails**
- It only reads **unread inbox emails** (archived emails are ignored)
- Your emails are sent to the Claude API — see [Anthropic's privacy policy](https://www.anthropic.com/legal/privacy)

---

## Files in this project

| File | Purpose |
|------|---------|
| `email_agent.py` | The main agent code |
| `requirements.txt` | Python packages needed |
| `.env` | Your secret API key (you create this) |
| `.env.example` | Template for `.env` |
| `credentials.json` | Google OAuth credentials (you download this) |
| `token.pickle` | Auto-saved login token (auto-created on first run) |
| `run.sh` | Quick launch script |

---

## Troubleshooting

**"ANTHROPIC_API_KEY not found"** — Make sure you created `.env` and added your key (Step 5)

**"Missing credentials.json"** — Download it from Google Cloud Console (Step 2)

**"This app isn't verified"** — Click Advanced → Go to Email Agent. Safe for your own app.

**Agent runs but finds no emails** — Make sure you have unread emails in your **Inbox** (not just archived)
