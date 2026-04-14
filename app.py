"""
AI Workflow Agency — Client Onboarding Server
=============================================
Serves the intake form and generates a customised draft_replies.py
plus a welcome summary for each new client.

How to run:
  1. pip install flask
  2. cd onboarding
  3. python app.py
  4. Open http://localhost:5000 in your browser
"""

import os
import re
from datetime import datetime

from flask import Flask, render_template, request

# ── App Setup ────────────────────────────────────────────────────────────────

app = Flask(__name__)

# All generated client folders live here
CLIENTS_DIR = os.path.join(os.path.dirname(__file__), "clients")


# ── Routes ───────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    """Serve the intake form."""
    return render_template("form.html")


@app.route("/onboard", methods=["POST"])
def onboard():
    """
    Process the submitted form, create the client folder, generate files,
    and show the success page.
    """

    # ── 1. Read form data ────────────────────────────────────────────────────
    business_name  = request.form.get("business_name",  "").strip()
    industry       = request.form.get("industry",       "").strip()
    tone           = request.form.get("tone",           "professional")
    phone          = request.form.get("phone",          "").strip()
    email_addr     = request.form.get("email",          "").strip()
    special_offers = request.form.get("special_offers", "").strip()

    # Collect up to 5 services (skip blank ones)
    services = []
    for i in range(1, 6):
        svc = request.form.get(f"service_{i}", "").strip()
        if svc:
            services.append(svc)

    # ── 2. Create a safe folder name ─────────────────────────────────────────
    # Strip characters that are invalid in folder names, collapse spaces to underscores
    safe = re.sub(r"[^\w\s-]", "", business_name).strip()
    safe = re.sub(r"\s+", "_", safe)
    timestamp    = datetime.now().strftime("%Y%m%d_%H%M")
    folder_name  = f"{safe}_{timestamp}"
    client_dir   = os.path.join(CLIENTS_DIR, folder_name)
    os.makedirs(client_dir, exist_ok=True)

    # ── 3. Generate and save draft_replies.py ────────────────────────────────
    script_content = build_script(
        business_name, industry, tone, services, phone, email_addr, special_offers
    )
    script_path = os.path.join(client_dir, "draft_replies.py")
    with open(script_path, "w", encoding="utf-8") as f:
        f.write(script_content)

    # ── 4. Generate and save welcome_summary.txt ─────────────────────────────
    summary_content = build_summary(
        business_name, industry, tone, services, phone, email_addr,
        special_offers, folder_name
    )
    summary_path = os.path.join(client_dir, "welcome_summary.txt")
    with open(summary_path, "w", encoding="utf-8") as f:
        f.write(summary_content)

    # ── 5. Show success page ─────────────────────────────────────────────────
    return render_template(
        "success.html",
        business_name = business_name,
        industry      = industry,
        tone          = tone,
        services      = services,
        folder_name   = folder_name,
        files         = ["draft_replies.py", "welcome_summary.txt"],
    )


# ── Script Generator ─────────────────────────────────────────────────────────

