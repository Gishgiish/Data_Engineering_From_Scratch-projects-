# tests/test_vault.py
import os
from password_manager_cli.vault import initialize_vault, unlock_vault, add_entry, save_vault

# Setup
test_password = "SuperSecretMasterPassword123!"
test_filepath = "tests/test_vault.json"

print("--- 1. Testing Vault Initialization ---")
initialize_vault(test_password, test_filepath)
print("✅ Vault initialized successfully.\n")

print("--- 2. Testing Unlock & Add Entry ---")
# Unlock the vault to get the in-memory state
vault_data = unlock_vault(test_password, test_filepath)
print(f"Initial vault state: {vault_data}")

# Add a new entry
add_entry(vault_data, "github", "evilmorty", "citadel123")
print(f"Added 'github' entry. In-memory state: {vault_data}\n")

print("--- 3. Testing Save Vault ---")
# Save the updated in-memory state back to disk
save_vault(vault_data, test_password, test_filepath)
print("✅ Vault saved to disk.\n")

print("--- 4. Testing Persistence (Unlock Again) ---")
# Unlock the vault from scratch to prove the data was actually saved
reloaded_vault_data = unlock_vault(test_password, test_filepath)
print(f"Reloaded vault state: {reloaded_vault_data}")

# Verify the data
if reloaded_vault_data.get("github", {}).get("username") == "evilmorty":
    print("✅ Success! Data persisted correctly across sessions.")
else:
    print("❌ Failure! Data was not saved or retrieved correctly.")

# Cleanup
if os.path.exists(test_filepath):
    os.remove(test_filepath)
    print("\n🧹 Cleaned up test file.")