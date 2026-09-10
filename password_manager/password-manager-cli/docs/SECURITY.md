# Security

This document describes the security properties of `password-manager-cli`: what it
protects, what it does **not** protect, and how to operate it safely. It is written for
both users and contributors.

## Security posture overview

`password-manager-cli` is a **single-user, local, at-rest encryption tool**. It makes no
claims of defense against a compromise of the machine it runs on: once the vault is
unlocked, credentials exist in plaintext in process memory and are printed to the terminal
on request.

**What the design protects:**

- **Confidentiality at rest** — without the master password, the vault file yields nothing.
  Encrypted data is a Fernet token; the key is derived from the master password, never
  stored.
- **Integrity** — Fernet's HMAC authenticates the ciphertext, IV, and timestamp. Tampering
  with `vault.json` fails decryption with `InvalidToken`, surfaced as `Incorrect password!`
- **Offline brute-force resistance** — PBKDF2-HMAC-SHA256 with 600,000 iterations and a
  per-vault random 16-byte salt raises the cost of each password guess. Regeneration of the
  salt means two vaults using the same password produce unrelated ciphertexts.

**What the design does not protect (and the consequences):**

| Gap | Consequence | Why it exists |
|---|---|---|
| In-memory plaintext | A process dump or debugging session on an unlocked vault exposes credentials | The vault is decrypted to a plain dict by design |
| Plaintext terminal output | `get` prints passwords to stdout; shoulder-surfing, terminal scrollback, and shell history risk | Interactive simplicity |
| No lockout / rate limiting | An attacker with the vault file can attempt unlimited offline guesses | No server-side or persistent state in the tool |
| No key rotation | A leaked master password cannot be rolled over in place; the vault must be re-created | Feature not yet implemented |
| Silent overwrite | `init` replaces an existing vault file without confirmation, destroying its contents | Current CLI behavior |

**Threat model summary:** the vault is intended to protect its contents from anyone who
obtains the *file* but does not know the master password — including when the file leaks
(e.g., a backup, a USB stick, an accidental commit, or a stolen laptop disk). It is not a
defense against a malicious process running as the same user while the vault is in use.

## The cryptography

### Key derivation — PBKDF2-HMAC-SHA256

- **Algorithm:** PBKDF2 with HMAC-SHA256.
- **Salt:** 16 random bytes from `os.urandom(16)`, unique per vault, stored in plaintext
  alongside the ciphertext (it is not secret).
- **Iterations:** 600,000 — a deliberate work factor tuned to make offline guessing
  expensive while keeping interaction latency acceptable.

### Encryption — Fernet (AES-128-CBC + HMAC-SHA256)

- The derived 32-byte key is base64 URL-safe encoded and used directly as a Fernet key.
- Fernet internally splits the key into a 16-byte signing key and 16-byte encryption key.
- Every token carries a fresh random IV and a 32-byte HMAC over the entire token, giving
  **authenticated encryption**: ciphertext alone is unreadable, and any modification is
  detected.

### What this combination achieves

1. **Wrong password → detect immediately.** Fernet/`InvalidToken` is surfaced to the CLI
   as `Incorrect password!`; a wrong master password never yields partial plaintext or a
   crash.
2. **Fast for the honest user, slow for the attacker.** The same 600,000-iteration
   derivation is paid once per command.
3. **Deterministic re-encryption.** The salt is preserved across saves, so the same
   password always re-derives the same working key.

## Operational recommendations

### 1. Keep vault files out of version control

**This repository currently commits a real encrypted vault at `vault.json`.** Anyone with
access to this repository can attempt to break its master password offline. Remove the file
from usage and add it to `.gitignore` before relying on this tool:

```gitignore
# .gitignore
vault.json
```

If you have already pushed a vault file, consider the contained credentials **compromised**
and rotate them, regardless of how strong the master password is — encrypted blobs can be
cracked offline at the attacker's leisure.

Also consider excluding *all* generated vault artifacts:

```gitignore
.vault/
*.vault.json
```

### 2. Choose a strong master password

The mathematical guarantee is bounded by master-password entropy. A short or dictionary
word makes the 600k PBKDF2 iterations irrelevant. Use a long, unique passphrase (e.g., a
Diceware-style phrase of ≥ 6 words) and never reuse it elsewhere.

### 3. Be mindful of cleartext exposure

- `get` prints passwords to the terminal. At a minimum you are exposed to shoulder-surfing
  and terminal scrollback; depending on your shell and system, also to shell history if you
  ever pass it as a flag (this tool prompts instead, which is good).
- Prefer a screen-locked session or a dedicated tty for sensitive operations.

### 4. Back up responsibly

- The vault file is the only copy of your data. Back it up **encrypted** (i.e., keep a copy
  of `vault.json`) in more than one location.
- Backing up the *decrypted* JSON or pasting passwords elsewhere defeats the entire design.

### 5. Accept the operational gaps

- **No lockout:** any attacker holding the file can brute-force it offline. This is
  acceptable only if the master password has enough entropy (see recommendation 2).
- **No key rotation:** if you believe a master password leaked, re-initialize a fresh vault
  (`password-manager-cli init`) and re-add every credential. Old vault files should be
  shredded, not deleted, since they remain crackable.
- **Overwrite hazard:** `init` silently replaces an existing vault. Always confirm the path
  before running it.

## Security-relevant code locations

| Concern | Location |
|---|---|
| Random salt generation | `src/password_manager_cli/vault.py` — `initialize_vault` |
| Key derivation parameters | `src/password_manager_cli/vault.py` — `PBKDF2HMAC` calls (600_000 iters) |
| Tokenization / validation | `src/password_manager_cli/vault.py` — Fernet usage and `InvalidToken` handling |
| Error surfacing to users | `src/password_manager_cli/cli.py` — `except ValueError` handlers |
| Prompt hiding | `src/password_manager_cli/cli.py` — `hide_input=True` on every password prompt |

## Reporting a vulnerability

This is a learning-oriented project; treat it as such before putting real credentials in it.
If you find a cryptography or implementation flaw, report it privately to the maintainer
(see `pyproject.toml`) rather than opening a public issue with sensitive details.
