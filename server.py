import re
import shutil
import subprocess
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("brew-server")

def brew_available() -> str | None:
    """
    Return an error string if Homebrew looks unavailable.
    """
    if shutil.which("brew") is None:
        return (
            "Homebrew ('brew') is not on PATH. Install Homebrew or ensure your shell "
            "sets PATH before starting the MCP server."
        )
    return None


def run_brew(args: list[str], *, timeout: int = 25) -> str:
    cmd = ["brew"] + args
    available_error = brew_available()
    if available_error:
        return available_error

    try:
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError:
        return (
            "Homebrew ('brew') could not be executed. Confirm Homebrew is installed "
            "and accessible to this process."
        )
    except subprocess.TimeoutExpired:
        return (
            f"Timed out running: {' '.join(cmd)} after {timeout} seconds. "
            "For long-running operations, run the command directly in your terminal."
        )
    except PermissionError as e:
        return (
            f"Permission error running: {' '.join(cmd)}. "
            f"Details: {e}. Try running the command manually to inspect the environment."
        )
    except Exception as e:
        return f"Exception while running {' '.join(cmd)}: {e}"

    stdout = (result.stdout or "").strip()
    stderr = (result.stderr or "").strip()

    if result.returncode != 0:
        return (
            f"brew returned {result.returncode} for: {' '.join(cmd)}\n"
            f"STDERR:\n{stderr or '(none)'}\n"
            f"STDOUT:\n{stdout or '(none)'}"
        )

    if stderr:
        return (
            f"brew completed with warnings for: {' '.join(cmd)}\n"
            f"STDERR:\n{stderr}\n"
            f"STDOUT:\n{stdout or '(none)'}"
        )

    return stdout or "(no output)"


NAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9+_.@/-]*$")


def validate_name(name: str, *, kind: str) -> str | None:
    """
    Basic validation to avoid obviously bad args for formulas/casks/taps.
    """
    if not name:
        return f"A {kind} name is required."
    if not NAME_PATTERN.match(name):
        return (
            f"Invalid {kind} name '{name}'. Use letters, numbers, '+', '_', '.', '-', '@', and '/'."
        )
    return None

def check_formula_exists(formula: str, *, is_cask: bool = False) -> str | None:
    """
    Return None if the formula/cask appears to exist, else a human-readable error message.
    """
    validation_error = validate_name(formula, kind="cask" if is_cask else "formula")
    if validation_error:
        return validation_error

    available_error = brew_available()
    if available_error:
        return available_error

    args = ["info"]
    if is_cask:
        args.append("--cask")
    args.append(formula)

    try:
        result = subprocess.run(
            ["brew", *args],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=10,
        )
        combined = (result.stderr or "") + "\n" + (result.stdout or "")
        combined = combined.strip()

        if result.returncode == 0:
            return None

        if "No available formula" in combined or "No formulae found" in combined or "Cask" in combined:
            label = "cask" if is_cask else "formula"
            return (
                f"{label.capitalize()} '{formula}' does not exist or is not available in your tapped repositories.\n"
                f"Raw brew message:\n{combined or '(no message)'}"
            )
        return None
    except subprocess.TimeoutExpired:
        return (
            f"Timed out while checking {'cask' if is_cask else 'formula'} '{formula}' with 'brew info'. "
            f"Try running 'brew info {formula}' directly in your terminal."
        )
    except FileNotFoundError:
        return "Homebrew ('brew') could not be executed while checking existence."
    except PermissionError as e:
        return f"Permission error while checking {'cask' if is_cask else 'formula'} '{formula}': {e}"
    except Exception as e:
        return f"Error while checking {'cask' if is_cask else 'formula'} '{formula}': {e}"


def check_formula_installed(formula: str, *, is_cask: bool = False) -> str | None:
    """
    Return None if the formula/cask appears installed, else a human-readable error.
    """
    validation_error = validate_name(formula, kind="cask" if is_cask else "formula")
    if validation_error:
        return validation_error

    available_error = brew_available()
    if available_error:
        return available_error

    args = ["list"]
    if is_cask:
        args.append("--cask")
    args.append(formula)

    try:
        result = subprocess.run(
            ["brew", *args],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=10,
        )
        if result.returncode == 0:
            return None

        combined = (result.stderr or "") + "\n" + (result.stdout or "")
        combined = combined.strip()
        label = "cask" if is_cask else "formula"
        return (
            f"{label.capitalize()} '{formula}' does not appear to be installed.\n"
            f"Raw brew message:\n{combined or '(no message)'}"
        )
    except subprocess.TimeoutExpired:
        return (
            f"Timed out while checking installation status for '{formula}'. "
            f"Try running 'brew list {formula}' directly in your terminal."
        )
    except FileNotFoundError:
        return "Homebrew ('brew') could not be executed while checking installation status."
    except PermissionError as e:
        return f"Permission error while checking installation status for '{formula}': {e}"
    except Exception as e:
        return f"Error while checking installation status for '{formula}': {e}"

@mcp.tool(name="brew_update", description="Update Homebrew itself (no formulas).")
def brew_update() -> str:
    """Run `brew update`."""
    return run_brew(["update"])


