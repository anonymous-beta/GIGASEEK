"""
GIGASEEK Command Line Interface
Quick commands for terminal use
"""

import click
import asyncio
import json
from rich.console import Console
from rich.table import Table
from rich.json import JSON

from .utils.colors import banner, demon_theme
from .core.engine import GigaseekEngine


console = Console(theme=demon_theme)


@click.group()
@click.version_option(version="1.0.0", prog_name="gigaseek")
def cli():
    """
    GIGASEEK OSINT Framework — Demon-themed OSINT toolkit
    Creator: Anonymous-beta
    """
    pass


@cli.command()
@click.argument("username")
@click.option("--deep", is_flag=True, help="Deep scan with variations")
@click.option("--output", "-o", type=click.Choice(["json", "table"]), default="table")
def username(username: str, deep: bool, output: str):
    """Scan username across 50k+ websites"""
    console.print(banner())
    
    async def _scan():
        engine = GigaseekEngine()
        await engine.start()
        try:
            results = await engine.scan("username", username, deep=deep)
            
            if output == "json":
                data = []
                for result in results:
                    for finding in result.findings:
                        data.append({
                            "site": finding.raw_data.get("site"),
                            "url": finding.raw_data.get("profile_url"),
                            "confidence": finding.confidence,
                        })
                console.print(JSON(json.dumps(data, indent=2)))
            else:
                table = Table(title=f"Username: {username}")
                table.add_column("Site", style="bold cyan")
                table.add_column("URL", style="blue")
                table.add_column("Confidence", style="yellow")
                
                for result in results:
                    for finding in result.findings:
                        table.add_row(
                            finding.raw_data.get("site", "Unknown"),
                            finding.raw_data.get("profile_url", ""),
                            f"{finding.confidence}%",
                        )
                
                console.print(table)
        finally:
            await engine.close()
    
    asyncio.run(_scan())


@cli.command()
@click.argument("email")
@click.option("--deep", is_flag=True)
def email(email: str, deep: bool):
    """Email OSINT scan"""
    console.print(banner())
    
    async def _scan():
        engine = GigaseekEngine()
        await engine.start()
        try:
            results = await engine.scan("email", email, deep=deep)
            
            for result in results:
                if result.findings:
                    console.print(f"\n[bold red]{result.module.upper()}[/bold red]")
                    for finding in result.findings:
                        console.print(f"  • {finding.data_type}: {finding.data_value[:60]}")
        finally:
            await engine.close()
    
    asyncio.run(_scan())


@cli.command()
@click.argument("domain")
@click.option("--deep", is_flag=True, default=True)
def domain(domain: str, deep: bool):
    """Domain infrastructure scan"""
    console.print(banner())
    
    async def _scan():
        engine = GigaseekEngine()
        await engine.start()
        try:
            results = await engine.scan("domain", domain, deep=deep)
            
            for result in results:
                if result.findings:
                    console.print(f"\n[bold cyan]{result.module.upper()}[/bold cyan]")
                    for finding in result.findings[:10]:
                        console.print(f"  • {finding.data_type}: {str(finding.raw_data)[:80]}")
        finally:
            await engine.close()
    
    asyncio.run(_scan())


@cli.command()
@click.argument("phone")
def phone(phone: str):
    """Phone number OSINT"""
    console.print(banner())
    
    async def _scan():
        engine = GigaseekEngine()
        await engine.start()
        try:
            results = await engine.scan("phone", phone)
            
            for result in results:
                for finding in result.findings:
                    if finding.data_type == "phone_info":
                        console.print(f"[bold cyan]E.164:[/bold cyan] {finding.raw_data.get('e164')}")
                        console.print(f"[bold cyan]Carrier:[/bold cyan] {finding.raw_data.get('carrier')}")
                        console.print(f"[bold cyan]Location:[/bold cyan] {finding.raw_data.get('location')}")
        finally:
            await engine.close()
    
    asyncio.run(_scan())


@cli.command()
@click.argument("target")
@click.option("--type", "target_type", type=click.Choice(["username", "email", "phone", "domain"]), default=None)
@click.option("--deep", is_flag=True, default=True)
@click.option("--output", "-o", type=click.Path(), default=None)
def scan(target: str, target_type: str, deep: bool, output: str):
    """Full OSINT scan on target"""
    console.print(banner())
    
    if not target_type:
        # Auto-detect
        if '@' in target:
            target_type = "email"
        elif target.replace('+', '').replace('-', '').replace(' ', '').isdigit():
            target_type = "phone"
        elif '.' in target:
            target_type = "domain"
        else:
            target_type = "username"
    
    console.print(f"[bold yellow]Target type:[/bold yellow] {target_type}")
    
    async def _scan():
        engine = GigaseekEngine()
        await engine.start()
        try:
            results = await engine.scan(target_type, target, deep=deep)
            
            # Summary
            total = sum(r.findings_count for r in results)
            console.print(f"\n[bold green]Total findings:[/bold green] {total}")
            
            # Export if requested
            if output:
                data = []
                for result in results:
                    for finding in result.findings:
                        data.append({
                            "module": result.module,
                            "type": finding.data_type,
                            "value": finding.data_value,
                            "source": finding.source,
                            "url": finding.url,
                            "confidence": finding.confidence,
                            "raw_data": finding.raw_data,
                        })
                
                with open(output, "w") as f:
                    json.dump(data, f, indent=2)
                console.print(f"[bold green]Results saved to:[/bold green] {output}")
        finally:
            await engine.close()
    
    asyncio.run(_scan())


@cli.command()
def tui():
    """Launch interactive TUI"""
    from .tui import run_tui
    run_tui()


@cli.command()
def web():
    """Launch web interface"""
    from ..web.app import run_web
    run_web()


@cli.command()
def stats():
    """Show statistics"""
    async def _stats():
        engine = GigaseekEngine()
        await engine.start()
        try:
            stats = await engine.get_statistics()
            console.print(JSON(json.dumps(stats, indent=2, default=str)))
        finally:
            await engine.close()
    
    asyncio.run(_stats())


@cli.command()
@click.argument("target")
def breach(target: str):
    """Check breaches for email/username"""
    console.print(banner())
    
    async def _check():
        engine = GigaseekEngine()
        await engine.start()
        try:
            results = await engine.scan("breach", target)
            
            for result in results:
                for finding in result.findings:
                    if "breach" in finding.data_type:
                        console.print(f"[bold red]⛧ {finding.raw_data.get('breach_name')}[/bold red]")
                        console.print(f"  Date: {finding.raw_data.get('breach_date')}")
                        console.print(f"  Data: {', '.join(finding.raw_data.get('data_classes', [])[:5])}")
                        console.print()
        finally:
            await engine.close()
    
    asyncio.run(_check())


if __name__ == "__main__":
    cli()
