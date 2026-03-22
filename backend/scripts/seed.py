# seed.py
from pathlib import Path
import sys
from sqlalchemy import inspect, text

# Ensure the repository `backend` folder is on sys.path so `from app...` imports
# work whether this file is run directly (`python scripts/seed.py`) or as a module
# (e.g. `python -m app.seed` from the backend directory).
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal, init_db
from app import models
from app.utils import files
from sqlalchemy import inspect

from datetime import datetime, timezone

def seed_documents():
    """Seed the database with initial document data"""
    print("🌱 Seeding database...")
    
    # Create tables first (if they don't exist)
    init_db()
    
    db = SessionLocal()
    inspector = inspect(db.bind)
    tables = inspector.get_table_names()
    print("📊 Tables before:", tables)

    # Drop and recreate the problem table
    if 'learning_verbs' in tables:
        db.execute(text('DROP TABLE learning_verbs CASCADE'))
        db.commit()
        print("✅ Dropped learning_verbs table")

    # Let SQLAlchemy recreate it with correct schema
    models.Base.metadata.create_all(db.bind)
    print("✅ Recreated learning_verbs with correct schema")
    db.close()
    
    try:
        # Clear existing data - but check if tables exist first
        # print("Clearing existing data...")
        
        # # Check if tables exist before trying to delete
        # inspector = inspect(db.bind)
        # tables = inspector.get_table_names()
        
        # if 'learning_verbs' in tables:
        #     db.query(models.LearningVerbs).delete()
        # else:
        #     print("⚠️ learning_verbs table doesn't exist yet, skipping delete")
        
        # if 'family_members' in tables:
        #     db.query(models.FamilyMembers).delete()
        print("Clearing existing data...")
        db.query(models.PersonalDocument).delete()
        db.query(models.FamilyDocument).delete()
        db.query(models.FamilyMembers).delete()
        db.query(models.LearningVerbs).delete()
        
        # ── Seed portuguese verbs ──────────────────────────────────────────
        print("Adding portuguêse verbs...")
        
        verbs = files.read_json("verbs.json")
        
        if not verbs:
            print("⚠️ No verbs found in JSON file")
            return
        
        for verb in verbs:
            # Validate required fields exist
            required_fields = ['rank', 'verb', 'translation', 'category', 'irregular', 'examples']
            
            if all(field in verb for field in required_fields):
                db.add(models.LearningVerbs(
                    rank=verb['rank'],
                    verb=verb['verb'],
                    translation=verb['translation'],
                    category=verb['category'],
                    irregular=verb['irregular'],
                    examples=verb['examples'],
                    status='new'
                ))
            else:
                print(f"⚠️ Skipping verb missing required fields: {verb}")
        
        print(f"✅ Added {len(verbs)} Portuguese verbs!")
        # ── Seed family member names ───────────────────────────────────────
        print("Adding family members...")
        default_members = [
            (models.FamilyMemberType.PRIMARY, "You"),
            (models.FamilyMemberType.SPOUSE,  "Spouse"),
            (models.FamilyMemberType.CHILD_1, "Child 1"),
            (models.FamilyMemberType.CHILD_2, "Child 2"),
        ]
        for member_id, display_name in default_members:
            db.add(models.FamilyMembers(
                id=member_id,
                display_name=display_name,
                created_at=datetime.now(timezone.utc),
                last_updated=datetime.now(timezone.utc)
            ))
        
        # Personal Documents Data
        personal_docs_data = [
            # Passports
            (1, "Passport", "primary", "not_started", []),
            (2, "Passport", "spouse", "not_started", []),
            (3, "Passport", "child_1", "not_started", []),
            (4, "Passport", "child_2", "not_started", []),
            
            # Passport Photos
            (5, "Two_Passport_Photos", "primary", "not_started", []),
            (6, "Two_Passport_Photos", "spouse", "not_started", []),
            (7, "Two_Passport_Photos", "child_1", "not_started", []),
            (8, "Two_Passport_Photos", "child_2", "not_started", []),
            
            # Official Forms
            (9, "Official_Forms", "primary", "not_started", []),
            (10, "Official_Forms", "spouse", "not_started", []),
            (11, "Official_Forms", "child_1", "not_started", []),
            (12, "Official_Forms", "child_2", "not_started", []),
            
            # FBI Background Check
            (13, "FBI_Background_Check", "primary", "not_started", []),
            (14, "FBI_Background_Check", "spouse", "not_started", []),
            
            # Portuguese Tax Number (NIF)
            (17, "Portuguese_Tax_Number_NIF", "primary", "not_started", []),
            (18, "Portuguese_Tax_Number_NIF", "spouse", "not_started", []),
            (19, "Portuguese_Tax_Number_NIF", "child_1", "not_started", []),
            (20, "Portuguese_Tax_Number_NIF", "child_2", "not_started", []),
            
            # Driver's License
            (21, "Drivers_License_Color_Copy", "primary", "not_started", []),
            (22, "Drivers_License_Color_Copy", "spouse", "not_started", []),
            
            # Visa Fee
            (23, "Visa_Fee", "primary", "not_started", [9]),
            (24, "Visa_Fee", "spouse", "not_started", [10]),
            (25, "Visa_Fee", "child_1", "not_started", [11]),
            (26, "Visa_Fee", "child_2", "not_started", [12]),
            
            # Flight Tickets
            (27, "Flight_Tickets", "primary", "not_started", []),
            (28, "Flight_Tickets", "spouse", "not_started", []),
            (29, "Flight_Tickets", "child_1", "not_started", []),
            (30, "Flight_Tickets", "child_2", "not_started", []),
            
            # FBI Copies Apostilled
            (31, "Copies_FBI_Background_Check_Apostilled", "primary", "not_started", [13]),
            (32, "Copies_FBI_Background_Check_Apostilled", "spouse", "not_started", [14]),
            
            # Hard Copies
            (35, "Hard_Copies_All_Documents", "primary", "not_started", []),
            (36, "Hard_Copies_All_Documents", "spouse", "not_started", []),
            (37, "Hard_Copies_All_Documents", "child_1", "not_started", []),
            (38, "Hard_Copies_All_Documents", "child_2", "not_started", []),
        ]
        
        print("Adding personal documents...")
        for doc_id, title, member, status, depends_on in personal_docs_data:
            doc = models.PersonalDocument(
                id=doc_id,
                title=title,
                family_member_id=models.FamilyMemberType(member),
                status=models.DocumentStatus(status),
                depends_on_ids=depends_on,
                created_at=datetime.now(timezone.utc),
                last_updated=datetime.now(timezone.utc)
            )
            db.add(doc)
        
        # Family Documents Data (shared across all members)
        all_members = [
            models.FamilyMemberType.PRIMARY,
            models.FamilyMemberType.SPOUSE,
            models.FamilyMemberType.CHILD_1,
            models.FamilyMemberType.CHILD_2
        ]
        
        family_docs_data = [
            (39, "Proof_Accommodation", "not_started", all_members, []),
            (40, "Proof_Means_Subsistence", "not_started", all_members, []),
            (41, "Portuguese_Bank_Account_Extract", "not_started", all_members, []),
            (42, "Printed_Official_Checklist", "not_started", all_members, []),
            (43, "Tax_Return", "not_started", all_members, []),
            (44, "Personal_Statement", "not_started", all_members, []),
            (45, "Travel_Insurance", "not_started", all_members, []),
        ]
        
        print("Adding family documents...")
        for doc_id, title, status, members, depends_on in family_docs_data:
            doc = models.FamilyDocument(
                id=doc_id,
                title=title,
                status=models.DocumentStatus(status),
                family_members=members,
                depends_on_ids=depends_on,
                created_at=datetime.now(timezone.utc),
                last_updated=datetime.now(timezone.utc)
            )
            db.add(doc)
        
        db.commit()
        print(f"✅ Seeded {len(personal_docs_data)} personal documents and {len(family_docs_data)} family documents!")
        
    except Exception as e:
        print(f"❌ Error seeding database: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    seed_documents()