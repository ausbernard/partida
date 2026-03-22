from app.database import get_db
from app import models
from sqlalchemy.orm import Session
from typing import Optional, Dict, Any
from pydantic import ValidationError
from datetime import datetime, timezone


# ❌ DON'T DO THIS - creates a single persistent session, will always be open
# db = next(get_db())

def update_member_display_name(member_id: str, new_name: str) -> Dict[str, Any]:
    """Adds a members name, saves changes"""
    # ✅ CORRECT - create a new session for each operation, close it at the end
    db = next(get_db())
    
    # validate the data
    try:
        if not new_name or not new_name.strip() or not isinstance(new_name, str):
            return {
                "error": "validation_error",
                "error_description": "Display name cannot be empty",
                "status_code": 400
            }
        
        # clean the name
        clean_name = new_name.strip().title()
        
        # check if the members exists   
        member = db.query(models.FamilyMembers).filter(
            models.FamilyMembers.id == models.FamilyMemberType(member_id)
        ).first()   
        
        if member:
            # update existing member
            member.display_name = clean_name
            member.last_updated = datetime.now(timezone.utc)
            db.commit()
            
            return {
                "success": "name_updated",
                "success_description": f"Updated user_name: {clean_name}",
                "status_code": 200
            }
        else:
            new_member = models.FamilyMembers(
                display_name=clean_name, 
                id=member_id
            )
            db.add(new_member)
            db.commit()
        
            return {
                "success": "member_name_added",
                "success_description": {
                    "id": member_id,
                    "display_name": clean_name
                },
                "status_code": 201
            }
        
    except Exception as e:
        db.rollback()
        return {
            "error": "database_error",
            "error_description": str(e),
            "status_code": 500
        }
    finally:
        db.close()      # Always close the session
        
def get_member_display_names(db: Session):
    """Get all family member display names as a dict"""
    # default names as fallback
    default_names = {
        "primary": "You",
        "spouse": "Spouse",
        "child_1": "Child 1",
        "child_2": "Child 2",
    }
    
    try:
        # check personal documents
        members = db.query(models.FamilyMembers).all()

        # covert to dict, using DB values where available
        result = dict(default_names)
        for member in members:
            key = member.id.value if hasattr(member.id, 'value') else member.id
            result[key] = member.display_name
        
        return result
            
    finally:
        db.close()
    
def get_document_status(db: Session, document_id: int) -> Optional[str]:
    """Get document status from database"""
    # check personal documents
    personal_doc = db.query(models.PersonalDocument).filter(
        models.PersonalDocument.id == document_id
    ).first()
    
    if personal_doc:
        return personal_doc.status.value
    
    # check family documents
    family_doc = db.query(models.FamilyDocument).filter(
        models.FamilyDocument.id == document_id
    ).first()
    
    if family_doc:
        return family_doc.status.value
    
    return None
    

