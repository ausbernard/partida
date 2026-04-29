# app/services/document_service.py
"""Document service — async rewrite for Phase 2.
All operations scoped to household via member_id verification."""

import logging
from datetime import datetime, timezone

from app.models.document import (
    DocumentStatus,
    DocumentType,
    FamilyDocument,
    PersonalDocument,
)
from app.models.member import Member
from app.schemas.document import (
    BinaryMetadata,
    DateSensitiveMetadata,
    FixedValidityMetadata,
    ProcessMetadata,
    SharedMetadata,
)
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

# ── Title → doc_key mapping (must match LEAD_TIMES / VALIDITY_WINDOWS keys) ─
_TITLE_TO_DOC_KEY: dict[str, str] = {
    # ── Space format (onboarding / seed.py) ──────────────────────────────────
    "Passport":                          "passport",
    "Two Passport Photos":               "passport_photos",
    "Official Forms":                    "official_forms",
    "FBI Background Check":              "fbi_background_check",
    "FBI Background Check Apostilled":   "fbi_apostilled",
    "Portuguese Tax Number (NIF)":       "nif",
    "Drivers License Color Copy":        "drivers_license",
    "Flight Tickets":                    "flight_tickets",
    "Proof of Accommodation":            "proof_of_accommodation",
    "Proof of Means of Subsistence":     "proof_of_subsistence",
    "Portuguese Bank Account Extract":   "portuguese_bank_account",
    "Printed Official Checklist":        "printed_checklist",
    "Tax Return":                        "tax_return",
    "Personal Statement":                "personal_statement",
    "Travel Insurance":                  "travel_insurance",
    "Marriage Certificate":              "marriage_certificate",
    "Marriage Certificate Apostilled":   "marriage_certificate_apostilled",
    "Birth Certificate":                 "birth_certificate",
    "Birth Certificate Apostilled":      "birth_certificate_apostilled",
    # ── Underscore format (seed_phase1.py legacy) ────────────────────────────
    "Two_Passport_Photos":                        "passport_photos",
    "Official_Forms":                             "official_forms",
    "FBI_Background_Check":                       "fbi_background_check",
    "Copies_FBI_Background_Check_Apostilled":     "fbi_apostilled",
    "Portuguese_Tax_Number_NIF":                  "nif",
    "Drivers_License_Color_Copy":                 "drivers_license",
    "Flight_Tickets":                             "flight_tickets",
    "Proof_Accommodation":                        "proof_of_accommodation",
    "Proof_Means_Subsistence":                    "proof_of_subsistence",
    "Portuguese_Bank_Account_Extract":            "portuguese_bank_account",
    "Printed_Official_Checklist":                 "printed_checklist",
    "Tax_Return":                                 "tax_return",
    "Personal_Statement":                         "personal_statement",
    "Travel_Insurance":                           "travel_insurance",
}

# ── Document templates by role ──────────────────────────────────────────────
_ADULT_PERSONAL_DOCS = [
    "Passport",
    "Two Passport Photos",
    "Official Forms",
    "FBI Background Check",
    "Portuguese Tax Number (NIF)",
    "Drivers License Color Copy",
    "Flight Tickets",
]

_CHILD_PERSONAL_DOCS = [
    "Passport",
    "Two Passport Photos",
    "Official Forms",
    "Flight Tickets",
    "Birth Certificate",
]

_SPOUSE_PERSONAL_DOCS = [
    "Marriage Certificate",
]

_FAMILY_DOCS = [
    "Proof of Accommodation",
    "Proof of Means of Subsistence",
    "Portuguese Bank Account Extract",
    "Printed Official Checklist",
    "Tax Return",
    "Personal Statement",
    "Travel Insurance",
]

_TYPE_TO_SCHEMA = {
    DocumentType.BINARY:          BinaryMetadata,
    DocumentType.DATE_SENSITIVE:  DateSensitiveMetadata,
    DocumentType.FIXED_VALIDITY:  FixedValidityMetadata,
    DocumentType.PROCESS:         ProcessMetadata,
    DocumentType.SHARED:          SharedMetadata,
}

logger = logging.getLogger(__name__)


