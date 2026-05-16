import os
import json
import smtplib
import re
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv("config.env")

SYSTEM_PROMPT_FILE = "system_prompt.txt"


def load_system_prompt() -> str:
    if not os.path.exists(SYSTEM_PROMPT_FILE):
        raise FileNotFoundError(
            f"{SYSTEM_PROMPT_FILE} not found. Make sure it exists in the same directory."
        )
    with open(SYSTEM_PROMPT_FILE, "r", encoding="utf-8") as f:
        content = f.read()
    if "[FILL IN" in content:
        print("WARNING: system_prompt.txt still has unfilled placeholders. Edit it before running.")
    return content


def check_deals() -> list[dict]:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or api_key == "your_openai_api_key_here":
        raise ValueError("OPENAI_API_KEY is not set in config.env")

    client = OpenAI(api_key=api_key)
    system_prompt = load_system_prompt()

    today = datetime.now().strftime("%B %d, %Y")
    user_message = (
        f"Today is {today}. Search the web for current fast food deals and promotions in the Richmond, BC, Canada area "
        "available right now. Find deals from major fast food chains and evaluate them "
        "against my criteria. Return only deals that meet my good deal threshold as a "
        "JSON object."
    )

    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M')}] Querying OpenAI for deals...")

    response = client.responses.create(
        model="gpt-4o",
        tools=[{"type": "web_search_preview"}],
        instructions=system_prompt,
        input=user_message,
    )

    raw_text = response.output_text.strip()

    # Extract JSON from the response (handle markdown code blocks if present)
    json_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw_text, re.DOTALL)
    if json_match:
        raw_text = json_match.group(1)
    else:
        # Find the first { ... } block
        brace_match = re.search(r"\{.*\}", raw_text, re.DOTALL)
        if brace_match:
            raw_text = brace_match.group(0)

    try:
        result = json.loads(raw_text)
        return result.get("deals", [])
    except json.JSONDecodeError as e:
        print(f"Failed to parse JSON response: {e}")
        print(f"Raw response was:\n{raw_text[:500]}")
        return []


def send_email(deals: list[dict]) -> None:
    sender = os.getenv("EMAIL_SENDER")
    password = os.getenv("EMAIL_PASSWORD")
    recipients = [r.strip() for r in os.getenv("EMAIL_RECIPIENT", "").split(",") if r.strip()]
    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))

    if not sender or sender == "your_gmail_address@gmail.com":
        raise ValueError("EMAIL_SENDER is not configured in config.env")
    if not password or password == "your_16_char_app_password_here":
        raise ValueError("EMAIL_PASSWORD is not configured in config.env")
    if not recipients:
        raise ValueError("EMAIL_RECIPIENT is not configured in config.env")

    today = datetime.now().strftime("%B %d, %Y")
    subject = f"Fast Food Deal Alert — {len(deals)} deal(s) found! ({today})"

    # Plain text version
    text_lines = [f"Good fast food deals found on {today}:\n"]
    for i, deal in enumerate(deals, 1):
        text_lines.append(f"{i}. {deal.get('company', 'Unknown')}")
        text_lines.append(f"   Deal: {deal.get('deal', 'N/A')}")
        text_lines.append(f"   Value: {deal.get('value', 'N/A')}")
        text_lines.append(f"   Expires: {deal.get('expiry', 'Unknown')}")
        text_lines.append(f"   How to get it: {deal.get('how_to_get', 'N/A')}")
        text_lines.append("")
    text_body = "\n".join(text_lines)

    # HTML version
    html_rows = ""
    for deal in deals:
        html_rows += f"""
        <tr>
          <td style="padding:12px;font-weight:bold;font-size:16px;color:#c0392b;">
            {deal.get('company', 'Unknown')}
          </td>
        </tr>
        <tr>
          <td style="padding:4px 12px 2px;">
            <strong>Deal:</strong> {deal.get('deal', 'N/A')}
          </td>
        </tr>
        <tr>
          <td style="padding:2px 12px;">
            <strong>Value:</strong> {deal.get('value', 'N/A')}
          </td>
        </tr>
        <tr>
          <td style="padding:2px 12px;">
            <strong>Expires:</strong> {deal.get('expiry', 'Unknown')}
          </td>
        </tr>
        <tr>
          <td style="padding:2px 12px 12px;">
            <strong>How to get it:</strong> {deal.get('how_to_get', 'N/A')}
          </td>
        </tr>
        <tr><td style="border-top:1px solid #eee;"></td></tr>
        """

    html_body = f"""
    <html><body style="font-family:Arial,sans-serif;max-width:600px;margin:auto;padding:20px;">
      <h2 style="color:#c0392b;">Fast Food Deal Alert</h2>
      <p style="color:#555;">{len(deals)} deal(s) matching your criteria found on {today}:</p>
      <table width="100%" cellpadding="0" cellspacing="0"
             style="border:1px solid #ddd;border-radius:6px;overflow:hidden;">
        {html_rows}
      </table>
      <p style="color:#aaa;font-size:12px;margin-top:20px;">
        Sent by Fast Food Deal Finder &mdash; checks every 4 days.
      </p>
    </body></html>
    """

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = ", ".join(recipients)
    msg.attach(MIMEText(text_body, "plain"))
    msg.attach(MIMEText(html_body, "html"))

    with smtplib.SMTP(smtp_host, smtp_port) as server:
        server.starttls()
        server.login(sender, password)
        server.sendmail(sender, recipients, msg.as_string())

    print(f"Email sent to {', '.join(recipients)} with {len(deals)} deal(s).")


def run() -> None:
    print(f"\n{'='*50}")
    print(f"Fast Food Deal Check — {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("=" * 50)

    try:
        deals = check_deals()
    except Exception as e:
        print(f"Error checking deals: {e}")
        return

    if deals:
        print(f"Found {len(deals)} deal(s) matching your criteria:")
        for deal in deals:
            print(f"  • {deal.get('company')}: {deal.get('deal')}")
        try:
            send_email(deals)
        except Exception as e:
            print(f"Error sending email: {e}")
    else:
        print("No deals matching your criteria found. No email sent.")
