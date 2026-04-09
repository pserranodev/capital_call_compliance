import streamlit as st
from decimal import Decimal
from datetime import datetime
from persistance.adapters.postgresql.postgresql import PostgresAdapter
from models import Investor, Fund, CapitalCall
from utils.util_functions import (
    upload_pdf, 
    extract_capital_call_data_from_pdf, 
    validate_capital_call,
    CapitalCallEmail,
    CAPITAL_CALL_EMAIL_SUBJECT,
    CAPITAL_CALL_EMAIL_MESSAGE_PLAIN,
    CAPITAL_CALL_EMAIL_MESSAGE_HTML
)
import time

# Page config
st.set_page_config(
    page_title="Capital Call tracker",
    page_icon="🏦",
    layout="wide"
)

# Initialize database adapter (singleton pattern)
@st.cache_resource
def get_db_adapter():
    """Initialize PostgreSQL adapter with connection pooling."""
    return PostgresAdapter()

db = get_db_adapter()

# Title
st.title("🏦 Capital Call tracker for Funds - Admin")
st.markdown("---")

# Two columns layout
col1, col2 = st.columns(2)

# ============================================================================
# LEFT COLUMN: CREATE INVESTOR
# ============================================================================
with col1:
    st.header("👤 Create Investor")
    
    with st.form("create_investor_form"):
        investor_name = st.text_input(
            "Investor Name",
            placeholder="e.g., Acme Capital Partners"
        )
        
        submit_investor = st.form_submit_button("Create Investor", width="stretch")
        
        if submit_investor:
            if not investor_name.strip():
                st.error("⚠️ Investor name cannot be empty")
            else:
                try:
                    # Check if investor already exists
                    existing_id = db.get_investor_by_name(investor_name)
                    
                    if existing_id:
                        st.warning(f"ℹ️ Investor '{investor_name}' already exists")
                    else:
                        # Create new investor
                        new_investor_id = db.create_investor_by_name(investor_name)
                        st.success(f"✅ Investor '{investor_name}' created successfully!")
                        time.sleep(2)
                        st.rerun()
                        
                except Exception as e:
                    st.error(f"❌ Error creating investor: {str(e)}")

# ============================================================================
# RIGHT COLUMN: CREATE FUND
# ============================================================================
with col2:
    st.header("💼 Create Fund")
    
    with st.form("create_fund_form"):
        fund_name = st.text_input(
            "Fund Name",
            placeholder="e.g., Tech Growth Fund I"
        )
        
        investor_name_for_fund = st.selectbox(
            "Investor Name",
            db.get_all_investors().keys(),
            index=None
        )
        
        col_iban, col_swift = st.columns(2)
        with col_iban:
            iban = st.text_input("IBAN", placeholder="ES1234567890123456789012")
        with col_swift:
            swift = st.text_input("SWIFT/BIC", placeholder="ABCDESMMXXX")
        
        beneficiary_bank = st.text_input(
            "Beneficiary Bank",
            placeholder="e.g., Banco Santander"
        )
        
        col_currency, col_commitment = st.columns(2)
        with col_currency:
            currency = st.selectbox("Currency", ["EUR", "USD", "GBP"], index=None)
        with col_commitment:
            commitment = st.number_input(
                "Commitment Amount",
                min_value=0.0,
                step=100000.0,
                format="%.2f"
            )
        
        submit_fund = st.form_submit_button("Create Fund", width="stretch")
        
        if submit_fund:
            # Validation
            if not fund_name.strip():
                st.error("⚠️ Fund name cannot be empty")
            elif not investor_name_for_fund.strip():
                st.error("⚠️ Investor name cannot be empty")
            elif not iban.strip():
                st.error("⚠️ IBAN cannot be empty")
            elif not beneficiary_bank.strip():
                st.error("⚠️ Beneficiary bank cannot be empty")
            elif commitment <= 0:
                st.error("⚠️ Commitment must be greater than 0")
            else:
                try:
                    # Check if investor exists, create if not
                    investor_id = db.get_investor_by_name(investor_name_for_fund)
                    
                    if not investor_id:
                        investor_id = db.create_investor_by_name(investor_name_for_fund)
                        st.info(f"ℹ️ Created new investor: {investor_name_for_fund}")
                    
                    # Create Investor object
                    investor = Investor(
                        id=investor_id,
                        name=investor_name_for_fund
                    )
                    
                    # Create Fund object
                    fund = Fund(
                        id=None,  # Will be assigned by DB
                        name=fund_name,
                        investor=investor,
                        iban=iban,
                        swift=swift if swift.strip() else None,
                        beneficiary_bank=beneficiary_bank,
                        currency=currency,
                        commitment=Decimal(str(commitment)),
                        funded=Decimal("0.00")
                    )
                    
                    # Persist to database
                    new_fund_id = db.create_fund(fund)
                    
                    st.success(f"✅ Fund '{fund_name}' created successfully!")
                    time.sleep(2)
                    st.rerun()
                    
                except Exception as e:
                    st.error(f"❌ Error creating fund: {str(e)}")
                    st.exception(e)