# ============================================
# SEED DOCUMENTS FOR A NEW HOUSEHOLD
# ============================================
async def seed_household_documents(
    db: AsyncSession,
    household_id: int,
    adult_member_ids: list[int],
    child_member_ids: list[int],
    spouse_member_ids: list[int] | None = None,
) -> None:
    """Create the standard document set for a newly onboarded household.
    spouse_member_ids — subset of adult_member_ids who are partners/spouses;
                        they get marriage_certificate + apostilled on top of adult docs.
    Must be called within an open transaction — caller commits."""
    spouse_member_ids = spouse_member_ids or []
    all_member_ids = adult_member_ids + child_member_ids

    # Personal docs
    personal_docs = []
    for member_id in adult_member_ids:
        for title in _ADULT_PERSONAL_DOCS:
            personal_docs.append(PersonalDocument(
                title=title, member_id=member_id,
                doc_key=_TITLE_TO_DOC_KEY.get(title),
                status=DocumentStatus.NOT_STARTED, depends_on_ids=[],
            ))
    for member_id in spouse_member_ids:
        for title in _SPOUSE_PERSONAL_DOCS:
            personal_docs.append(PersonalDocument(
                title=title, member_id=member_id,
                doc_key=_TITLE_TO_DOC_KEY.get(title),
                status=DocumentStatus.NOT_STARTED, depends_on_ids=[],
            ))
    for member_id in child_member_ids:
        for title in _CHILD_PERSONAL_DOCS:
            personal_docs.append(PersonalDocument(
                title=title, member_id=member_id,
                doc_key=_TITLE_TO_DOC_KEY.get(title),
                status=DocumentStatus.NOT_STARTED, depends_on_ids=[],
            ))
    db.add_all(personal_docs)
    await db.flush()  # need IDs for dependency links

    # Apostilled docs — depend on their base doc
    apostille_docs = []

    # FBI Apostilled — adults only
    for member_id in adult_member_ids:
        fbi_result = await db.execute(
            select(PersonalDocument).where(
                PersonalDocument.member_id == member_id,
                PersonalDocument.title == "FBI Background Check",
            )
        )
        fbi_doc = fbi_result.scalar_one()
        apostille_docs.append(PersonalDocument(
            title="FBI Background Check Apostilled",
            member_id=member_id,
            doc_key=_TITLE_TO_DOC_KEY.get("FBI Background Check Apostilled"),
            status=DocumentStatus.NOT_STARTED,
            depends_on_ids=[fbi_doc.id],
        ))

    # Marriage Certificate Apostilled — spouse members only
    for member_id in spouse_member_ids:
        mc_result = await db.execute(
            select(PersonalDocument).where(
                PersonalDocument.member_id == member_id,
                PersonalDocument.title == "Marriage Certificate",
            )
        )
        mc_doc = mc_result.scalar_one()
        apostille_docs.append(PersonalDocument(
            title="Marriage Certificate Apostilled",
            member_id=member_id,
            doc_key=_TITLE_TO_DOC_KEY.get("Marriage Certificate Apostilled"),
            status=DocumentStatus.NOT_STARTED,
            depends_on_ids=[mc_doc.id],
        ))

    # Birth Certificate Apostilled — children only
    for member_id in child_member_ids:
        bc_result = await db.execute(
            select(PersonalDocument).where(
                PersonalDocument.member_id == member_id,
                PersonalDocument.title == "Birth Certificate",
            )
        )
        bc_doc = bc_result.scalar_one()
        apostille_docs.append(PersonalDocument(
            title="Birth Certificate Apostilled",
            member_id=member_id,
            doc_key=_TITLE_TO_DOC_KEY.get("Birth Certificate Apostilled"),
            status=DocumentStatus.NOT_STARTED,
            depends_on_ids=[bc_doc.id],
        ))

    db.add_all(apostille_docs)

    # Family docs shared across all members
    db.add_all([
        FamilyDocument(
            title=title,
            household_id=household_id,
            member_ids=all_member_ids,
            doc_key=_TITLE_TO_DOC_KEY.get(title),
            status=DocumentStatus.NOT_STARTED,
            depends_on_ids=[],
        )
        for title in _FAMILY_DOCS
    ])
    logger.info(
        f"Documents seeded | household_id={household_id} "
        f"adults={adult_member_ids} children={child_member_ids}"
    )


