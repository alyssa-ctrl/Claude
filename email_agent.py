#!/usr/bin/env python3
"""
AI Gmail Email Agent
Powered by Claude (claude-opus-4-6) + Gmail API

This agent automatically:
  1. Reads your unread INBOX emails (not archived)
  2. Categorizes them by priority and type
  3. Drafts smart replies for emails that need responses
  4. Gives you a clean summary digest

Run:  python email_agent.py
"""

import os
import json
import base64
import pickle
from pathlib import Path
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime

import anthropic
from dotenv import load_dotenv
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

# Load environment variables from .env file
load_dotenv()

# Gmail API scopes — what permissions the agent needs
SCOPES = [
    'https://www.googleapis.com/auth/gmail.readonly',
    'https://www.googleapis.com/auth/gmail.compose',
    'https://www.googleapis.com/auth/gmail.modify',
]

# File paths
CREDENTIALS_FILE = 'credentials.json'  # Google OAuth credentials (you download this)
TOKEN_FILE = 'token.pickle'            # Saved auth token (auto-created after first login)


class GmailEmailAgent:
    """Your AI email assistant powered by Claude."""

    def __init__(self):
        print("Starting your AI Email Agent...")
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError(
                "ANTHROPIC_API_KEY not found! "
                "Please add it to your .env file (see .env.example)."
            )
        self.claude = anthropic.Anthropic(api_key=api_key)
        self.gmail = self._connect_to_gmail()
        self.user_email = self._get_user_email()
        print(f"Connected to Gmail as {self.user_email}")

    # ------------------------------------------------------------------ #
    #  Gmail connection                                                     #
    # ------------------------------------------------------------------ #

    def _connect_to_gmail(self):
        """Connect to Gmail using OAuth2. Opens a browser on first run."""
        creds = None

        # Load existing saved token if available
        if Path(TOKEN_FILE).exists():
            with open(TOKEN_FILE, 'rb') as f:
                creds = pickle.load(f)

        # If no valid credentials, log in
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                if not Path(CREDENTIALS_FILE).exists():
                    raise FileNotFoundError(
                        f"Missing {CREDENTIALS_FILE}!\n"
                        "Please follow Step 2 in README.md to download your "
                        "Google credentials file."
                    )
                flow = InstalledAppFlow.from_client_secrets_file(
                    CREDENTIALS_FILE, SCOPES
                )
                creds = flow.run_local_server(port=0)

            # Save the token so you don't have to log in every time
            with open(TOKEN_FILE, 'wb') as f:
                pickle.dump(creds, f)

        return build('gmail', 'v1', credentials=creds)

    def _get_user_email(self):
        """Get the authenticated user's email address."""
        profile = self.gmail.users().getProfile(userId='me').execute()
        return profile['emailAddress']

    # ------------------------------------------------------------------ #
    #  Fetch emails — INBOX ONLY (not archived)                            #
    # ------------------------------------------------------------------ #

    def get_unread_inbox_emails(self, max_emails=20):
        """
        Fetch unread emails from your INBOX only.

        The query 'label:INBOX is:unread' ensures archived emails are excluded.
        Archived emails in Gmail lose the INBOX label, so they won't appear here
        even if they remain unread.
        """
        print(f"\nFetching up to {max_emails} unread inbox emails...")

        results = self.gmail.users().messages().list(
            userId='me',
            q='label:INBOX is:unread',   # inbox only — archived emails excluded
            maxResults=max_emails,
        ).execute()

        message_refs = results.get('messages', [])

        if not message_refs:
            print("   No unread inbox emails found!")
            return []

        emails = []
        for ref in message_refs:
            msg = self.gmail.users().messages().get(
                userId='me',
                id=ref['id'],
                format='full',
            ).execute()
            emails.append(self._parse_email(msg))

        print(f"   Found {len(emails)} unread inbox emails")
        return emails

    def _parse_email(self, msg):
        """Extract useful fields from a raw Gmail message object."""
        headers = {
            h['name']: h['value']
            for h in msg['payload'].get('headers', [])
        }
        body = self._extract_body(msg['payload'])

        return {
            'id': msg['id'],
            'thread_id': msg['threadId'],
            'subject': headers.get('Subject', '(No Subject)'),
            'from': headers.get('From', 'Unknown'),
            'to': headers.get('To', ''),
            'date': headers.get('Date', ''),
            'body': body[:3000],   # cap length sent to Claude
            'snippet': msg.get('snippet', ''),
        }

    def _extract_body(self, payload):
        """Pull plain-text body out of a Gmail payload (handles nested parts)."""
        # Direct body data
        if payload.get('body', {}).get('data'):
            return base64.urlsafe_b64decode(
                payload['body']['data']
            ).decode('utf-8', errors='ignore')

        # Multi-part — prefer text/plain
        for part in payload.get('parts', []):
            if part['mimeType'] == 'text/plain' and part.get('body', {}).get('data'):
                return base64.urlsafe_b64decode(
                    part['body']['data']
                ).decode('utf-8', errors='ignore')

        # Fall back to HTML if no plain text found
        for part in payload.get('parts', []):
            if part['mimeType'] == 'text/html' and part.get('body', {}).get('data'):
                return base64.urlsafe_b64decode(
                    part['body']['data']
                ).decode('utf-8', errors='ignore')

        return ''

    # ------------------------------------------------------------------ #
    #  Claude: triage & analysis                                           #
    # ------------------------------------------------------------------ #

    def analyze_and_triage(self, emails):
        """
        Send all emails to Claude for categorization.
        Returns the same list with analysis fields added to each email dict.
        """
        if not emails:
            return []

        print("\nClaude is analyzing your emails...")

        email_list = ""
        for i, email in enumerate(emails, 1):
            email_list += (
                f"\nEmail {i}:\n"
                f"  From: {email['from']}\n"
                f"  Subject: {email['subject']}\n"
                f"  Date: {email['date']}\n"
                f"  Preview: {email['snippet']}\n"
                f"---\n"
            )

        response = self.claude.messages.create(
            model="claude-opus-4-6",
            max_tokens=4096,
            thinking={"type": "adaptive"},
            system=(
                f"You are an expert email assistant for {self.user_email}. "
                "Analyze each email and return a JSON array (one object per email, "
                "same order as provided). Each object must have these keys:\n"
                "  priority: 'urgent' | 'high' | 'normal' | 'low'\n"
                "  category: 'action_required' | 'needs_reply' | 'fyi' | "
                "'newsletter' | 'spam_likely'\n"
                "  summary: one-sentence summary of the email\n"
                "  action: brief description of what the recipient should do\n"
                "  should_draft_reply: true | false\n"
                "Return ONLY valid JSON — no markdown, no explanation."
            ),
            messages=[{
                "role": "user",
                "content": (
                    f"Please analyze these {len(emails)} inbox emails:\n\n{email_list}"
                ),
            }],
        )

        # Extract JSON from Claude's response
        try:
            analysis_text = next(
                block.text for block in response.content
                if block.type == "text"
            )
            analyses = json.loads(analysis_text)
            if not isinstance(analyses, list):
                analyses = [analyses]
        except (json.JSONDecodeError, StopIteration):
            print("   Could not parse analysis — using safe defaults")
            analyses = [
                {
                    "priority": "normal",
                    "category": "fyi",
                    "summary": "Email received",
                    "action": "Review manually",
                    "should_draft_reply": False,
                }
            ] * len(emails)

        # Merge analysis into email dicts
        for email, analysis in zip(emails, analyses):
            email.update(analysis)

        return emails

    # ------------------------------------------------------------------ #
    #  Claude: draft replies                                               #
    # ------------------------------------------------------------------ #

    def draft_reply(self, email):
        """Ask Claude to write a professional reply to the given email."""
        response = self.claude.messages.create(
            model="claude-opus-4-6",
            max_tokens=1024,
            thinking={"type": "adaptive"},
            system=(
                f"You are a professional email assistant writing on behalf of "
                f"{self.user_email}.\n"
                "Rules:\n"
                "- Be concise and professional\n"
                "- Match the tone of the original email\n"
                "- Never invent facts, dates, or commitments\n"
                "- If unsure what to say, write a polite acknowledgment\n"
                "- Return ONLY the email body — no subject line, no preamble"
            ),
            messages=[{
                "role": "user",
                "content": (
                    f"Draft a reply to this email:\n\n"
                    f"From: {email['from']}\n"
                    f"Subject: {email['subject']}\n"
                    f"Date: {email['date']}\n\n"
                    f"{email['body'][:2000]}"
                ),
            }],
        )
        return next(
            block.text for block in response.content if block.type == "text"
        )

    # ------------------------------------------------------------------ #
    #  Gmail: create drafts & mark read                                    #
    # ------------------------------------------------------------------ #

    def create_gmail_draft(self, email, reply_text):
        """Save a draft reply into your Gmail Drafts folder."""
        message = MIMEMultipart()
        message['To'] = email['from']
        message['From'] = self.user_email
        message['Subject'] = f"Re: {email['subject']}"
        message['In-Reply-To'] = email['id']
        message.attach(MIMEText(reply_text, 'plain'))

        raw = base64.urlsafe_b64encode(message.as_bytes()).decode()

        draft = self.gmail.users().drafts().create(
            userId='me',
            body={
                'message': {
                    'raw': raw,
                    'threadId': email['thread_id'],
                }
            },
        ).execute()
        return draft['id']

    def mark_as_read(self, email_id):
        """Mark a single email as read."""
        self.gmail.users().messages().modify(
            userId='me',
            id=email_id,
            body={'removeLabelIds': ['UNREAD']},
        ).execute()

    # ------------------------------------------------------------------ #
    #  Main run loop                                                        #
    # ------------------------------------------------------------------ #

    def run(self, max_emails=20, auto_draft=True, mark_read=False):
        """
        Run the full agent pipeline.

        Args:
            max_emails:  How many unread inbox emails to process (default 20)
            auto_draft:  Create draft replies in Gmail for emails that need them
            mark_read:   Mark processed emails as read (default False — safer!)
        """
        print("\n" + "=" * 60)
        print("  AI EMAIL AGENT  |  Powered by Claude")
        print("=" * 60)

        # 1. Fetch inbox-only unread emails
        emails = self.get_unread_inbox_emails(max_emails=max_emails)
        if not emails:
            print("\nYour inbox is clean — nothing to process.\n")
            return

        # 2. Analyze with Claude
        triaged = self.analyze_and_triage(emails)

        # 3. Print digest
        self._print_digest(triaged)

        # 4. Draft replies for emails that need them
        if auto_draft:
            reply_needed = [e for e in triaged if e.get('should_draft_reply')]
            if reply_needed:
                print(f"\nDrafting replies for {len(reply_needed)} email(s)...")
                for email in reply_needed:
                    try:
                        reply_text = self.draft_reply(email)
                        self.create_gmail_draft(email, reply_text)
                        print(f"   Draft saved: {email['subject'][:55]}")
                    except Exception as exc:
                        print(
                            f"   Could not draft reply for "
                            f"'{email['subject'][:40]}': {exc}"
                        )

        # 5. Optionally mark emails as read
        if mark_read:
            print("\nMarking emails as read...")
            for email in triaged:
                try:
                    self.mark_as_read(email['id'])
                except Exception:
                    pass

        print("\n" + "=" * 60)
        print("  Done! Check your Gmail Drafts folder for AI-written replies.")
        print("=" * 60 + "\n")

    # ------------------------------------------------------------------ #
    #  Display                                                              #
    # ------------------------------------------------------------------ #

    def _print_digest(self, emails):
        """Print a clean, prioritized summary of analyzed emails."""
        print(f"\nEMAIL DIGEST — {datetime.now().strftime('%B %d, %Y %I:%M %p')}")
        print("-" * 60)

        buckets = {'urgent': [], 'high': [], 'normal': [], 'low': []}
        for e in emails:
            bucket = e.get('priority', 'normal')
            buckets.setdefault(bucket, []).append(e)

        labels = {
            'urgent': 'URGENT',
            'high': 'HIGH PRIORITY',
            'normal': 'NORMAL',
            'low': 'LOW PRIORITY',
        }

        for level, label in labels.items():
            group = buckets.get(level, [])
            if not group:
                continue
            print(f"\n{label} ({len(group)})")
            for e in group:
                sender = e['from'][:35]
                subject = e['subject'][:40]
                print(f"   {sender:<35} | {subject}")
                action = e.get('action', '')
                if action:
                    print(f"   {'':35}   -> {action}")

        needs_reply = sum(1 for e in emails if e.get('should_draft_reply'))
        print(
            f"\nTotal: {len(emails)} emails  |  "
            f"Draft replies queued: {needs_reply}"
        )


# ------------------------------------------------------------------ #
#  Entry point                                                          #
# ------------------------------------------------------------------ #

def main():
    agent = GmailEmailAgent()
    agent.run(
        max_emails=20,    # Process up to 20 unread inbox emails
        auto_draft=True,  # Automatically create draft replies in Gmail
        mark_read=False,  # Leave emails as unread (change to True if you want)
    )


if __name__ == "__main__":
    main()