# ============================================================================
# BOTTOM: VIEW EXISTING DATA
# ============================================================================

# Load all funds (used by multiple sections)
funds = db.get_all_funds()

# ============================================================================
# APPROVED WIRE INSTRUCTIONS
# ============================================================================
st.markdown("---")
st.header("🏦 Approved Wire Instructions")

if funds:
    st.info("� Below are the approved wire instructions for each fund. Use these for validation when processing capital calls.")
    
    # Create expandable sections for each fund
    for fund_name, fund in funds.items():
        with st.expander(f"{fund.name} - {fund.investor.name}", expanded=False):
            col1, col2 = st.columns(2)
            
            with col1:
                st.markdown("**Fund Details**")
                st.text(f"Fund Name: {fund.name}")
                st.text(f"Investor: {fund.investor.name}")
                st.text(f"Currency: {fund.currency}")
            
            with col2:
                st.markdown("**Wire Instructions**")
                st.text(f"IBAN: {fund.iban}")
                st.text(f"SWIFT: {fund.swift}")
                st.text(f"Bank: {fund.beneficiary_bank}")
else:
    st.info("No funds created yet. Create a fund above to see wire instructions.")

# ============================================================================
# COMMITMENT TRACKER DASHBOARD
# ============================================================================
st.markdown("---")
st.header("📊 Commitment Tracker Dashboard")

try:
    # Use already loaded funds
    if funds:
        # Calculate aggregate metrics
        total_commitment = sum(fund.commitment for fund in funds.values())
        total_funded = sum(fund.funded for fund in funds.values())
        total_remaining = sum(fund.remaining_commitment for fund in funds.values())
        
        # Top metrics row
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("Total Funds", len(funds))
        
        with col2:
            st.metric("Total Commitment", f"${total_commitment:,.0f}")
        
        with col3:
            st.metric("Total Funded", f"${total_funded:,.0f}")
        
        with col4:
            st.metric("Total Remaining", f"${total_remaining:,.0f}")
        
        st.markdown("---")
        
        # Summary table
        st.subheader("Summary Table")
        fund_data = []
        for fund_name, fund in funds.items():
            funded_pct = (fund.funded / fund.commitment * 100) if fund.commitment > 0 else 0
            fund_data.append({
                "Fund": fund.name,
                "Commitment": f"{fund.commitment:,.2f}",
                "Funded": f"{fund.funded:,.2f}",
                "Remaining": f"{fund.remaining_commitment:,.2f}",
                "% Funded": f"{funded_pct:.1f}%"
            })
        
        st.dataframe(fund_data, width="stretch")
        
        # Overall portfolio chart
        st.markdown("---")
        st.subheader("Portfolio Overview")
        
        col1, col2 = st.columns(2)
        
        with col1:
            # Pie chart: Funded vs Remaining
            import pandas as pd
            portfolio_data = pd.DataFrame({
                'Status': ['Funded', 'Remaining'],
                'Amount': [float(total_funded), float(total_remaining)]
            })
            st.write("**Total Portfolio Status**")
            st.bar_chart(portfolio_data.set_index('Status'))
        
        with col2:
            # Fund comparison
            fund_comparison = pd.DataFrame({
                'Fund': [fund.name for fund in funds.values()],
                'Commitment': [float(fund.commitment) for fund in funds.values()],
                'Funded': [float(fund.funded) for fund in funds.values()]
            })
            st.write("**Fund Comparison**")
            st.bar_chart(fund_comparison.set_index('Fund'))
        
    else:
        st.info("ℹ️ No funds in database yet. Create your first fund above!")
        
except Exception as e:
    st.error(f"❌ Error loading funds: {str(e)}")
    st.exception(e)

# ============================================================================
# PDF UPLOAD & CAPITAL CALL PROCESSING
# ============================================================================
st.markdown("---")
st.header("📄 Process Capital Call")

# Initialize session state
if 'uploaded_pdf_path' not in st.session_state:
    st.session_state.uploaded_pdf_path = None
if 'extracted_data' not in st.session_state:
    st.session_state.extracted_data = None
if 'validation_result' not in st.session_state:
    st.session_state.validation_result = None

# Step 1: Upload PDF
st.subheader("Step 1: Upload PDF")
uploaded_file = st.file_uploader(
    label="Choose a Capital Call PDF",
    type=['pdf'],
    help="Upload a capital call notice in PDF format"
)

if uploaded_file:
    st.success(f"✅ File uploaded: {uploaded_file.name}")
    
    if st.session_state.uploaded_pdf_path is None:
        temp_path = upload_pdf(uploaded_file)
        if temp_path:
            st.session_state.uploaded_pdf_path = temp_path
        else:
            st.error("❌ Error saving PDF")

