import os
import tempfile
import time
from datetime import datetime
from decimal import Decimal
from typing import Optional
from dotenv import load_dotenv
from llama_cloud import LlamaCloud
import yagmail
from models import Fund, CapitalCall
from utils.capital_call_pdf_extraction_schema import CapitalCallExtraction
from utils.util_classes import EmailSender
from persistance.port import DatabasePort

load_dotenv()


def upload_pdf(uploaded_file) -> Optional[str]:
    """
    Save uploaded PDF to temporary directory.
    Returns path to temporary file or None on error.
    """
    try:
        temp_dir = tempfile.mkdtemp()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"capital_call_{timestamp}.pdf"
        temp_pdf_path = os.path.join(temp_dir, filename)
        
        # Streamlit uploaded files have .read() method
        with open(temp_pdf_path, 'wb') as f:
            f.write(uploaded_file.read())
        
        return temp_pdf_path
        
    except Exception as e:
        print(f"[ERROR] Error saving PDF: {str(e)}")
        return None

def extract_capital_call_data_from_pdf(pdf_path: str) -> Optional[CapitalCallExtraction]:
    """
    Extract capital call data from PDF using LlamaParse.
    Returns CapitalCallExtraction object or None on error.
    """
    try:
        # Initialize LlamaCloud client
        api_key = os.getenv("LLAMA_CLOUD_API_KEY")
        if not api_key:
            raise ValueError("LLAMA_CLOUD_API_KEY not found in environment")
        
        client = LlamaCloud(api_key=api_key)
        
        # Upload file
        file = client.files.create(file=pdf_path, purpose="extract")
        
        # Create extraction job
        job = client.extract.create(
            file_input=file.id,
            configuration={
                "data_schema": CapitalCallExtraction.model_json_schema(),
                "tier": "agentic",
                "cite_sources": True,
                "prompt": "Extract capital call information. Focus on extracting the fields that exist in the Capital Call schema class. If a field is not included in the file, return a None value for that field. Return the quantity field as a Decimal object and not as a string",
            },
        )
        
        # Poll for completion (max 60 seconds)
        max_attempts = 30
        attempt = 0
        while job.status not in ("COMPLETED", "FAILED", "CANCELLED") and attempt < max_attempts:
            time.sleep(2)
            job = client.extract.get(job.id)
            attempt += 1
        
        if job.status == "COMPLETED":
            # Parse result into Pydantic model
            extracted_data = CapitalCallExtraction(**job.extract_result)
            return extracted_data
        else:
            print(f"[ERROR] Extraction job failed with status: {job.status}")
            return None
            
    except Exception as e:
        print(f"[ERROR] Error extracting data from PDF: {str(e)}")
        return None

def validate_capital_call(extracted_data: CapitalCallExtraction, fund: Fund, db: DatabasePort) -> tuple[bool, str]:
    """
    Validate capital call against business rules.
    
    Validation checks:
    0. Fund exists   
    1. Commitment Check: Amount does not exceed remaining commitment
    2. Wire Verification: IBAN matches approved wire instructions
    3. Currency Match: Currency matches fund currency
    4. Check Swift if available in extracted_data
    
    Returns:
        tuple[bool, str]: (is_valid, error_message)
    """
    
    # Check 0: Fund exists
    if fund is None:
        return False, (
            f"Fund not found: '{extracted_data.fund_name}' does not exist in database with the provided IBAN. "
            f"Please verify the fund name and IBAN in the file."
        )

    # Check 1: Commitment Check
    requested_amount = Decimal(str(extracted_data.quantity))
    remaining = fund.remaining_commitment
    
    if requested_amount > remaining:
        return False, (
            f"Commitment exceeded: Requested {requested_amount:,.2f} {fund.currency} "
            f"but only {remaining:,.2f} {fund.currency} remaining "
            f"(Commitment: {fund.commitment:,.2f}, Funded: {fund.funded:,.2f})"
        )
    
    # Check 2: Wire Verification (IBAN)
    if extracted_data.iban != fund.iban:
        return False, (
            f"IBAN mismatch (Alert!):\n"
            f"  • PDF IBAN: {extracted_data.iban}\n"
            f"  • Approved IBAN: {fund.iban}\n"
            f"This could be a fraudulent capital call notice."
        )
    
    # Check 3: Currency Match
    if extracted_data.currency != fund.currency:
        return False, (
            f"Currency mismatch: PDF shows {extracted_data.currency} "
            f"but fund uses {fund.currency}"
        )
    
    # Check 4: SWIFT verification (optional, warning only)
    if extracted_data.swift and extracted_data.swift != fund.swift:
        # This is a warning, not a blocker
        warning = (
            f"SWIFT code differs:\n"
            f"  • PDF: {extracted_data.swift}\n"
            f"  • Approved: {fund.swift}\n"
            f"Please verify before approval."
        )
        # Return valid but with warning message
        return True, warning

    # Check 5: Capital Call duplicate check
    if db.capital_call_exists(fund.id, extracted_data.execution_date):
        return False, (
            f"Duplicate capital call detected: A capital call already exists for fund '{fund.name}' "
            f"with execution date {extracted_data.execution_date}. "
            f"Please verify before approval"
        )
    
    # All checks passed
    return True, "All validations passed"

def validate_capital_call_status(execution_date: Optional[datetime]) -> str:
    """
    Determine capital call status based on execution date.
    
    Args:
        execution_date: Execution date or None if not executed
    
    Returns:
        str: 'executed' if execution_date is set, 'pending' otherwise
    """
    if execution_date and execution_date <= datetime.now():
        return 'executed'
    else:
        return 'pending'

'''--------------------------EMAIL FUNCTIONS--------------------------'''

CAPITAL_CALL_EMAIL_SUBJECT = "Capital Call Notification"
CAPITAL_CALL_EMAIL_MESSAGE_PLAIN = "Good morning, this is an email confirming that the due quantity of [QUANTITY] [CURRENCY] for the capital call of Fund: [FUND NAME] with IBAN: [IBAN] has been received correctly."
CAPITAL_CALL_EMAIL_MESSAGE_HTML = """
<html>
  <body>
    <p>Good morning,</p>
    <p>This is an email confirming that the due quantity of <i>[QUANTITY] [CURRENCY]</i> for the capital call of Fund: <i>[FUND NAME]<i> with IBAN: <i>[IBAN]</i> has been received correctly.</p>
    <p>Best regards,</p>
    Calibrium Team
  </body>
</html>
"""

class CapitalCallEmail(EmailSender):
    def __init__(self, subject: str, message_plain: str, message_html: str):
        self.subject = subject
        self.message_plain = message_plain
        self.message_html = message_html
    
    def send_email(self, destination_email: str, fund: Fund, capital_call: CapitalCall):
        body_plain = self.message_plain.replace("[FUND NAME]", fund.name).replace("[IBAN]", fund.iban).replace("[QUANTITY]", str(capital_call.quantity)).replace("[CURRENCY]", fund.currency)
        body_html = self.message_html.replace("[FUND NAME]", fund.name).replace("[IBAN]", fund.iban).replace("[QUANTITY]", str(capital_call.quantity)).replace("[CURRENCY]", fund.currency)
        
        yag = yagmail.SMTP(self.source_email, self.google_email_password)

        yag.send(
            to=destination_email,
            subject=self.subject,
            contents=[body_html, body_plain],
        )

        print(f"Email enviado a {destination_email}")
        
        return 200



