"""Generate 6 realistic multi-page PDFs (2 organizations x 3 PDFs) and seed the dev database."""

import asyncio
import json
from pathlib import Path

import pymupdf
from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import dispose_engine, get_session_factory
from app.core.deps import AuthenticatedAdmin
from app.db.models import Assistant, Document, Organization, User
from app.modules.assistants.schemas import CreateAssistantRequest
from app.modules.assistants.service import AssistantService
from app.modules.auth.schemas import RegisterRequest
from app.modules.auth.service import AuthService
from app.modules.documents.service import DocumentService
from app.modules.ingestion.embedder import get_embedding_provider
from app.modules.ingestion.processor import DocumentIngestionProcessor
from app.modules.jobs.repository import JobRepository

ROOT_DIR = Path(__file__).resolve().parents[2]
SAMPLE_PDF_DIR = ROOT_DIR / "sample_data" / "pdfs"


ORGANIZATION_DOCS: dict[str, dict] = {
    "apex": {
        "org_name": "Apex University",
        "admin_name": "Dr. Elena Vance",
        "email": "admin@apex.edu",
        "password": "ApexPassword123!",
        "assistant_name": "Apex Scholarship & Student Policy Assistant",
        "assistant_desc": "Helps students check scholarship eligibility, housing rules, and academic appeal steps.",
        "welcome_message": "Welcome to Apex University Student Services! Ask about scholarships, campus housing, or academic appeals.",
        "pdfs": {
            "Scholarship_Rules.pdf": [
                (
                    "APEX UNIVERSITY — SCHOLARSHIP & FINANCIAL AID POLICY\n"
                    "Section 1: Overview & Scholarship Categories\n\n"
                    "Apex University offers three primary institutional awards each academic year:\n"
                    "1. Merit Scholarship: Tuition reduction of 50% for high-achieving undergraduate students.\n"
                    "2. Research Fellowship: Stipend of $4,500 per semester plus lab fee waiver for senior research.\n"
                    "3. Need-Based Opportunity Grant: Tuition support up to 40% based on verified household income.\n\n"
                    "All awards are reviewed annually and require continuous full-time enrollment (minimum 12 credits per semester)."
                ),
                (
                    "Section 2: Academic Eligibility Criteria\n\n"
                    "Merit Scholarship Eligibility Requirements:\n"
                    "- Academic Year: Applicant must be enrolled in their 2nd year (Sophomore) or 3rd year (Junior).\n"
                    "- First-year and fourth-year students are not eligible for the Merit Scholarship.\n"
                    "- Minimum Cumulative GPA: Applicant must maintain a cumulative GPA of at least 8.0 on a 10.0 scale.\n\n"
                    "Research Fellowship Eligibility Requirements:\n"
                    "- Academic Year: Open to 3rd year and 4th year students only.\n"
                    "- Minimum Cumulative GPA: At least 8.5 on a 10.0 scale plus faculty sponsor endorsement."
                ),
                (
                    "Section 3: Exclusions & Disqualifying Conditions\n\n"
                    "1. Existing Sports Scholarship Exclusion: Students who currently hold an active University Sports "
                    "Scholarship are NOT eligible to receive the Merit Scholarship simultaneously.\n"
                    "2. Disciplinary Standing: Any student on active academic or conduct probation is disqualified "
                    "from all institutional scholarships during the probation period.\n"
                    "3. Stacking Rule: Need-Based Opportunity Grants may be combined with Research Fellowships, "
                    "but total institutional aid cannot exceed 80% of annual tuition."
                ),
                (
                    "Section 4: Application Procedure & Escalation\n\n"
                    "Step 1: Log in to the Apex Financial Aid Portal and submit the Institutional Aid Form.\n"
                    "Step 2: Attach an official unofficial transcript and declare any existing athletic or external awards.\n"
                    "Step 3: Submit before the October 15 deadline for Fall consideration.\n\n"
                    "Special Cases: If an applicant has extenuating circumstances or conflicting award records, "
                    "the request is flagged for manual Scholarship Committee review within 10 business days."
                ),
            ],
            "Campus_Housing_Policy.pdf": [
                (
                    "APEX UNIVERSITY — CAMPUS HOUSING & RESIDENCE POLICY\n"
                    "Section 1: Dormitory Allocation & Quiet Hours\n\n"
                    "On-campus housing is guaranteed for all 1st-year undergraduates who apply by June 1. "
                    "Standard quiet hours run Sunday through Thursday from 10:00 PM to 7:00 AM, and Friday through "
                    "Saturday from 12:00 AM to 8:00 AM across all residence halls."
                ),
                (
                    "Section 2: Meal Plan Tiers & Cancellation\n\n"
                    "Resident students may select Unlimited Dining ($2,400/semester) or 14-Meals-Weekly ($1,950/semester). "
                    "Meal plan tier changes or cancellations for a 100% refund must be requested within the first "
                    "10 calendar days of the semester."
                ),
                (
                    "Section 3: Guest Registration & Safety Rules\n\n"
                    "Overnight guests must be registered at the hall front desk at least 24 hours in advance and may "
                    "stay a maximum of 3 consecutive nights in any 14-day period. Space heaters and open-coil appliances "
                    "are strictly prohibited in dormitory rooms."
                ),
            ],
            "Academic_Appeal_Procedure.pdf": [
                (
                    "APEX UNIVERSITY — ACADEMIC GRADE APPEAL PROCEDURE\n"
                    "Section 1: Grounds & Filing Window\n\n"
                    "Students may appeal a final course grade only on grounds of calculation error, procedural unfairness, "
                    "or documented grading policy deviation. Appeals must be filed within 14 calendar days after official "
                    "final grades are posted."
                ),
                (
                    "Section 2: Step-by-Step Appeal Workflow\n\n"
                    "Step 1: Email the course instructor within 7 days to request an informal grade breakdown.\n"
                    "Step 2: If unresolved, submit Form AA-204 with graded assignments to the Department Chair.\n"
                    "Step 3: The Department Chair convenes a two-faculty review panel within 10 business days."
                ),
                (
                    "Section 3: Dean Review & Final Determination\n\n"
                    "If either party contests the Department Chair's recommendation, a final written petition may be "
                    "submitted to the Academic Dean within 5 business days. The Academic Dean's determination is final "
                    "and recorded directly on the student's academic transcript."
                ),
            ],
        },
    },
    "novacare": {
        "org_name": "NovaCare Health",
        "admin_name": "Marcus Chen",
        "email": "admin@novacare.com",
        "password": "NovaPassword123!",
        "assistant_name": "NovaCare HR & Benefits Assistant",
        "assistant_desc": "Answers employee questions on medical/dental benefits, parental leave, remote work, and expenses.",
        "welcome_message": "Hi! I'm the NovaCare Health HR & Benefits Assistant. Ask me about insurance, leave, remote work, or expenses.",
        "pdfs": {
            "Employee_Benefits_Guide.pdf": [
                (
                    "NOVACARE HEALTH — EMPLOYEE BENEFITS GUIDE\n"
                    "Section 1: Medical & Dental Plan Tiers\n\n"
                    "NovaCare Health provides two comprehensive benefit tiers for eligible staff:\n"
                    "- NovaCare Standard Plan: $250 annual medical deductible, 80% coinsurance, and $1,000 annual dental cap.\n"
                    "- NovaCare Plus Plan: $0 medical deductible, 90% coinsurance, and $2,000 annual dental cap."
                ),
                (
                    "Section 2: Waiting Period & Enrollment Rules\n\n"
                    "Full-time employees working at least 30 hours per week become eligible for medical and dental "
                    "coverage after a 30-day onboarding window, effective on the first day of the following month. "
                    "Open enrollment changes occur annually from November 1 through November 20."
                ),
                (
                    "Section 3: Paid Parental Leave Eligibility\n\n"
                    "NovaCare provides 16 weeks of 100% paid parental leave under the following mandatory conditions:\n"
                    "- Employment Type: Employee must be full-time (working 30 or more hours per week).\n"
                    "- Tenure Requirement: Employee must have completed at least 12 months of continuous service prior to leave start.\n"
                    "- Exclusion: Part-time contractors and employees on unpaid administrative suspension are not eligible."
                ),
                (
                    "Section 4: Claims Reimbursement Procedure\n\n"
                    "Step 1: Obtain an itemized provider invoice showing CPT/CDT procedure codes.\n"
                    "Step 2: Upload the receipt to the NovaCare Benefits Portal within 60 days of service.\n"
                    "Step 3: Claims are audited and reimbursed via direct deposit within 7 business days."
                ),
            ],
            "Remote_Work_Policy.pdf": [
                (
                    "NOVACARE HEALTH — HYBRID & REMOTE WORK POLICY\n"
                    "Section 1: Eligibility Criteria\n\n"
                    "Remote or hybrid work arrangements are available to corporate and telehealth roles under two conditions:\n"
                    "1. Completion of the initial 90-day probation period with a 'Meets Expectations' review.\n"
                    "2. Written approval from the employee's direct department manager."
                ),
                (
                    "Section 2: Home Office Equipment Stipend\n\n"
                    "Approved hybrid and remote employees receive a one-time $750 home office stipend for ergonomic "
                    "chairs, monitors, or noise-canceling headsets. All remote connections must use the NovaCare "
                    "enterprise VPN and encrypted company-managed laptops."
                ),
                (
                    "Section 3: Core Collaboration Hours\n\n"
                    "Remote staff must maintain availability during core collaboration hours of 10:00 AM to 3:00 PM "
                    "local hub time and attend quarterly in-person team planning summits."
                ),
            ],
            "Expense_Reimbursement_SOP.pdf": [
                (
                    "NOVACARE HEALTH — EXPENSE REIMBURSEMENT SOP\n"
                    "Section 1: Travel & Meal Per-Diem Limits\n\n"
                    "Approved business travel meal expenses are reimbursed up to $75 per day domestic and $100 per day "
                    "international. Economy class airfare must be booked at least 14 days prior to travel via Concur."
                ),
                (
                    "Section 2: Receipt & Approval Requirements\n\n"
                    "Any single expense exceeding $25 requires an itemized merchant receipt showing date, items, and tax. "
                    "Expenses above $500 require pre-approval from a VP-level budget owner."
                ),
                (
                    "Section 3: Submission Deadlines & Payout\n\n"
                    "Expense reports must be submitted within 30 calendar days of travel completion. Approved reports "
                    "are paid out on the bi-weekly payroll cycle."
                ),
            ],
        },
    },
}


