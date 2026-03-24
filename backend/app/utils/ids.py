import secrets
import string
import uuid


def generate_random_uuid():
    return str(uuid.uuid4())

def generate_secure_id(length=4):
    chars = string.ascii_letters + string.digits
    return ''.join(secrets.choice(chars) for _ in range(length))