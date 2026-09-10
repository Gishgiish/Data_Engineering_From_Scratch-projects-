import base64
import json
import os

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.fernet import InvalidToken



def initialize_vault(master_password: str, filepath: str) -> None:
    """ Create a new, secure vault file for a new user or initialize access for an exiting uer using their master password"""

    # 1. generate a secure random salt
    salt = os.urandom(16)

    # 2. Derive a 32-byte key for master password using PBKDF2-HMAC-SHA256
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=600_000,
    )
    key = kdf.derive(master_password.encode())

    # 3. Encode the derived key so it's URL-safe base64 (Fernet's requirement)
    encoded_key = base64.urlsafe_b64encode(key)

    # 4. Create a fernet instance with the encoded key
    fernet = Fernet(encoded_key)

    # 5. create an initial empty vault
    initial_data = b"{}"

    # 6. Encrypt the initial data
    encrypted_data = fernet.encrypt(initial_data)

     # 7. Save salt and encrypted data as JSON (both base64-encoded for easy storage)
    vault_file = {
        "salt": base64.b64encode(salt).decode(),
        "encrypted_data": base64.b64encode(encrypted_data).decode(),
    }
    with open(filepath, "w") as f:
        json.dump(vault_file, f)


def unlock_vault(master_password: str, filepath: str) -> dict:
    "Reads the vault file and decrypts it"

    # 1. Open and read the JSON file
    with open(filepath) as f:
        vault_file = json.load(f)
    
    # 2. Extract the salt tring and decypt it back to bytes from base64
    salt = base64.b64decode(vault_file["salt"])

    # 3. Extract the encrypted_data string and decode it from base64 back into bytes.
    encrypted_data = base64.b64decode(vault_file["encrypted_data"])

    # 4. Derive the key and encode the derived key
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=600_000,
    )
    key = kdf.derive(master_password.encode())

    encoded_key = base64.urlsafe_b64encode(key)

    fernet = Fernet(encoded_key)

    # 5. Catch error incase of wrong password
    try:
        data = json.loads(fernet.decrypt(encrypted_data))
    except InvalidToken:
        raise ValueError("Wrong Password! Please try again.")

    return data

def add_entry(vault_data: dict, entry_name: str, username: str, password: str) -> dict:
    """Function to add a new credential to the vault."""

    #Check if entry exists return error if does, if it doesn't add to the list of entries/users
    if any(existing.lower() == entry_name.lower() for existing in vault_data):
        raise ValueError("User already exists!")
    else:
        vault_data[entry_name] = {"username": username, "password": password}
    return vault_data


def save_vault(vault_data: dict, master_password: str, filepath: str) -> None:
    """Persist in-memory state back to disk, preserving the original salt."""

    # 1. open the file in disk
    with open(filepath) as f:
        vault_file = json.load(f)

    # 2. Extract salt and derive the 32-byte key 
    salt = base64.b64decode(vault_file["salt"])

    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=600_000,
    )
    key = kdf.derive(master_password.encode())

    encoded_key = base64.urlsafe_b64encode(key)

    fernet = Fernet(encoded_key)

    # 3. Convert vault_data to JSON byte-string
    data = json.dumps(vault_data).encode('utf-8')

    # 4. Encrypt using fernet instance
    encrypted_data = fernet.encrypt(data)

    # 5. Write to permanent memory while saving salt
    vault_file = {
        "salt": base64.b64encode(salt).decode(),
        "encrypted_data": base64.b64encode(encrypted_data).decode(),
    }

    with open(filepath, "w") as f:
        json.dump(vault_file, f)
