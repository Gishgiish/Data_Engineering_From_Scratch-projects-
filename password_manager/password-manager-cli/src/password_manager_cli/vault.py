"""Encryption and persistence layer for the password vault.

Key derivation (PBKDF2-HMAC-SHA256, 600_000 iterations) and Fernet
authenticated encryption are handled here. The CLI layer in :mod:`.cli`
depends only on the four public functions defined in this module.
"""

import base64
import json
import os

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC


def initialize_vault(master_password: str, filepath: str) -> None:
    """Create a new, secure vault file for a fresh master password.

    Generates a random 16-byte salt, derives a Fernet key from the master
    password via PBKDF2-HMAC-SHA256 (600_000 iterations), and writes an
    encrypted empty vault (``{}``) to ``filepath``.

    Warning: an existing vault at ``filepath`` is silently overwritten.
    """
    # 1. Generate a secure random salt
    salt = os.urandom(16)

    # 2. Derive a 32-byte key for master password using PBKDF2-HMAC-SHA256
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=600_000,
    )
    key = kdf.derive(master_password.encode())

    # 3. Encode the derived key so it is URL-safe base64 (Fernet's requirement)
    encoded_key = base64.urlsafe_b64encode(key)

    # 4. Create a Fernet instance with the encoded key
    fernet = Fernet(encoded_key)

    # 5. Create an initial empty vault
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
    """Read the vault file and decrypt it into an in-memory dict.

    Re-derives the key from the stored salt and the supplied master
    password, then decrypts the payload. A wrong password (or a tampered
    file) raises :class:`ValueError`.
    """
    # 1. Open and read the JSON file
    with open(filepath) as f:
        vault_file = json.load(f)

    # 2. Extract the salt string and decode it from base64 back to bytes
    salt = base64.b64decode(vault_file["salt"])

    # 3. Extract the encrypted_data string and decode it from base64 back into bytes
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

    # 5. Catch the error raised in case of a wrong password
    try:
        data = json.loads(fernet.decrypt(encrypted_data))
    except InvalidToken:
        raise ValueError("Wrong Password! Please try again.")

    return data


def add_entry(vault_data: dict, entry_name: str, username: str, password: str) -> dict:
    """Add a new credential to the in-memory vault and return it.

    Entry names are compared case-insensitively; a duplicate raises
    :class:`ValueError`.
    """
    # Check whether the entry already exists (case-insensitive)
    if any(existing.lower() == entry_name.lower() for existing in vault_data):
        raise ValueError("User already exists!")
    vault_data[entry_name] = {"username": username, "password": password}
    return vault_data


def save_vault(vault_data: dict, master_password: str, filepath: str) -> None:
    """Persist in-memory state back to disk, preserving the original salt."""
    # 1. Open the vault file
    with open(filepath) as f:
        vault_file = json.load(f)

    # 2. Extract the salt and derive the 32-byte key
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

    # 3. Convert vault_data to a JSON byte-string
    data = json.dumps(vault_data).encode("utf-8")

    # 4. Encrypt using the Fernet instance
    encrypted_data = fernet.encrypt(data)

    # 5. Write the updated vault, keeping the original salt
    vault_file = {
        "salt": base64.b64encode(salt).decode(),
        "encrypted_data": base64.b64encode(encrypted_data).decode(),
    }

    with open(filepath, "w") as f:
        json.dump(vault_file, f)