# Step 2: Extract Data
if st.session_state.uploaded_pdf_path:
    st.markdown("---")
    st.subheader("Step 2: Extract Data")
    
    if st.button("Extract Capital Call Data", type="primary", width="stretch"):
        with st.spinner("Extracting data from file... This may take a few seconds..."):
            
            extracted = extract_capital_call_data_from_pdf(st.session_state.uploaded_pdf_path)
            
            if extracted:
                st.session_state.extracted_data = extracted
                st.success("✅ Data extracted successfully!")
            else:
                st.error("❌ Failed to extract data from PDF")

# Show extracted data
if st.session_state.extracted_data:
    st.markdown("---")
    st.subheader("📊 Extracted Data")
    
    data = st.session_state.extracted_data
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.metric("Fund Name", data.fund_name)
        st.metric("Amount", f"{data.quantity:,.2f} {data.currency}")
        st.metric("Execution Date", data.execution_date)
    
    with col2:
        st.metric("IBAN", data.iban)
        st.metric("SWIFT", data.swift or "N/A")
        st.metric("Bank", data.beneficiary_bank)

# Step 3: Validate
if st.session_state.extracted_data:
    st.markdown("---")
    st.subheader("Step 3: Validate Capital Call")
    
    if st.button("✅ Validate Information", type="primary", width="stretch"):
        
        with st.spinner("Validating against database..."):
            fund = db.get_fund_by_iban(st.session_state.extracted_data.iban)
            is_valid, message = validate_capital_call(extracted_data=st.session_state.extracted_data, fund=fund, db=db)
            st.session_state.validation_result = (is_valid, message)

# Show validation result
if st.session_state.validation_result:
    is_valid, message = st.session_state.validation_result
    
    st.markdown("---")
    st.subheader("🔍 Validation Result")
    
    if is_valid:
        st.info(message)
        
        # Show approve button
        if st.button("✔️ Approve & Execute Capital Call", type="primary", width="stretch"):
            try:
                # Get fund again to ensure fresh data
                fund = db.get_fund_by_iban(st.session_state.extracted_data.iban)
                
                if fund:
                    # Create and persist capital call record
                    capital_call = CapitalCall(
                        id=None,  # Will be assigned by DB
                        creation_date=datetime.now(),
                        fund=fund,
                        quantity=st.session_state.extracted_data.quantity,
                        execution_date=datetime.strptime(st.session_state.extracted_data.execution_date, "%Y-%m-%d"),
                        status='executed'
                    )
                    
                    # Persist capital call to database
                    capital_call_id = db.create_capital_call(capital_call)
                    capital_call.id = capital_call_id  # Update with DB-assigned ID
                    # Update funded amount
                    fund.increase_funded_field(st.session_state.extracted_data.quantity)
                    
                    # Persist fund update to database
                    db.update_funded_amount_by_id(fund)
                    
                    
                    st.success(f"✅ Capital Call approved! Fund '{fund.name}' funded amount updated.")
                    st.info(f"New funded: {fund.funded:,.2f} {fund.currency} | Remaining: {fund.remaining_commitment:,.2f} {fund.currency}")
                    
                    # Send confirmation email
                    try:
                        # Initialize email sender
                        email_sender = CapitalCallEmail(
                            subject=CAPITAL_CALL_EMAIL_SUBJECT,
                            message_plain=CAPITAL_CALL_EMAIL_MESSAGE_PLAIN,
                            message_html=CAPITAL_CALL_EMAIL_MESSAGE_HTML
                        )
                        
                        # Get destination email from environment or use investor contact
                        destination_email = 'pserranogc.ch@gmail.com'  # TODO: Add email field to Investor model
                        
                        # Send email
                        with st.spinner("Sending confirmation email..."):
                            email_sender.send_email(
                                destination_email=destination_email,
                                fund=fund,
                                capital_call=capital_call
                            )
                        
                        st.success(f"📧 Confirmation email sent to {destination_email}")
                        
                    except Exception as email_error:
                        st.warning(f"⚠️ Capital call approved but email failed: {str(email_error)}")
                        st.info("Fund updated successfully, but please send confirmation email manually.")
                    
                    # Clear state after approval
                    time.sleep(5)
                    st.session_state.uploaded_pdf_path = None
                    st.session_state.extracted_data = None
                    st.session_state.validation_result = None
                    st.rerun()
                else:
                    st.error("❌ Fund not found. Cannot approve capital call.")
                    
            except Exception as e:
                st.error(f"❌ Error approving capital call: {str(e)}")
                st.exception(e)
    else:
        st.error("VALIDATION FAILED")
        st.warning(message)
        st.info("⚠️ Please review the capital call notice and correct any issues.")

# Reset button
if st.session_state.uploaded_pdf_path or st.session_state.extracted_data:
    st.markdown("---")
    if st.button("🔄 Reset & Upload New PDF", width="stretch"):
        st.session_state.uploaded_pdf_path = None
        st.session_state.extracted_data = None
        st.session_state.validation_result = None
        st.rerun()