# ============================================
# HELPER: VERIFY MEMBER BELONGS TO HOUSEHOLD
# ============================================
async def verify_member_in_household(
    db: AsyncSession,
    member_id: int,
    household_id: int
) -> Member:
    
    """Multi-tenant guard — verify member belongs to household before any document operation."""
    
    result = await db.execute(
        select(Member).where(
            Member.id == member_id,
            Member.household_id == household_id
        )
    )
    
    member = result.scalar_one_or_none()
    
    if not member:
        logger.warning(f"Member ID {member_id} not found in household ID {household_id}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Member not found in household"
        )
    
    logger.debug(f"Verified member ID {member_id} belongs to household ID {household_id}")
    return member

# ============================================
# GET DOCUMENTS FOR MEMBER
# ============================================
async def get_member_documents(
    db: AsyncSession,
    member_id: int,
    household_id: int
) -> dict:
    """Get all personal and family documents for a member.
    Verifies member belongs to household first."""
    
    await verify_member_in_household(db, member_id, household_id)
    
    # personal documents
    personal_result = await db.execute(
        select(PersonalDocument).where(
            PersonalDocument.member_id == member_id
        )
    )
    
    personal_docs = personal_result.scalars().all()
    
    family_result = await db.execute(
        select(FamilyDocument).where(
            FamilyDocument.member_ids.contains([member_id])
        )
    )
    
    family_docs = family_result.scalars().all()
    
    all_docs = [doc.to_dict() for doc in personal_docs]
    all_docs += [doc.to_dict() for doc in family_docs]
    all_docs.sort(key=lambda d: d["id"])

    # resolve dependency IDs to titles
    title_map = {d["id"]: d["title"] for d in all_docs}
    for doc in all_docs:
        doc["depends_on"] = [
            title_map.get(dep_id, f"#{dep_id}") for dep_id in doc["depends_on"]
        ]

    logger.debug(f"Found {len(all_docs)} documents for member_id={member_id}")
    return all_docs

# ============================================
# GET DOCUMENT STATUS
# ============================================
async def get_document_status(
    db: AsyncSession,
    document_id: int
) -> str | None:
    """Get document status by id. Checks personal then family documents."""
    personal = await db.execute(
        select(PersonalDocument).where(PersonalDocument.id == document_id)
    )
    
    doc = personal.scalar_one_or_none()
    if doc:
        logger.debug(f"Found document_id={document_id} in personal documents with status={doc.status.value}")
        return doc.status.value
    
    family = await db.execute(
        select(FamilyDocument).where(FamilyDocument.id == document_id)
    )
    doc = family.scalar_one_or_none()
    if doc:
        logger.debug(f"Found document_id={document_id} in family documents with status={doc.status.value}")
        return doc.status.value

    logger.warning(f"Document ID {document_id} not found in personal or family documents")
    return None

