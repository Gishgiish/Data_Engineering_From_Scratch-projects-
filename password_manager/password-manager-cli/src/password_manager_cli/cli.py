import click
from . import vault

# This creates the main command group
@click.group()
def cli():
    """A secure CLI password manager."""
    pass

@cli.command()
def init():
    """Initialize a new password vault."""
    # 1. Use click.prompt to ask for the master password (hide_input=True)
    password = click.prompt("Enter your password", hide_input=True)
    # 2. Ask them to confirm it (hide_input=True)
    confirm_password = click.prompt("Confirm your password", hide_input=True)
    # 3. Check if they match. If not, use click.echo("Passwords do not match!") and return.
    if password != confirm_password:
        click.echo("Passwords do not match!")
        return
    # 4. Call vault.initialize_vault(password, "vault.json")
    vault.initialize_vault(password, "vault.json")
    # 5. Use click.echo to print a success message.
    click.echo("Registration successful!")

@cli.command()
def add():
    """Add a new credential to the vault."""
    # 1. Prompt for the master password (hide_input=True)
    master_password = click.prompt("Enter your password", hide_input=True)
    # 2. Wrap vault.unlock_vault in a try/except block. 
    #    If it raises ValueError, use click.echo("Incorrect password!") and return.
    try:
        data = vault.unlock_vault(master_password, "vault.json")
    except ValueError: 
        click.echo("Incorrect password!")
        return
    # 3. Prompt for entry_name, username, and password (hide_input=True for the password).
    entry_name = click.prompt("Enter service name")
    username = click.prompt("Enter username")
    password = click.prompt("Enter password", hide_input=True)
    # 4. Wrap vault.add_entry in a try/except block to catch if the entry already exists.
    try:
        data = vault.add_entry(data, entry_name, username, password)
    except ValueError as e:
        click.echo(e)
        return
    # 5. Call vault.save_vault to persist the changes.
    vault.save_vault(data, master_password, "vault.json")
    # 6. Print success message.
    click.echo(f"Successfully added credentials for '{entry_name}'.")

@cli.command()
def get():
    """Retrieve a credential from the vault."""
    # 1. Prompt for master password (hide_input=True)
    master_password = click.prompt("Enter master password", hide_input=True)
    
    # 2. Unlock the vault (handle ValueError for wrong password).
    try:
        data = vault.unlock_vault(master_password, "vault.json")
    except ValueError:
        click.echo("Incorrect password!")
        return

    # 3. Prompt for the entry_name.
    entry_name = click.prompt("Enter entry name")
    
    # 4. Look up the entry_name in the unlocked vault dictionary.
    # 5. If it exists, print the username and password using click.echo.
    # 6. If it doesn't exist, print an error message.
    if entry_name in data:
        entry = data[entry_name]
        click.echo(f"Username: {entry['username']}")
        click.echo(f"Password: {entry['password']}")
    else:
        click.echo(f"Entry '{entry_name}' not found in the vault.")