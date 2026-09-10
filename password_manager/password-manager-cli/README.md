# password-manager-cli

A secure, interactive, single-user **command-line password manager** for Python 3.12+.
Credentials are kept in a single encrypted vault file and can only ever be read with the
master password.

## How it works at a glance

- **Encryption at rest:** the vault file holds only a random salt plus a *Fernet* token
  (AES-128-CBC + HMAC-SHA256) wrapping your credentials in JSON — no plaintext on disk.
- **Key derivation:** the encryption key is derived from your master password with
  **PBKDF2-HMAC-SHA256**, 600,000 iterations, using a fresh 16-byte random salt per vault.
- **Authenticated encryption:** Fernet detects both wrong master passwords and tampered
  files (`InvalidToken`), which the CLI surfaces as a friendly `Incorrect password!`.

## Features

- 🔒 Vault encrypted at rest — plaintext exists only in process memory.
- 🧂 Unique per-vault salt + 600,000 PBKDF2 iterations harden the master password.
- 🛡️ Fernet authentication detects corrupted or tampered vault files.
- 🙈 Password prompts are hidden on input.
- 🚀 Zero-config commands: `init`, `add`, `get` cover the full lifecycle.

## Requirements

- Python **>= 3.12** (project pins 3.12)
- [uv](https://docs.astral.sh/uv/) (recommended) or plain `pip`

## Installation

```bash
git clone https://github.com/Gishgiish/Data_Engineering_From_Scratch-projects-.git
cd password_manager/password-manager-cli
uv sync
```

Verify the install:

```bash
uv run password-manager-cli --help
```

Or install directly with pip (into any environment):

```bash
pip install -e .
password-manager-cli --help
```

## Quick start

All commands are fully interactive — no flags, no arguments. Passwords are read with hidden input.

### 1. Initialize a vault

```console
$ password-manager-cli init
Enter your password:        # hidden input
Confirm your password:      # hidden input
Registration successful!
```

This creates `vault.json` in the current directory.

> ⚠️ `init` silently **overwrites** any existing vault at that path.

### 2. Add a credential

```console
$ password-manager-cli add
Enter your password:            # hidden input
Enter service name: github
Enter username: evilmorty
Enter password:                 # hidden input
Successfully added credentials for 'github'.
```

Duplicates are rejected (case-insensitive):

```console
$ password-manager-cli add
Enter your password:
Enter service name: github
Enter username: someone-else
Enter password:
User already exists!
```

### 3. Retrieve a credential

```console
$ password-manager-cli get
Enter master password:    # hidden input
Enter entry name: github
Username: evilmorty
Password: citadel123
```

> ⚠️ `get` prints the stored password in **cleartext** to the terminal.

### Wrong master password

Any unlocking command reports the error and returns without output changes:

```console
$ password-manager-cli get
Enter master password:
Incorrect password!
```

## CLI reference

```
Usage: password-manager-cli [OPTIONS] COMMAND [ARGS]...

  A secure CLI password manager.

Options:
  --help  Show this message and exit.

Commands:
  add   Add a new credential to the vault.
  get   Retrieve a credential from the vault.
  init  Initialize a new password vault.
```

| Command | Purpose | Interactive prompts |
|---|---|---|
| `init` | Create a new vault file (`vault.json`); overwrites existing. | `Enter your password`, `Confirm your password` |
| `add` | Unlock, add one credential, re-encrypt and save. | `Enter your password`, `Enter service name`, `Enter username`, `Enter password` |
| `get` | Unlock and print one stored credential. | `Enter master password`, `Enter entry name` |

> Note the prompt-label inconsistency (`Enter your password` on `init`/`add` vs. `Enter master
> password` on `get`) — preserved here exactly as the tool behaves.

## Vault file format

On disk `vault.json` has two Base64-encoded fields (illustrative):

```json
{
  "salt": "hDUmNWO3oobYXiU5YhTkAQ==",
  "encrypted_data": "gAAAAAB..."
}
```

| Field | Content |
|---|---|
| `salt` | Base64 of the 16-byte random salt. Stored with the ciphertext so the key can be re-derived. Safe to expose. |
| `encrypted_data` | Base64 of the Fernet token wrapping the JSON-serialized credentials. |

After decryption, the vault is a JSON object keyed by service name:

```json
{
  "github": {
    "username": "evilmorty",
    "password": "citadel123"
  }
}
```

## How it works

**Encrypt / persist** (`init`, `add`, `save_vault`):

```
master password
      |  PBKDF2-HMAC-SHA256 (600k iter., unique salt)
      v
32-byte key --base64--> Fernet key --> Fernet.encrypt(json) --> vault.json
```

**Decrypt / read** (`get`, `add`):

```
vault.json --> salt + token --> PBKDF2(salt, master password) --> Fernet.decrypt(token)
                                                                    |
                                            wrong password -> InvalidToken -> ValueError
                                                                    v
                                                in-memory credentials dict
```

Every mutation is a round trip: **unlock → mutate in memory → re-encrypt → write**, preserving the original salt.

## Project structure

```text
password-manager-cli/
├── pyproject.toml              # metadata, dependencies, console-script entry point
├── uv.lock                     # locked dependencies (uv)
├── README.md
├── docs/
│   ├── ARCHITECTURE.md         # contributor deep-dive
│   └── SECURITY.md             # threat model + operational guidance
├── vault.json                  # ⚠ real encrypted vault committed to this repo
├── src/password_manager_cli/
│   ├── __init__.py             # package marker (boilerplate main())
│   ├── cli.py                  # click command group + interactive commands
│   └── vault.py                # key derivation, encryption, persistence
└── tests/
    └── test_vault.py           # script-style end-to-end test (not pytest)
```

## Testing

The test is a plain Python script, not a pytest suite:

```bash
python tests/test_vault.py
# or, from the uv-managed environment:
uv run python tests/test_vault.py
```

It initializes a throwaway vault, adds a `github` entry, saves it, reloads it from disk to
prove persistence, and cleans up after itself.

## Security considerations

- `get` prints passwords in cleartext to the terminal.
- `init` overwrites an existing vault without warning.
- No brute-force lockout, throttling, intrusion detection, or key rotation.
- The vault is only as strong as the master password — use a long, unique passphrase.

> ⚠️ **`vault.json` in this repository is a real encrypted vault committed to git.** Its only
> protection is its master password. Remove it before real use and exclude vault files:

```gitignore
# .gitignore
vault.json
```

Full threat model and operational guidance: [docs/SECURITY.md](docs/SECURITY.md).
Contributor deep-dive: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## License

No license is currently declared in `pyproject.toml` — add one before distributing.
