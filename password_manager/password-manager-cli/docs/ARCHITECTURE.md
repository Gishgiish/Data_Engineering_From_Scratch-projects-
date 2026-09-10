# Architecture

This document is a contributor-focused deep dive into how `password-manager-cli` is built.
For installation, usage, and a high-level overview, see the [README](../README.md). For the
security model and threat analysis, see [SECURITY.md](SECURITY.md).

## Module map

| Module | Responsibility | Public API |
|---|---|---|
| `cli.py` | User interface. Interactive prompts, validation of input, error reporting to the user. | `cli` (a Click command group) |
| `vault.py` | All cryptography and persistence. Key derivation, encryption/decryption, reading and writing the vault file. | `initialize_vault`, `unlock_vault`, `add_entry`, `save_vault` |
| `__init__.py` | Package marker. Contains a boilerplate `main()` that prints `Hello from password-manager-cli!` — this is **not** the real entry point. | (none used) |

> **Important:** the real entry point is declared in `pyproject.toml` as
> `password-manager-cli = "password_manager_cli.cli:cli"`. The `main()` in
> `__init__.py` is leftover scaffolding and is not wired to anything; it is slated for
> cleanup.

The dependency flow is strictly one-way:

```text
cli.py ──────────────────────────────▶ vault.py
  (click prompts / echoes)               (PBKDF2, Fernet, json, file I/O)
```

`vault.py` never imports `cli.py`, so the crypto layer is reusable independently of the CLI
and is straightforward to test in isolation.

## Vault lifecycle

A vault alternates between three concrete states. Every mutation is a **full round trip** —
the vault is decrypted, modified in memory, then re-encrypted and written back to disk. The
original salt is preserved across saves.

```text
        ┌──────────────────────────────────────────────────────────┐
        │                                                          │
        ▼                                                          │
┌──────────────┐   initialize_vault()   ┌────────────────┐        │
│  new user    │ ───────────────────────▶│  vault.json     │       │
│  no vault    │         (encrypt {})    │  (at rest)      │       │
└──────────────┘                         └────────┬───────┘       │
                                                   │               │
                            unlock_vault()         │  save_vault() │
                              │                    ▼         ▲     │
                              │        ┌────────────────┐   │     │
                              └───────▶│  in-memory     │───┘     │
                                       │  credentials   │         │
                                       │  (plaintext)   │         │
                                       └────────────────┘         │
```

## Command-by-command control flow

### `init` — create a vault

```mermaid
sequenceDiagram
    actor User
    participant CLI as cli.init()
    participant V as vault.initialize_vault()
    participant OS

    User->>CLI: master password (hidden)
    User->>CLI: confirmation (hidden)
    CLI->>CLI: passwords match? -- no --> CLI-->>User: "Passwords do not match!"
    CLI->>V: initialize_vault(password, "vault.json")
    V->>OS: os.urandom(16) → salt
    V->>V: PBKDF2-HMAC-SHA256(password, salt, 600k) → 32-byte key
    V->>V: Fernet(key).encrypt(b"{}")
    V->>OS: write {"salt", "encrypted_data"}
    CLI-->>User: "Registration successful!"
```

Key points:

- A fresh random salt is generated per vault, so two vaults with the same master password
  produce different ciphertexts.
- The empty vault is the encrypted bytes `b"{}"`.
- The whole operation serializes to `vault.json` in the **current working directory**. The
  path is a hard-coded literal in `cli.py`, not a parameter.
- **Risk:** an existing `vault.json` at that path is silently overwritten.

### `add` — insert a credential

```mermaid
sequenceDiagram
    actor User
    participant CLI as cli.add()
    participant V as vault

    User->>CLI: master password (hidden)
    CLI->>V: unlock_vault(password, "vault.json")
    alt wrong password (InvalidToken)
        V-->>CLI: ValueError
        CLI-->>User: "Incorrect password!"
    else ok
        V-->>CLI: credentials dict
        User->>CLI: service name, username, password (hidden)
        CLI->>V: add_entry(vault_data, name, user, pass)
        alt duplicate name (case-insensitive)
            V-->>CLI: ValueError("User already exists!")
            CLI-->>User: "User already exists!"
        else added
            CLI->>V: save_vault(vault_data, password, "vault.json")
            CLI-->>User: "Successfully added credentials for '<name>'."
        end
    end
```

Key points:

- The full credential set is re-encrypted on every save — there is no per-entry
  encryption. For a single-user local tool this is fine; it does mean decryption cost (and
  therefore `get`) scales linearly with vault size.
- Duplicate detection compares entry names **case-insensitively**: `GitHub` and `github`
  are the same key.

### `get` — read a credential

