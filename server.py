import subprocess
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("brew-server")

def run_brew(args: list[str]) -> str:
    try:
        result = subprocess.run(
            ["brew"] + args,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=25,
        )
        stdout = result.stdout.strip()
        stderr = result.stderr.strip()

        if result.returncode != 0:
            return f"Error running brew {' '.join(args)}:\n{stderr or '(no stderr)'}"

        return stdout or "(no output)"
    except subprocess.TimeoutExpired:
        return (
            "Timed out running 'brew "
            + " ".join(args)
            + "' after 25 seconds. "
            "For long upgrades, run this command directly in your terminal instead."
        )
    except Exception as e:
        return f"Exception while running brew {' '.join(args)}: {e}"

def check_formula_exists(formula: str) -> str | None:
    """
    Return None if the formula appears to exist, otherwise a human-readable error message.
    """
    try:
        result = subprocess.run(
            ["brew", "info", formula],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=10,
        )
        combined = (result.stderr or "") + "\n" + (result.stdout or "")
        combined = combined.strip()

        if result.returncode == 0:
            return None

        if "No available formula" in combined or "No formulae found" in combined:
            return (
                f"Formula '{formula}' does not exist or is not available in your tapped repositories.\n"
                f"Raw brew message:\n{combined or '(no message)'}"
            )

        return None
    except subprocess.TimeoutExpired:
        return (
            f"Timed out while checking formula '{formula}' with 'brew info'. "
            f"Try running 'brew info {formula}' directly in your terminal."
        )
    except Exception as e:
        return f"Error while checking formula '{formula}': {e}"


def check_formula_installed(formula: str) -> str | None:
    """
    Return None if the formula appears to be installed, otherwise a human-readable error message.
    """
    try:
        result = subprocess.run(
            ["brew", "list", formula],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=10,
        )
        if result.returncode == 0:
            return None

        combined = (result.stderr or "") + "\n" + (result.stdout or "")
        combined = combined.strip()
        return (
            f"Formula '{formula}' does not appear to be installed.\n"
            f"Raw brew message:\n{combined or '(no message)'}"
        )
    except subprocess.TimeoutExpired:
        return (
            f"Timed out while checking installation status for '{formula}'. "
            f"Try running 'brew list {formula}' directly in your terminal."
        )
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
def brew_upgrade(formula: str | None = None) -> str:
    """
    Upgrade Homebrew formulas.

    Args:
        formula: Optional formula name, e.g. 'ffmpeg'.
                 If omitted or empty, runs `brew upgrade` for all formulas.
    """
    args = ["upgrade"]
    if formula:
        exists_error = check_formula_exists(formula)
        if exists_error:
            return exists_error
        args.append(formula)
    return run_brew(args)

@mcp.tool(name="brew_install", description="Install a Homebrew formula.")
def brew_install(formula: str) -> str:
    """
    Install a Homebrew formula.

    Args:
        formula: The formula name, e.g. 'htop'.
    """
    exists_error = check_formula_exists(formula)
    if exists_error:
        return exists_error
    return run_brew(["install", formula])

@mcp.tool(name="brew_uninstall", description="Uninstall a Homebrew formula.")
def brew_uninstall(formula: str) -> str:
    """
    Uninstall a Homebrew formula.

    Args:
        formula: The formula name, e.g. 'htop'.
    """
    installed_error = check_formula_installed(formula)
    if installed_error:
        return installed_error
    return run_brew(["uninstall", formula])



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
def brew_outdated() -> str:
    """List outdated Homebrew formulas."""
    return run_brew(["outdated"])

@mcp.tool(name="brew_list", description="List installed Homebrew formulas.")
def brew_list() -> str:
    """List installed Homebrew formulas."""
    return run_brew(["list"])

if __name__ == "__main__":
    mcp.run(transport="stdio")