def update_document_status(document_id:int, family_member_id:str, status:str) -> Dict[str, Any]:
    """Updates a document's status with database"""
    # ✅ CORRECT - create a new session for each operation, close it at the end
    db = next(get_db())
    
    # validate the data
    try:
        try:
            validated = models.DocumentModel(
                id=document_id,
                family_member_id=family_member_id,
                status=status
            )
        except ValidationError as e:
            return {
                "error": "validation_error",
                "error_description": e.errors(),
                "status_code": 400
            }
        
        # clean values
        clean_family_member_id = validated.family_member_id.value
        clean_status = validated.status.lower()
        
        #Convert to database enum for queries
        member_enum = models.FamilyMemberType(clean_family_member_id)   
        # Convert string to SQLAlchemy enum
            
        # check if the document exists   
        personal_doc = db.query(models.PersonalDocument).filter(
            models.PersonalDocument.id == validated.id
        ).first()  
        
        family_doc = None
        if not personal_doc:
            family_doc = db.query(models.FamilyDocument).filter(
                models.FamilyDocument.id == validated.id
            ).first()
        
        if not personal_doc and not family_doc:
            return {
                "error": "document_not_found",
                "error_description": f"Document ID {document_id} not found",
                "status_code": 404
            }
        
        # Handle personal document
        if personal_doc:
            
            # verify member access
            ## Compare with member_enum (SQLAlchemy enum)
            if personal_doc.family_member_id != member_enum:
                return {
                    "error": "member_not_found",
                    "error_description": f"Document {document_id} does not belong to member {clean_family_member_id}",
                    "status_code": 403
                }
                
            # check dependencies if status is "finished"
            if clean_status == "finished" and personal_doc.depends_on_ids:
                dependencies_to_finish = []
                for dep_id in personal_doc.depends_on_ids:
                    dep_status = get_document_status(db, dep_id)
                    if not dep_status:
                        return {
                            "error": "dependency_not_found",
                            "error_description": f"Dependency {dep_id} not found",
                            "status_code": 400
                        }
                    elif dep_status != "finished":
                        dependencies_to_finish.append(dep_id)
                if dependencies_to_finish:
                    return {
                        "error": "dependencies_not_met",
                        "error_description": dependencies_to_finish,
                        "status_code": 400
                    } 
            # ✅ Convert status string to database enum
            status_enum = models.DocumentStatus(clean_status)
            
            # update status and timestamps
            personal_doc.status = status_enum
            
            if clean_status == 'in_progress':
                personal_doc.created_at = datetime.now(timezone.utc).isoformat()
            elif clean_status in ['blocked', 'finished']:
                personal_doc.last_updated = datetime.now(timezone.utc).isoformat()
            
            db.commit()
            
            return {
                "success": "document_status_updated",
                "success_description": personal_doc.status,
                "status_code": 200
            }
            
        # Handle family document
        elif family_doc:
            # Verify member is in family_members list
            if member_enum not in family_doc.family_members:
                return {
                    "error": "member_not_found",
                    "error_description": f"Member {clean_family_member_id} not authorized for this family document",
                    "status_code": 403
                } 
            
            # check dependencies if status is "finished"
            if clean_status == 'finished' and family_doc.depends_on_ids:
                dependencies_to_finish = []
                for dep_id in family_doc.depends_on_ids:
                    dep_status = get_document_status(db, dep_id)
                    if not dep_status:
                        return {
                            "error": "dependency_not_found",
                            "error_description": f"Dependency {dep_id} not found",
                            "status_code": 400
                        }
                    elif dep_status != 'finished':
                        dependencies_to_finish.append(dep_id)
                
                if dependencies_to_finish:
                    return {
                        "error": "dependencies_not_met",
                        "error_description": dependencies_to_finish,
                        "status_code": 400
                    }    
            
            # Convert status string to database enum
            status_enum = models.DocumentStatus(clean_status)
            
            # update status and timestamps
            family_doc.status = status_enum 
            
            if clean_status == 'in_progress':
                family_doc.created_at = datetime.now(timezone.utc)          # created_at and last_updated are DateTime columns, not strings
            elif clean_status in ['blocked', 'finished']:   
                family_doc.last_updated = datetime.now(timezone.utc)        # created_at and last_updated are DateTime columns, not strings
            
            db.commit()
            
            return {
                "success": "document_status_updated",
                "success_description": family_doc.status,
                "status_code": 200
            }
        
    except Exception as e:
        db.rollback()
        return {
            "error": "database_error",
            "error_description": str(e),
            "status_code": 500
        }
    finally:
        db.close()      # Always close the session
        

def list_documents(family_member_id:str) -> Dict[str, Any]:
    """Lists family member's documents from database"""
    # ✅ CORRECT - create a new session for each operation
    db = next(get_db())
    
    # validate input
    try:
        try:
            member_id = models.FamilyMemberID(family_member_id.lower())
        except ValueError:
            return {
                "error": "validation_error",
                "error_description": f"Invalid family member: {family_member_id}",
                "status_code": 400
            }
        member_enum = models.FamilyMemberType(member_id.value)
        
        # get personal documents
        personal_docs = db.query(models.PersonalDocument).filter(
            models.PersonalDocument.family_member_id == member_enum
        ).all()
        
        # get family documents where member is in family_members list
        family_docs = db.query(models.FamilyDocument).filter(
            models.FamilyDocument.family_members.any(member_enum)
        ).all()
        
        # convert to dictionaries and combine
        member_documents = []
        member_documents.extend([doc.to_dict() for doc in personal_docs])
        member_documents.extend([doc.to_dict() for doc in family_docs])
        
        # sort by id
        member_documents.sort(key=lambda doc: doc["id"])
        
        return {
            "success": "family_members_docs_found",
            "success_description": member_documents,
            "status_code": 200
        }
        
    except Exception as e:
        return {
            "error": "database_error",
            "error_description": str(e),
            "status_code": 500
        }
    finally:
        db.close()      # Always close the session
        