# ============================================
# UPDATE DOCUMENT STATUS
# ============================================
async def update_document_status(
    db: AsyncSession,
    document_id: int,
    member_id: int,
    household_id: int,
    new_status: str
) -> dict:
    """Update a document's status.
    Guards:
        - Member must belong to household
        - Member must have access to the document
        - Dependencies must be finished before marking finished
    """
    
    await verify_member_in_household(db, member_id, household_id)
    
    # Fetch from both tables — IDs can collide across personal/family tables
    personal_result = await db.execute(
        select(PersonalDocument).where(PersonalDocument.id == document_id)
    )
    personal_doc = personal_result.scalar_one_or_none()

    family_result = await db.execute(
        select(FamilyDocument).where(FamilyDocument.id == document_id)
    )
    family_doc = family_result.scalar_one_or_none()

    # Prefer personal doc when it belongs to this member (unambiguous).
    # Fall back to family doc only when no matching personal doc exists.
    if personal_doc and personal_doc.member_id == member_id:
        doc = personal_doc
        is_family = False
    elif family_doc and member_id in (family_doc.member_ids or []):
        doc = family_doc
        is_family = True
    elif personal_doc:
        doc = personal_doc
        is_family = False
    else:
        doc = None
        is_family = False

    if not doc:
        logger.warning(f"Document ID {document_id} not found for update")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document {document_id} not found"
        )

    # verify member access
    if is_family:
        if member_id not in doc.member_ids:
            logger.warning(f"Member ID {member_id} does not have access to family document ID {document_id}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Member not authorized for this document"
            )
    else:
        if doc.member_id != member_id:
            logger.warning(f"Member ID {member_id} does not have access to personal document ID {document_id}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Document does not belong to this member"
            )
    
    # check dependencies if advancing status (anything except reverting to not_started)
    if new_status != "not_started" and doc.depends_on_ids:
        unfinished_titles = []
        for dep_id in doc.depends_on_ids:
            dep_status = await get_document_status(db, dep_id)
            if dep_status != "finished":
                # look up the title for a friendly message
                for table in (PersonalDocument, FamilyDocument):
                    dep_result = await db.execute(select(table).where(table.id == dep_id))
                    dep_doc = dep_result.scalar_one_or_none()
                    if dep_doc:
                        unfinished_titles.append(dep_doc.title)
                        break
                else:
                    unfinished_titles.append(f"#{dep_id}")

        if unfinished_titles:
            title_list = " and ".join(unfinished_titles)
            logger.info(f"Blocked: document {document_id} requires [{title_list}] to be finished first")
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Complete first: {title_list}"
            )
            
    #update status
    doc.status = DocumentStatus(new_status)
    doc.last_updated = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(doc)
    
    logger.info(f"Document status updated | document_id={document_id} new_status={new_status}")
    return doc.to_dict()

# ============================================
# GET SUMMARY STATS
# ============================================
async def get_summary_stats(
    db: AsyncSession,
    household_id: int,
) -> dict:
    """Aggregate stats for the summary template.
    Returns all context vars the summary fragment expects."""

    from app.services.member_service import get_all_household_members

    members = await get_all_household_members(db, household_id)
    member_ids = [m.id for m in members]
    member_labels = {m.id: m.display_name for m in members}

    # fetch all personal docs for this household in one query
    personal_result = await db.execute(
        select(PersonalDocument).where(
            PersonalDocument.member_id.in_(member_ids)
        ).order_by(PersonalDocument.id)
    )
    personal_docs = [d.to_dict() for d in personal_result.scalars().all()]

    # fetch all family docs for this household
    family_result = await db.execute(
        select(FamilyDocument).where(
            FamilyDocument.household_id == household_id
        ).order_by(FamilyDocument.id)
    )
    family_docs = [d.to_dict() for d in family_result.scalars().all()]

    # ── per-member stats ───────────────────────────────────────────────────
    member_stats = {}
    for m in members:
        m_docs = [d for d in personal_docs if d["family_member_id"] == m.id]
        # each family doc counts once per member
        m_docs_all = m_docs + [d for d in family_docs if m.id in d["member_ids"]]
        member_stats[m.id] = {
            "total":    len(m_docs_all),
            "finished": sum(1 for d in m_docs_all if d["status"] == "finished"),
            "inprog":   sum(1 for d in m_docs_all if d["status"] == "in_progress"),
            "blocked":  sum(1 for d in m_docs_all if d["status"] == "blocked"),
        }

    # ── grouped personal docs (by title, for overview table) ──────────────
    grouped_personal: dict[str, list] = {}
    for d in personal_docs:
        grouped_personal.setdefault(d["title"], []).append(d)

    # ── overall counters ───────────────────────────────────────────────────
    # personal docs each count once; family docs count once total (not per member)
    all_for_overall = personal_docs + family_docs
    ov_total    = len(all_for_overall)
    ov_finished = sum(1 for d in all_for_overall if d["status"] == "finished")
    ov_inprog   = sum(1 for d in all_for_overall if d["status"] == "in_progress")
    ov_blocked  = sum(1 for d in all_for_overall if d["status"] == "blocked")
    ov_notstart = sum(1 for d in all_for_overall if d["status"] == "not_started")
    ov_pct      = round(ov_finished / ov_total * 100) if ov_total else 0

    # width percentages for the stacked progress bar
    fin_w = round(ov_finished / ov_total * 100) if ov_total else 0
    inp_w = round(ov_inprog   / ov_total * 100) if ov_total else 0
    blk_w = round(ov_blocked  / ov_total * 100) if ov_total else 0

    return {
        "all_members":      member_ids,
        "member_labels":    member_labels,
        "member_stats":     member_stats,
        "grouped_personal": grouped_personal,
        "family_docs":      family_docs,
        "ov_total":         ov_total,
        "ov_finished":      ov_finished,
        "ov_inprog":        ov_inprog,
        "ov_blocked":       ov_blocked,
        "ov_notstart":      ov_notstart,
        "ov_pct":           ov_pct,
        "fin_w":            fin_w,
        "inp_w":            inp_w,
        "blk_w":            blk_w,
    }
    