@mcp.tool(
    name="brew_upgrade",
    description=(
        "Upgrade Homebrew formulas. "
        "If 'formula' is omitted or empty, upgrades all outdated formulas."
    ),
)
def brew_upgrade(formula: str | None = None, *, cask: bool = False) -> str:
    """
    Upgrade Homebrew formulas.

    Args:
        formula: Optional formula name, e.g. 'ffmpeg'.
                 If omitted or empty, runs `brew upgrade` for all formulas.
        cask: When true, operates on casks.
    """
    args = ["upgrade"]
    if cask:
        args.append("--cask")
    if formula:
        exists_error = check_formula_exists(formula, is_cask=cask)
        if exists_error:
            return exists_error
        args.append(formula)
    return run_brew(args, timeout=120 if not formula else 45)

@mcp.tool(name="brew_install", description="Install a Homebrew formula.")
def brew_install(formula: str, *, cask: bool = False) -> str:
    """
    Install a Homebrew formula.

    Args:
        formula: The formula name, e.g. 'htop'.
        cask: When true, installs as a cask.
    """
    exists_error = check_formula_exists(formula, is_cask=cask)
    if exists_error:
        return exists_error
    args = ["install"]
    if cask:
        args.append("--cask")
    args.append(formula)
    return run_brew(args, timeout=90)

@mcp.tool(name="brew_uninstall", description="Uninstall a Homebrew formula.")
def brew_uninstall(formula: str, *, cask: bool = False) -> str:
    """
    Uninstall a Homebrew formula.

    Args:
        formula: The formula name, e.g. 'htop'.
        cask: When true, uninstalls as a cask.
    """
    installed_error = check_formula_installed(formula, is_cask=cask)
    if installed_error:
        return installed_error
    args = ["uninstall"]
    if cask:
        args.append("--cask")
    args.append(formula)
    return run_brew(args)



@mcp.tool(
    name="brew_search",
    description="Search for Homebrew formulas and casks matching a query string.",
)
def brew_search(query: str) -> str:
    """
    Search Homebrew formulas and casks.

    Args:
        query: A search string, e.g. 'cloudflare' or 'ffmpeg'.
    """
    return run_brew(["search", query])


@mcp.tool(name="brew_outdated", description="List outdated Homebrew formulas.")
def brew_outdated(*, cask: bool = False) -> str:
    """List outdated Homebrew formulas (or casks when cask=True)."""
    args = ["outdated"]
    if cask:
        args.append("--cask")
    return run_brew(args)

@mcp.tool(name="brew_list", description="List installed Homebrew formulas or casks.")
def brew_list(*, cask: bool = False) -> str:
    """List installed Homebrew formulas, or casks when cask=True."""
    args = ["list"]
    if cask:
        args.append("--cask")
    return run_brew(args)


@mcp.tool(name="brew_info", description="Show details about a formula or cask.")
def brew_info(name: str, *, cask: bool = False) -> str:
    """Return `brew info` for a formula or cask."""
    exists_error = check_formula_exists(name, is_cask=cask)
    if exists_error:
        return exists_error
    args = ["info"]
    if cask:
        args.append("--cask")
    args.append(name)
    return run_brew(args)


@mcp.tool(name="brew_cleanup", description="Remove old downloads and outdated versions.")
def brew_cleanup(*, prune_all: bool = False) -> str:
    """Run `brew cleanup` (with `--prune=all` when prune_all=True)."""
    args = ["cleanup"]
    if prune_all:
        args.append("--prune=all")
    return run_brew(args, timeout=120)


@mcp.tool(name="brew_doctor", description="Run brew doctor to check the setup.")
def brew_doctor() -> str:
    """Run `brew doctor` to diagnose environment issues."""
    return run_brew(["doctor"], timeout=90)


@mcp.tool(name="brew_services", description="List Homebrew services status.")
def brew_services() -> str:
    """List services managed by Homebrew."""
    return run_brew(["services", "list"])


@mcp.tool(name="brew_service_start", description="Start a Homebrew service.")
def brew_service_start(formula: str) -> str:
    installed_error = check_formula_installed(formula)
    if installed_error:
        return installed_error
    return run_brew(["services", "start", formula])


@mcp.tool(name="brew_service_stop", description="Stop a Homebrew service.")
def brew_service_stop(formula: str) -> str:
    installed_error = check_formula_installed(formula)
    if installed_error:
        return installed_error
    return run_brew(["services", "stop", formula])


@mcp.tool(name="brew_service_restart", description="Restart a Homebrew service.")
def brew_service_restart(formula: str) -> str:
    installed_error = check_formula_installed(formula)
    if installed_error:
        return installed_error
    return run_brew(["services", "restart", formula])


@mcp.tool(name="brew_tap", description="Add a Homebrew tap.")
def brew_tap(tap_name: str) -> str:
    validation_error = validate_name(tap_name, kind="tap")
    if validation_error:
        return validation_error
    return run_brew(["tap", tap_name])


@mcp.tool(name="brew_untap", description="Remove a Homebrew tap.")
def brew_untap(tap_name: str) -> str:
    validation_error = validate_name(tap_name, kind="tap")
    if validation_error:
        return validation_error
    return run_brew(["untap", tap_name])


@mcp.tool(name="brew_pin", description="Pin a formula to prevent upgrades.")
def brew_pin(formula: str) -> str:
    installed_error = check_formula_installed(formula)
    if installed_error:
        return installed_error
    return run_brew(["pin", formula])


@mcp.tool(name="brew_unpin", description="Unpin a formula to allow upgrades.")
def brew_unpin(formula: str) -> str:
    installed_error = check_formula_installed(formula)
    if installed_error:
        return installed_error
    return run_brew(["unpin", formula])

if __name__ == "__main__":
    mcp.run(transport="stdio")
