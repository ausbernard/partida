import logging
import random
from datetime import datetime, timezone

from app import models
from app.database import get_db

logger = logging.getLogger(__name__)


def update_verb_status(verb_id: int, correct: bool):
    """Update a verb's learning status"""
    db = next(get_db())  # Get database session
    try:
        verb = db.query(models.LearningVerbs).filter(models.LearningVerbs.rank == verb_id).first()

        if not verb:
            logger.warning(f"Verb {verb_id} not found")
            return {"status_code": 404, "error": f"Verb with rank {verb_id} not found"}
        
        # print(f"✅ Found verb: {verb.verb}, current status: {verb.status}")
        
        # Update status
        verb.status = 'correct' if correct else 'practice'
        verb.last_updated = datetime.now(timezone.utc)
        
        db.commit()
        db.refresh(verb)
        
        # print(f"✅ Updated status to: {verb.status}")
        
        return {
            "status_code": 200, 
            "verb": {
                "rank": verb.rank,
                "verb": verb.verb,
                "translation": verb.translation,
                "status": verb.status,
                "last_updated": verb.last_updated.isoformat() if verb.last_updated else None
            }
        }
        
    except Exception as e:
        logger.error(f"Error updating verb {verb_id}: {e}")
        db.rollback()
        return {"status_code": 500, "error": str(e)}
        
    finally:
        db.close()


def get_all_verbs_pagination(page: int = 1, per_page: int = 50):
    """get all verbs with pagination
    
    Pros:
        - client can cache or randomize as needed 
        - flexible
        - scales well with pagination
    Cons:
        - more data over network
        - client need logic to pick one
    Args:
        limit (int, optional): total number. Defaults to 50.
        offset (int, optional): _description_. Defaults to 0.
    Returns:
        list: all verbs (dict)
    """
    db = next(get_db())
    try:
        offset = (page - 1) * per_page
        verbs = db.query(models.LearningVerbs).order_by(
            models.LearningVerbs.rank
            ).limit(per_page).offset(offset).all()
        
        total = db.query(models.LearningVerbs).count()
        
        if total == 0:
            return {
                "error": "verbs_not_found",
                "error_description": f"Count for verb list is: {total}",
                "status_code": 404
            }
    
        return {
            "verbs": [verb.to_dict() for verb in verbs],
            "total": total,
            "page": page,
            "pages": (total + per_page + 1) // per_page,
            "status_code": 200
        }
    finally:    
        db.close()          # Always close the session

def get_random_verb(rank: int= None):
    """Gets random verb
    
    Pros:
        - Simple for client, show what gets back

    Args:
        rank (int, optional): verbs rank. Defaults to None.

    Returns:
        dict: _description_
    """
    db = next(get_db())
    try:
        if rank is not None: 
            # get specific verb by rank
            verb = db.query(models.LearningVerbs).filter(
                models.LearningVerbs.rank == rank
            ).first()
            return verb.to_dict() if verb else {
                "error": "verb_not_found",
                "error_description": f"unable to find verb with rank: {rank}",
                "status_code": 404
            }
        else:
            # get random verb
            count = db.query(models.LearningVerbs).count()
        
            if count == 0:
                return {
                    "error": "verbs_not_found",
                    "error_description": f"Count for verb list is: {count}",
                    "status_code": 400
                }
        
            # get random offset
            random_offset = random.randint(0, count-1)
            verb = db.query(models.LearningVerbs).offset(random_offset).first()
            
            return {
                "verb": verb.to_dict(),
                "status_code": 200
            }
            
            return verb.to_dict()
    
    finally:    
        db.close()          # Always close the session