def build_script(business_name, industry, tone, services, phone, email_addr, special_offers):
    """
    Return a fully customised draft_replies.py as a string.

    We use repr() to embed arbitrary string values safely — it handles all
    quote escaping automatically, producing valid Python string literals.
    We avoid f-strings in the generated script to sidestep template escaping
    issues; string concatenation is used for the prompt instead.
    """

    # ── Build the REPLY_INSTRUCTIONS value ───────────────────────────────────
    tone_map = {
        "friendly":     "warm, friendly, and conversational",
        "professional": "professional, helpful, and solution-focused",
        "formal":       "formal, polished, and highly professional",
    }
    tone_desc      = tone_map.get(tone, "professional, helpful, and solution-focused")
    services_text  = ", ".join(services)

    instruction_parts = [
        f"You are a {tone_desc} customer service representative for {business_name}, a {industry} business.",
        "Write a warm, personalised reply email to the customer's enquiry.",
        "Always address them by their first name.",
        "Acknowledge specifically what they have asked about.",
        f"The business specialises in: {services_text}.",
        f"Invite them to get in touch: phone {phone} or email {email_addr}.",
    ]
    if special_offers:
        instruction_parts.append(
            f"If relevant, mention this offer or guarantee: {special_offers}."
        )
    instruction_parts += [
        "Keep the email to no more than 4 short paragraphs.",
        "Do NOT include a subject line. Start directly with the greeting, e.g. 'Hi Sarah,'.",
        "Sign off with the business name.",
    ]
    instructions = " ".join(instruction_parts)

    # ── repr() gives us safely escaped Python string literals ────────────────
    bn_repr   = repr(business_name)
    ph_repr   = repr(phone)
    em_repr   = repr(email_addr)
    inst_repr = repr(instructions)
    divider   = "=" * (len("Lead Response Drafter — ") + len(business_name))

    # ── Assemble the script ───────────────────────────────────────────────────
    # Note: {{ and }} inside this f-string produce literal { and } in the output.
    # \\n inside this f-string produces \n in the output, which Python later
    # interprets as a newline character when the generated script is executed.
    return f'''"""
Lead Response Drafter — {business_name}
{divider}
Reads leads from leads.csv, uses the Claude AI API to draft a personalised
reply email for each lead, and saves the results to replies.csv.

Client:   {business_name}
Industry: {industry}
Generated by AI Workflow Agency Onboarding System
"""

import csv
import os
import anthropic


# ─────────────────────────────────────────────────────────────────────────────
#  SETTINGS  (generated from your onboarding form — edit freely)
# ─────────────────────────────────────────────────────────────────────────────

BUSINESS_NAME  = {bn_repr}
BUSINESS_PHONE = {ph_repr}
BUSINESS_EMAIL = {em_repr}

REPLY_INSTRUCTIONS = {inst_repr}

INPUT_FILE  = "leads.csv"
OUTPUT_FILE = "replies.csv"

# ─────────────────────────────────────────────────────────────────────────────


def load_leads(filepath):
    """Read leads from a CSV file and return them as a list of dictionaries."""
    leads = []
    with open(filepath, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            leads.append(row)
    print("Loaded " + str(len(leads)) + " lead(s) from " + filepath)
    return leads


def draft_reply(client, lead):
    """Ask Claude to draft a personalised reply email for a single lead."""
    prompt = (
        "Business name: " + BUSINESS_NAME + "\\n\\n"
        "Customer name:   " + lead["name"] + "\\n"
        "Customer email:  " + lead["email"] + "\\n"
        "Customer phone:  " + lead["phone"] + "\\n\\n"
        "Their enquiry:\\n" + lead["enquiry"] + "\\n\\n"
        "Reply instructions:\\n" + REPLY_INSTRUCTIONS
    )

    response = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=512,
        messages=[
            {{"role": "user", "content": prompt}}
        ]
    )
    return response.content[0].text.strip()


def save_replies(replies, filepath):
    """Write the drafted replies to a CSV file."""
    fieldnames = ["name", "email", "drafted_reply"]
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(replies)
    print("Saved " + str(len(replies)) + " reply/replies to " + filepath)


def main():
    # Check that the API key is available
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print(
            "ERROR: ANTHROPIC_API_KEY is not set.\\n"
            "  Windows:   set ANTHROPIC_API_KEY=your-key-here\\n"
            "  Mac/Linux: export ANTHROPIC_API_KEY=your-key-here"
        )
        return

    client = anthropic.Anthropic(api_key=api_key)

    if not os.path.exists(INPUT_FILE):
        print(
            "ERROR: Could not find " + INPUT_FILE + ".\\n"
            "Place your leads CSV in the same folder as this script."
        )
        return

    leads = load_leads(INPUT_FILE)

    results = []
    for i, lead in enumerate(leads, start=1):
        name = lead.get("name", "Unknown")
        print(
            "  [" + str(i) + "/" + str(len(leads)) + "]"
            " Drafting reply for " + name + " ...",
            end=" ", flush=True
        )
        try:
            reply_text = draft_reply(client, lead)
            results.append({{
                "name":          lead["name"],
                "email":         lead["email"],
                "drafted_reply": reply_text,
            }})
            print("done.")
        except Exception as e:
            print("FAILED — " + str(e))
            results.append({{
                "name":          lead["name"],
                "email":         lead["email"],
                "drafted_reply": "ERROR: " + str(e),
            }})

    save_replies(results, OUTPUT_FILE)
    print("\\nAll done! Open " + OUTPUT_FILE + " to review the drafted replies.")


if __name__ == "__main__":
    main()
'''


# ── Summary Generator ─────────────────────────────────────────────────────────

def build_summary(business_name, industry, tone, services, phone, email_addr,
                  special_offers, folder_name):
    """Return a plain-text welcome summary as a string."""

    now           = datetime.now().strftime("%d %B %Y at %H:%M")
    services_block = "\n".join(f"  • {s}" for s in services)
    offers_block  = (
        f"\nOffers / Guarantees:\n  {special_offers}\n"
        if special_offers else ""
    )

    return f"""
╔══════════════════════════════════════════════════════════════╗
║         AI WORKFLOW AGENCY — CLIENT SETUP SUMMARY           ║
╚══════════════════════════════════════════════════════════════╝

Generated: {now}

CLIENT DETAILS
──────────────────────────────────────────────────────────────
  Business Name : {business_name}
  Industry      : {industry}
  Phone         : {phone}
  Email         : {email_addr}
  Reply Tone    : {tone.capitalize()}

SERVICES CONFIGURED
──────────────────────────────────────────────────────────────
{services_block}
{offers_block}
FILES IN THIS FOLDER
──────────────────────────────────────────────────────────────
  draft_replies.py     ← Run this script to process leads
  welcome_summary.txt  ← This file

HOW TO USE YOUR SCRIPT
──────────────────────────────────────────────────────────────
  1. Copy your leads.csv into this folder.
     (Required columns: name, email, phone, enquiry)

  2. Open a terminal in this folder and run:
        python draft_replies.py

  3. The AI will draft a personalised reply for each lead and
     save the results to replies.csv in this same folder.

ENVIRONMENT VARIABLE NEEDED
──────────────────────────────────────────────────────────────
  Windows:   set ANTHROPIC_API_KEY=your-key-here
  Mac/Linux: export ANTHROPIC_API_KEY=your-key-here

──────────────────────────────────────────────────────────────
  Questions? Contact your AI Workflow Agency account manager.
──────────────────────────────────────────────────────────────
"""


# ── Entry Point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    os.makedirs(CLIENTS_DIR, exist_ok=True)
    print("─" * 55)
    print("  AI Workflow Agency — Client Onboarding Server")
    print("─" * 55)
    print("  Open your browser and go to: http://localhost:5000")
    print("  Press Ctrl+C to stop the server.")
    print("─" * 55)
    app.run(debug=True, port=5000)
