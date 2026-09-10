"""Interactive command-line interface for the password vault.

The Click command group and the interactive subcommands live here. The
commands are intentionally thin: they gather input via ``click.prompt``
and delegate all encryption and persistence work to :mod:`.vault`.
"""

import click

from . import vault


@click.group()
def cli() -> None:
    """A secure CLI password manager."""

@cli.command()
def init() -> None:
    """Initialize a new password vault.

    Prompts for the master password twice (hidden input) and creates
    ``vault.json``. An existing vault at that path is overwritten.
    """
    # 1. Ask for the master password (hidden input).
    password = click.prompt("Enter your password", hide_input=True)

    # 2. Ask for confirmation.
    confirm_password = click.prompt("Confirm your password", hide_input=True)

    # 3. Reject a mismatch before touching the vault.
    if password != confirm_password:
        click.echo("Passwords do not match!")
        return

    # 4. Create the vault file.
    vault.initialize_vault(password, "vault.json")

    # 5. Confirm success.
    click.echo("Registration successful!")

@cli.command()
def add() -> None:
    """Add a new credential to the vault.

    Unlocks the vault with the master password, collects the new entry's
    details, and re-encrypts the updated vault back to disk.
    """
    # 1. Prompt for the master password (hidden input).
    master_password = click.prompt("Enter your password", hide_input=True)

    # 2. Unlock the vault; a wrong password raises ValueError.
    try:
        data = vault.unlock_vault(master_password, "vault.json")
    except ValueError:
        click.echo("Incorrect password!")
        return

    # 3. Collect the credential details (password is hidden).
    entry_name = click.prompt("Enter service name")
    username = click.prompt("Enter username")
    password = click.prompt("Enter password", hide_input=True)

    # 4. Add the entry, rejecting duplicates.
    try:
        data = vault.add_entry(data, entry_name, username, password)
    except ValueError as e:
        click.echo(e)
        return

    # 5. Persist the updated vault.
    vault.save_vault(data, master_password, "vault.json")

    # 6. Confirm success.
    click.echo(f"Successfully added credentials for '{entry_name}'.")

@cli.command()
def get() -> None:
    """Retrieve a credential from the vault.

    Unlocks the vault and prints the username and password for the
    requested entry in plaintext to the terminal.
    """
    # 1. Prompt for the master password (hidden input).
    master_password = click.prompt("Enter master password", hide_input=True)

    # 2. Unlock the vault; a wrong password raises ValueError.
    try:
        data = vault.unlock_vault(master_password, "vault.json")
    except ValueError:
        click.echo("Incorrect password!")
        return

    # 3. Ask which entry to look up.
    entry_name = click.prompt("Enter entry name")

    # 4. Print the entry, or a message if it does not exist.
    if entry_name in data:
        entry = data[entry_name]
        click.echo(f"Username: {entry['username']}")
        click.echo(f"Password: {entry['password']}")
    else:
        click.echo(f"Entry '{entry_name}' not found in the vault.")