def build_pdf_bytes(pages: list[str]) -> bytes:
    """Create a clean multi-page PDF document using PyMuPDF."""
    doc = pymupdf.open()
    for idx, text in enumerate(pages, start=1):
        page = doc.new_page(width=612, height=792)
        rect = pymupdf.Rect(54, 54, 558, 738)
        page.insert_textbox(rect, text, fontsize=11, fontname="helv", lineheight=1.35)
        footer_rect = pymupdf.Rect(54, 748, 558, 775)
        page.insert_textbox(
            footer_rect, f"Page {idx} of {len(pages)}", fontsize=9, fontname="helv"
        )
    data = doc.tobytes()
    doc.close()
    return data


def write_sample_pdf_files() -> dict[str, dict[str, Path]]:
    """Write all sample PDFs to sample_data/pdfs/<org_key>/<filename>."""
    paths: dict[str, dict[str, Path]] = {}
    for org_key, spec in ORGANIZATION_DOCS.items():
        org_dir = SAMPLE_PDF_DIR / org_key
        org_dir.mkdir(parents=True, exist_ok=True)
        paths[org_key] = {}
        for filename, page_texts in spec["pdfs"].items():
            pdf_path = org_dir / filename
            pdf_path.write_bytes(build_pdf_bytes(page_texts))
            paths[org_key][filename] = pdf_path
    return paths