```mermaid
sequenceDiagram
    actor User
    participant CLI as cli.get()
    participant V as vault

    User->>CLI: master password (hidden)
    CLI->>V: unlock_vault(password, "vault.json")
    alt wrong password (InvalidToken)
        V-->>CLI: ValueError
        CLI-->>User: "Incorrect password!"
    else ok
        User->>CLI: entry name
        alt entry exists
            CLI-->>User: "Username: ..." / "Password: ..."
        else missing
            CLI-->>User: "Entry '<name>' not found in the vault."
        end
    end
```

Key points:

- The password is printed in plaintext to the terminal. Screen privacy is the user's
  responsibility.
- The look-up is exact and **case-sensitive** (unlike the case-insensitive duplicate
  check in `add_entry`).

## Cryptography deep dive

### Key derivation — PBKDF2-HMAC-SHA256

```python
kdf = PBKDF2HMAC(
    algorithm=hashes.SHA256(),
    length=32,
    salt=salt,          # 16 random bytes from os.urandom
    iterations=600_000,
)
key = kdf.derive(master_password.encode())
```

- 600,000 iterations is a deliberately CPU-heavy figure (the OWASP recommended minimum is in
  a similar range) intended to slow down brute-force and offline dictionary attacks against
  the master password.
- The **salt is unique per vault** and **stored alongside the ciphertext** (it is not a
  secret). Its job is to defeat precomputation attacks (rainbow tables) and to guarantee
  that identical master passwords yield distinct keys and ciphertexts.
- The parameters are hard-coded in the single `PBKDF2HMAC(...)` configuration inside
  `vault.py`, so they cannot drift between the call sites.

### Storage envelope

The derived 32-byte key is base64 URL-safe encoded and handed to Fernet. Fernet splits the
32 bytes into a 16-byte HMAC **signing** key and a 16-byte AES **encryption** key, then
wraps the plaintext in an authenticated token:

```text
Fernet token structure (simplified)
┌────────┬──────────┬──────────────┬────────────────┬──────────────┐
│ version│ timestamp│  IV (16 B)   │ ciphertext (AES)│ HMAC tag (32B)│
└────────┴──────────┴──────────────┴────────────────┴──────────────┘
            │                       │                    │
      signature input            encrypted             signs everything
           └────────────── all authenticated together ──┘
```

This buys **authenticated encryption (AEAD)**: tampering with the ciphertext, the IV, or
the timestamp causes the HMAC to fail, which surfaces as `InvalidToken` and is mapped to a
`ValueError` in `unlock_vault`.

### Why the salt is stored with the ciphertext

To re-derive the key at unlock time, `unlock_vault` must know the salt. Storing it in the
vault file is the standard approach (the same pattern as `bcrypt`'s embedded salt) — the
salt only needs to be unpredictable at creation time, not secret afterward.

## Error-handling contract

The vault layer communicates failures exclusively through `ValueError`; the CLI layer
catches them and prints a user-friendly message. There is a **single categorical
exception: `unlock_vault` uses `InvalidToken` internally but always raises `ValueError`
outward so callers never need to import a cryptography-specific exception.

| Failure | Raised by | Message | Handled in |
|---|---|---|---|
| Wrong master password | `unlock_vault` | `"Wrong Password! Please try again."` (shown as `"Incorrect password!"`) | every command |
| Duplicate entry name | `add_entry` | `"User already exists!"` | `add` |
| Password mismatch | `cli.init` (not vault.py) | `"Passwords do not match!"` | `init` |

> Note: `add_entry`'s message says "User already exists!" even though the collision is on
> the *service/entry name*, not the username — a minor wording mismatch preserved for
> backward compatibility.

## Data model

The decrypted vault payload is a flat JSON object keyed by service name:

```json
{
  "github": {"username": "evilmorty", "password": "citadel123"},
  "email":  {"username": "hunter2",   "password": "correct horse battery staple"}
}
```

- Keys are unique (case-insensitively enforced at insert).
- Each entry stores exactly two string fields. There is no room for URLs, notes, metadata,
  or password expiry — extend the entry schema here if you add those.
- `add`/`get` operate on the whole payload, not individual entries.

## Known limitations and future work

Current limitations (each is documented behavior, not a bug):

1. `init` overwrites an existing vault with no confirmation.
2. No `update`, `delete`, `list`, or `generate` commands.
3. Passwords are printed in cleartext by `get`; no clipboard integration or screen mask.
4. No brute-force lockout or rate limiting.
5. No key rotation — changing the master password requires re-initializing the vault.
6. `vault.json` is looked up relative to the current working directory; there is no
   support for a custom path, global config, or multiple vaults.
7. The repository currently tracks a real `vault.json` — see [SECURITY.md](SECURITY.md).

Natural next steps for contributors:

- `delete` / `update` / `list` commands that reuse the existing
  unlock → mutate → save round trip.
- A `generate` command using `secrets` for strong random passwords.
- A master-password `change` that re-encrypts the payload under a new key (with a new
  random salt).
- Extend the entry schema (URL, notes, timestamps) with migration handling for old vaults.
- Tests migrated to pytest with parametrized coverage of the error paths.