# ============================================
# UPDATE DOCUMENT METADATA
# ============================================
async def update_document_metadata(
    db: AsyncSession,
    document_id: int,
    household_id: int,
    member_id: int,
    metadata: dict
) -> dict:
    
    # verify household access
    await verify_member_in_household(db, member_id, household_id)
    
    # fetch from both tables — IDs can collide across personal/family tables
    personal_result = await db.execute(
        select(PersonalDocument).where(PersonalDocument.id == document_id)
    )
    personal_doc = personal_result.scalar_one_or_none()

    family_result = await db.execute(
        select(FamilyDocument).where(FamilyDocument.id == document_id)
    )
    family_doc = family_result.scalar_one_or_none()

    # prefer personal doc when it belongs to this member; fall back to family
    if personal_doc and personal_doc.member_id == member_id:
        doc = personal_doc
        is_family = False
    elif family_doc and member_id in (family_doc.member_ids or []):
        doc = family_doc
        is_family = True
    elif personal_doc:
        doc = personal_doc
        is_family = False
    else:
        doc = None
        is_family = False

    if not doc:
        logger.warning(f"Document ID {document_id} not found for update")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document {document_id} not found"
        )

    # verify member access
    if is_family:
        if member_id not in doc.member_ids:
            logger.warning(f"Member ID {member_id} does not have access to family document ID {document_id}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Member not authorized for this document"
            )
    else:
        if doc.member_id != member_id:
            logger.warning(f"Member ID {member_id} does not have access to personal document ID {document_id}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Document does not belong to this member"
            )

    schema_class = _TYPE_TO_SCHEMA.get(doc.document_type)

    if schema_class is None:
        raise HTTPException(status_code=400, detail=f"Unknown document type: {doc.document_type}")

    validated = schema_class(**metadata)

    doc.metadata_json = validated.model_dump(mode="json")
    doc.last_updated = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(doc)

    logger.info(f"Document metadata updated | document_id={document_id} metadata={metadata}")
    return doc.to_dict()

# ============================================
# GET DOCUMENT BY ID
# ============================================
async def get_document_by_id(
    db: AsyncSession,
    document_id: int,
    household_id: int,
    member_id: int,
) -> dict:
    # verify household access
    await verify_member_in_household(db, member_id, household_id)
    
    # fetch from both tables — IDs can collide across personal/family tables
    personal_result = await db.execute(
        select(PersonalDocument).where(PersonalDocument.id == document_id)
    )
    personal_doc = personal_result.scalar_one_or_none()

    family_result = await db.execute(
        select(FamilyDocument).where(FamilyDocument.id == document_id)
    )
    family_doc = family_result.scalar_one_or_none()

    # prefer personal doc when it belongs to this member; fall back to family
    if personal_doc and personal_doc.member_id == member_id:
        doc = personal_doc
        is_family = False
    elif family_doc and member_id in (family_doc.member_ids or []):
        doc = family_doc
        is_family = True
    elif personal_doc:
        doc = personal_doc
        is_family = False
    else:
        doc = None
        is_family = False

    if not doc:
        logger.warning(f"Document ID {document_id} not found")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document {document_id} not found"
        )

    # verify member access
    if is_family:
        if member_id not in doc.member_ids:
            logger.warning(f"Member ID {member_id} does not have access to family document ID {document_id}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Member not authorized for this document"
            )
    else:
        if doc.member_id != member_id:
            logger.warning(f"Member ID {member_id} does not have access to personal document ID {document_id}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Document does not belong to this member"
            )

    return doc.to_dict()