async def seed_database() -> dict[str, dict]:
    """Seed organizations, PDFs (indexed via real embedder), and assistants idempotently."""
    pdf_paths = write_sample_pdf_files()
    settings = get_settings()
    settings.storage_path.mkdir(parents=True, exist_ok=True)

    embedder = get_embedding_provider()
    processor = DocumentIngestionProcessor(embedder=embedder)
    factory = get_session_factory()

    summary: dict[str, dict] = {}

    for org_key, spec in ORGANIZATION_DOCS.items():
        async with factory() as session:
            existing_user = (
                await session.execute(select(User).where(User.email == spec["email"]))
            ).scalar_one_or_none()

            if existing_user is None:
                auth = await AuthService(session).register(
                    RegisterRequest(
                        organization_name=spec["org_name"],
                        full_name=spec["admin_name"],
                        email=spec["email"],
                        password=spec["password"],
                    )
                )
                org_id = auth.organization.id
                user_id = auth.user.id
                org_slug = auth.organization.slug
                max_docs = auth.organization.max_documents
            else:
                org = (
                    await session.execute(
                        select(Organization).where(
                            Organization.id == existing_user.organization_id
                        )
                    )
                ).scalar_one()
                org_id = org.id
                user_id = existing_user.id
                org_slug = org.slug
                max_docs = org.max_documents

        admin = AuthenticatedAdmin(
            user_id=user_id,
            organization_id=org_id,
            email=spec["email"],
            full_name=spec["admin_name"],
            role="admin",
            organization_name=spec["org_name"],
            organization_slug=org_slug,
            max_documents=max_docs,
        )

        # Upload and index each PDF if not already present
        for filename, pdf_path in pdf_paths[org_key].items():
            async with factory() as session:
                existing_doc = (
                    await session.execute(
                        select(Document).where(
                            Document.organization_id == org_id,
                            Document.original_filename == filename,
                        )
                    )
                ).scalar_one_or_none()

                if existing_doc is None:
                    upload_res = await DocumentService(session).upload_pdf(
                        admin=admin,
                        filename=filename,
                        content_type="application/pdf",
                        data=pdf_path.read_bytes(),
                    )
                    job_id = upload_res.job.id
                    doc_id = upload_res.document.id
                elif existing_doc.status != "indexed":
                    latest = await JobRepository(session).get_latest_for_documents(
                        org_id, [existing_doc.id]
                    )
                    job_id = latest[existing_doc.id].id if existing_doc.id in latest else None
                    doc_id = existing_doc.id
                else:
                    job_id = None
                    doc_id = existing_doc.id

            if job_id is not None:
                async with factory() as proc_session:
                    await processor.process_job(
                        proc_session,
                        job_id=job_id,
                        organization_id=org_id,
                        document_id=doc_id,
                    )

        # Ensure an active assistant exists
        async with factory() as session:
            existing_ast = (
                await session.execute(
                    select(Assistant).where(Assistant.organization_id == org_id)
                )
            ).scalar_one_or_none()
            ast_svc = AssistantService(session)
            if existing_ast is None:
                ast_resp = await ast_svc.create_assistant(
                    admin=admin,
                    payload=CreateAssistantRequest(
                        name=spec["assistant_name"],
                        description=spec["assistant_desc"],
                        welcome_message=spec["welcome_message"],
                    ),
                )
            else:
                ast_resp = ast_svc._to_response(existing_ast)

        summary[org_key] = {
            "organization_id": str(org_id),
            "organization_name": spec["org_name"],
            "admin_email": spec["email"],
            "assistant_url": ast_resp.assistant_url,
            "embed_url": ast_resp.embed_url,
            "token": ast_resp.assistant_url.split("/assistant/")[-1],
            "pdfs": list(spec["pdfs"].keys()),
        }

    await dispose_engine()
    return summary


if __name__ == "__main__":
    result = asyncio.run(seed_database())
    print(json.dumps(result, indent=2))
