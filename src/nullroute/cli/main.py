"""nullroutectl: Typer CLI controlling NullRoute over the Admin REST API."""

from __future__ import annotations

import json
import os
import sys
from typing import Any

import httpx
import typer

app = typer.Typer(name="nullroutectl", help="Control a running NullRoute daemon over its REST API.")
allow_app = typer.Typer(help="Manage allowlist rules.")
deny_app = typer.Typer(help="Manage denylist rules.")
logs_app = typer.Typer(help="Inspect query logs.")

app.add_typer(allow_app, name="allow")
app.add_typer(deny_app, name="deny")
app.add_typer(logs_app, name="logs")


def _client() -> httpx.Client:
    base_url = os.environ.get("NULLROUTE_API_URL", "http://127.0.0.1:8080").rstrip("/")
    token = os.environ.get("NULLROUTE_API_TOKEN", "")
    headers: dict[str, str] = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return httpx.Client(base_url=base_url, headers=headers, timeout=15.0)


def _request(method: str, path: str, **kwargs: Any) -> Any:
    with _client() as client:
        resp = client.request(method, path, **kwargs)
    if resp.status_code >= 400:
        typer.echo(f"Error {resp.status_code}: {resp.text}", err=True)
        raise typer.Exit(code=1)
    return resp.json()


@app.command()
def status() -> None:
    """Show live query, block rate, cache hit rate, and pause status."""
    data = _request("GET", "/api/stats/summary")
    typer.echo(json.dumps(data, indent=2))


@app.command()
def reload() -> None:
    """Reload configuration, blocklists, and client profiles."""
    data = _request("POST", "/api/reload")
    typer.echo(f"Reloaded ({data.get('rules', 0)} active rules)")


@app.command()
def pause(
    minutes: int = typer.Argument(..., help="Duration in minutes (e.g. 5, 15, 30, 60)"),
) -> None:
    """Temporarily pause DNS filtering."""
    data = _request("POST", "/api/pause", json={"minutes": minutes})
    typer.echo(f"Filtering paused until {data.get('paused_until')}")


@app.command()
def resume() -> None:
    """Resume DNS filtering immediately."""
    _request("DELETE", "/api/pause")
    typer.echo("Filtering resumed")


@allow_app.command("add")
def allow_add(domain: str, exact: bool = False, comment: str = "") -> None:
    """Add a domain to the allowlist."""
    match_type = "exact" if exact else "suffix"
    data = _request(
        "POST",
        "/api/rules",
        json={"kind": "allow", "match_type": match_type, "value": domain, "comment": comment},
    )
    typer.echo(f"Added allow rule #{data['id']}: {data['value']}")


@allow_app.command("remove")
def allow_remove(domain: str) -> None:
    """Remove an allowlist rule matching domain."""
    rules = _request("GET", "/api/rules", params={"kind": "allow"})
    matched = [r for r in rules if r["value"] == domain.strip().lower().rstrip(".")]
    if not matched:
        typer.echo(f"No allow rule found for {domain}", err=True)
        raise typer.Exit(code=1)
    for r in matched:
        _request("DELETE", f"/api/rules/{r['id']}")
        typer.echo(f"Removed allow rule #{r['id']}: {r['value']}")


@deny_app.command("add")
def deny_add(domain: str, exact: bool = False, comment: str = "") -> None:
    """Add a domain to the denylist."""
    match_type = "exact" if exact else "suffix"
    data = _request(
        "POST",
        "/api/rules",
        json={"kind": "deny", "match_type": match_type, "value": domain, "comment": comment},
    )
    typer.echo(f"Added deny rule #{data['id']}: {data['value']}")


@deny_app.command("remove")
def deny_remove(domain: str) -> None:
    """Remove a denylist rule matching domain."""
    rules = _request("GET", "/api/rules", params={"kind": "deny"})
    matched = [r for r in rules if r["value"] == domain.strip().lower().rstrip(".")]
    if not matched:
        typer.echo(f"No deny rule found for {domain}", err=True)
        raise typer.Exit(code=1)
    for r in matched:
        _request("DELETE", f"/api/rules/{r['id']}")
        typer.echo(f"Removed deny rule #{r['id']}: {r['value']}")


@app.command()
def query(
    name: str = typer.Argument(..., help="Domain name to resolve"),
    qtype: str = typer.Argument("A", help="RR type (A, AAAA, CNAME, MX, TXT, HTTPS)"),
) -> None:
    """Run a diagnostic query through the pipeline and print the full decision trace."""
    data = _request("POST", "/api/diagnostics/query", json={"name": name, "type": qtype.upper()})
    typer.echo(json.dumps(data, indent=2))


@logs_app.command("tail")
def logs_tail(limit: int = typer.Option(20, "--limit", "-n")) -> None:
    """Print the most recent query log entries."""
    data = _request("GET", "/api/logs", params={"page": 1, "page_size": limit})
    for row in data.get("items", []):
        typer.echo(
            f"[{row['action']:<13}] {row['client_ip']:<15} {row['qname']} "
            f"(type={row['qtype']}, {row['latency_ms']:.2f}ms)"
        )


if __name__ == "__main__":
    sys.exit(app())
