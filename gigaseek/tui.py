"""
GIGASEEK Terminal User Interface
Demon-themed professional TUI built with Rich and Textual
"""

import asyncio
import time
from typing import Optional, List, Dict, Any
from dataclasses import dataclass

from rich.console import Console
from rich.layout import Layout
from rich.panel import Panel
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeElapsedColumn
from rich.live import Live
from rich.text import Text
from rich.align import Align
from rich.tree import Tree
from rich.columns import Columns
from rich.prompt import Prompt, Confirm
from rich.status import Status
from rich.rule import Rule

from .utils.colors import DemonColors, banner, mini_banner, demon_theme
from .core.engine import GigaseekEngine, ScanProgress, ScanResult
from .core.database import Finding


class DemonTUI:
    """
    GIGASEEK Terminal User Interface
    Professional demon-themed interface
    """
    
    def __init__(self):
        self.console = Console(theme=demon_theme)
        self.engine: Optional[GigaseekEngine] = None
        self.running = False
        self.current_target: Optional[str] = None
        self.scan_history: List[Dict] = []
    
    async def run(self):
        """Main TUI loop"""
        self.running = True
        
        # Show banner
        self.console.clear()
        self.console.print(banner())
        self.console.print()
        
        # Initialize engine
        with Status("[bold red]Initializing GIGASEEK Engine...", console=self.console) as status:
            self.engine = GigaseekEngine()
            await self.engine.start()
            status.update("[bold green]Engine ready")
        
        self.console.print()
        self.console.print(Rule("[bold red]⛧ GIGASEEK READY ⛧", style="red"))
        self.console.print()
        
        # Main menu loop
        while self.running:
            try:
                await self._main_menu()
            except KeyboardInterrupt:
                self.console.print("\n[bold red]⛧ Exiting GIGASEEK...[/bold red]")
                break
            except Exception as e:
                self.console.print(f"[bold red]Error: {e}[/bold red]")
        
        # Cleanup
        if self.engine:
            await self.engine.close()
    
    async def _main_menu(self):
        """Display main menu and handle selection"""
        menu = Table(title="[bold red]⛧ MAIN MENU ⛧", box=None, padding=(0, 2))
        menu.add_column("Option", style="bold cyan", justify="right")
        menu.add_column("Description", style="white")
        
        menu.add_row("1", "Username OSINT — enumerate across 50k+ sites")
        menu.add_row("2", "Email OSINT — breaches, accounts, validation")
        menu.add_row("3", "Phone OSINT — carrier, location, social")
        menu.add_row("4", "Domain OSINT — infrastructure, subdomains, tech")
        menu.add_row("5", "Social OSINT — deep profile analysis")
        menu.add_row("6", "Breach Check — data breach correlation")
        menu.add_row("7", "Full Scan — all modules on a target")
        menu.add_row("8", "View Results — browse previous scans")
        menu.add_row("9", "Statistics — engine and database stats")
        menu.add_row("0", "Exit — quit GIGASEEK")
        
        self.console.print(menu)
        self.console.print()
        
        choice = Prompt.ask(
            "[bold red]⛧ Select option[/bold red]",
            choices=["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"],
            default="1"
        )
        
        if choice == "0":
            self.running = False
        elif choice == "1":
            await self._username_scan()
        elif choice == "2":
            await self._email_scan()
        elif choice == "3":
            await self._phone_scan()
        elif choice == "4":
            await self._domain_scan()
        elif choice == "5":
            await self._social_scan()
        elif choice == "6":
            await self._breach_scan()
        elif choice == "7":
            await self._full_scan()
        elif choice == "8":
            await self._view_results()
        elif choice == "9":
            await self._show_statistics()
    
    async def _username_scan(self):
        """Username OSINT scan"""
        self.console.print(Rule("[bold red]USERNAME OSINT", style="red"))
        
        username = Prompt.ask("[bold cyan]Enter username[/bold cyan]")
        if not username:
            return
        
        deep = Confirm.ask("[bold yellow]Deep scan?[/bold yellow] (checks variations)", default=False)
        
        self.current_target = username
        
        # Run scan with progress
        results = await self._run_scan_with_progress("username", username, deep)
        
        # Display results
        self._display_username_results(username, results)
    
    async def _email_scan(self):
        """Email OSINT scan"""
        self.console.print(Rule("[bold red]EMAIL OSINT", style="red"))
        
        email = Prompt.ask("[bold cyan]Enter email address[/bold cyan]")
        if not email:
            return
        
        deep = Confirm.ask("[bold yellow]Deep scan?[/bold yellow]", default=False)
        
        results = await self._run_scan_with_progress("email", email, deep)
        self._display_email_results(email, results)
    
    async def _phone_scan(self):
        """Phone OSINT scan"""
        self.console.print(Rule("[bold red]PHONE OSINT", style="red"))
        
        phone = Prompt.ask("[bold cyan]Enter phone number[/bold cyan] (with country code)")
        if not phone:
            return
        
        results = await self._run_scan_with_progress("phone", phone, False)
        self._display_phone_results(phone, results)
    
    async def _domain_scan(self):
        """Domain OSINT scan"""
        self.console.print(Rule("[bold red]DOMAIN OSINT", style="red"))
        
        domain = Prompt.ask("[bold cyan]Enter domain[/bold cyan]")
        if not domain:
            return
        
        deep = Confirm.ask("[bold yellow]Deep scan?[/bold yellow] (CT logs, etc.)", default=True)
        
        results = await self._run_scan_with_progress("domain", domain, deep)
        self._display_domain_results(domain, results)
    
    async def _social_scan(self):
        """Social OSINT scan"""
        self.console.print(Rule("[bold red]SOCIAL OSINT", style="red"))
        
        target = Prompt.ask("[bold cyan]Enter username, email, or profile URL[/bold cyan]")
        if not target:
            return
        
        results = await self._run_scan_with_progress("social", target, True)
        self._display_social_results(target, results)
    
    async def _breach_scan(self):
        """Breach check"""
        self.console.print(Rule("[bold red]BREACH CHECK", style="red"))
        
        target = Prompt.ask("[bold cyan]Enter email, username, or phone[/bold cyan]")
        if not target:
            return
        
        results = await self._run_scan_with_progress("breach", target, True)
        self._display_breach_results(target, results)
    
    async def _full_scan(self):
        """Full scan with all modules"""
        self.console.print(Rule("[bold red]FULL SCAN — ALL MODULES", style="red"))
        
        target = Prompt.ask("[bold cyan]Enter target[/bold cyan] (username, email, phone, or domain)")
        if not target:
            return
        
        # Determine target type
        target_type = self._detect_target_type(target)
        self.console.print(f"[bold yellow]Detected target type:[/bold yellow] {target_type}")
        
        deep = Confirm.ask("[bold yellow]Deep scan?[/bold yellow]", default=True)
        
        results = await self._run_scan_with_progress(target_type, target, deep, all_modules=True)
        self._display_full_results(target, results)
    
    async def _run_scan_with_progress(
        self,
        target_type: str,
        target: str,
        deep: bool,
        all_modules: bool = False,
    ) -> List[ScanResult]:
        """Run scan with live progress display"""
        
        # Setup progress display
        progress = Progress(
            SpinnerColumn("dots", style="bold red"),
            TextColumn("[bold white]{task.description}"),
            BarColumn(bar_width=40, style="red", complete_style="bright_red"),
            TextColumn("[bold cyan]{task.completed}/{task.total}"),
            TimeElapsedColumn(),
            console=self.console,
        )
        
        with progress:
            task = progress.add_task(
                f"[red]Scanning {target_type}: {target}...",
                total=100,
            )
            
            # Register progress callback
            def update_progress(scan_progress: ScanProgress):
                completed_pct = int(
                    (scan_progress.completed_modules / max(scan_progress.total_modules, 1)) * 100
                )
                progress.update(
                    task,
                    completed=completed_pct,
                    description=f"[red]{scan_progress.current_module}...",
                )
            
            self.engine.register_progress_callback(update_progress)
            
            # Run scan
            if all_modules:
                results = await self.engine.scan(target_type, target, deep=deep)
            else:
                module_map = {
                    "username": ["username", "social", "breach"],
                    "email": ["email", "breach", "social"],
                    "phone": ["phone", "breach"],
                    "domain": ["domain", "breach"],
                    "social": ["social"],
                    "breach": ["breach"],
                }
                modules = module_map.get(target_type, [target_type])
                results = await self.engine.scan(target_type, target, modules=modules, deep=deep)
            
            progress.update(task, completed=100, description="[bold green]Scan complete")
        
        return results
    
    def _display_username_results(self, username: str, results: List[ScanResult]):
        """Display username scan results"""
        self.console.print()
        self.console.print(Rule(f"[bold green]RESULTS: {username}", style="green"))
        
        total_found = sum(r.findings_count for r in results)
        
        if total_found == 0:
            self.console.print("[bold yellow]No accounts found.[/bold yellow]")
            return
        
        # Summary table
        summary = Table(title="[bold red]Account Summary", box=None)
        summary.add_column("Site", style="bold cyan")
        summary.add_column("URL", style="blue")
        summary.add_column("Confidence", style="yellow")
        
        for result in results:
            for finding in result.findings:
                if finding.data_type == "username":
                    site = finding.raw_data.get("site", "Unknown")
                    url = finding.raw_data.get("profile_url", finding.url)
                    conf = finding.confidence
                    
                    summary.add_row(site, url, f"{conf}%")
        
        self.console.print(summary)
        
        # High confidence accounts
        high_conf = []
        for result in results:
            for finding in result.findings:
                if finding.confidence >= 90:
                    high_conf.append(finding)
        
        if high_conf:
            self.console.print()
            self.console.print("[bold red]⛧ HIGH CONFIDENCE ACCOUNTS ⛧[/bold red]")
            for finding in high_conf:
                site = finding.raw_data.get("site", "Unknown")
                url = finding.raw_data.get("profile_url", finding.url)
                self.console.print(f"  [bold green]✓[/bold green] [cyan]{site}[/cyan]: {url}")
        
        # Save to history
        self.scan_history.append({
            "target": username,
            "type": "username",
            "timestamp": time.time(),
            "findings": total_found,
        })
    
    def _display_email_results(self, email: str, results: List[ScanResult]):
        """Display email scan results"""
        self.console.print()
        self.console.print(Rule(f"[bold green]RESULTS: {email}", style="green"))
        
        # Group findings by type
        breaches = []
        accounts = []
        gravatar = None
        
        for result in results:
            for finding in result.findings:
                if finding.data_type == "email_breach":
                    breaches.append(finding)
                elif finding.data_type == "email_account":
                    accounts.append(finding)
                elif finding.data_type == "email_gravatar_profile":
                    gravatar = finding
        
        # Breach table
        if breaches:
            self.console.print()
            breach_table = Table(title="[bold red]⛧ BREACHES ⛧", box=None)
            breach_table.add_column("Breach", style="bold red")
            breach_table.add_column("Date", style="yellow")
            breach_table.add_column("Data Compromised", style="white")
            
            for breach in breaches:
                name = breach.raw_data.get("breach_name", "Unknown")
                date = breach.raw_data.get("breach_date", "Unknown")
                classes = ", ".join(breach.raw_data.get("data_classes", [])[:5])
                
                breach_table.add_row(name, date, classes)
            
            self.console.print(breach_table)
        
        # Accounts
        if accounts:
            self.console.print()
            self.console.print("[bold cyan]Linked Accounts:[/bold cyan]")
            for acc in accounts:
                service = acc.raw_data.get("service", "Unknown")
                username = acc.raw_data.get("username", "")
                url = acc.raw_data.get("profile_url", "")
                self.console.print(f"  [bold green]→[/bold green] {service}: {username} ({url})")
        
        # Gravatar
        if gravatar:
            self.console.print()
            self.console.print("[bold magenta]Gravatar Profile:[/bold magenta]")
            display_name = gravatar.raw_data.get("display_name")
            location = gravatar.raw_data.get("current_location")
            if display_name:
                self.console.print(f"  Name: {display_name}")
            if location:
                self.console.print(f"  Location: {location}")
            
            linked = gravatar.raw_data.get("accounts", [])
            if linked:
                self.console.print(f"  Linked accounts: {len(linked)}")
                for acc in linked[:5]:
                    self.console.print(f"    - {acc.get('service')}: {acc.get('username')}")
        
        self.scan_history.append({
            "target": email,
            "type": "email",
            "timestamp": time.time(),
            "findings": sum(r.findings_count for r in results),
        })
    
    def _display_phone_results(self, phone: str, results: List[ScanResult]):
        """Display phone scan results"""
        self.console.print()
        self.console.print(Rule(f"[bold green]RESULTS: {phone}", style="green"))
        
        for result in results:
            for finding in result.findings:
                if finding.data_type == "phone_info":
                    info_table = Table(box=None)
                    info_table.add_column("Field", style="bold cyan")
                    info_table.add_column("Value", style="white")
                    
                    info_table.add_row("E.164", finding.raw_data.get("e164", ""))
                    info_table.add_row("International", finding.raw_data.get("international", ""))
                    info_table.add_row("National", finding.raw_data.get("national", ""))
                    info_table.add_row("Country Code", str(finding.raw_data.get("country_code", "")))
                    info_table.add_row("Region", finding.raw_data.get("region_code", ""))
                    info_table.add_row("Carrier", finding.raw_data.get("carrier", "Unknown"))
                    info_table.add_row("Location", finding.raw_data.get("location", "Unknown"))
                    info_table.add_row("Type", finding.raw_data.get("number_type", ""))
                    
                    self.console.print(info_table)
                
                elif finding.data_type == "phone_whatsapp":
                    self.console.print(f"\n[bold green]✓ WhatsApp:[/bold green] {finding.raw_data.get('url')}")
                
                elif finding.data_type == "phone_telegram":
                    self.console.print(f"[bold green]✓ Telegram:[/bold green] Possible account found")
        
        self.scan_history.append({
            "target": phone,
            "type": "phone",
            "timestamp": time.time(),
            "findings": sum(r.findings_count for r in results),
        })
    
    def _display_domain_results(self, domain: str, results: List[ScanResult]):
        """Display domain scan results"""
        self.console.print()
        self.console.print(Rule(f"[bold green]RESULTS: {domain}", style="green"))
        
        for result in results:
            for finding in result.findings:
                if finding.data_type == "domain_ips":
                    self.console.print(f"\n[bold cyan]IPs:[/bold cyan] {', '.join(finding.raw_data.get('ips', []))}")
                
                elif finding.data_type == "domain_subdomains":
                    subs = finding.raw_data.get("subdomains", [])
                    self.console.print(f"\n[bold cyan]Subdomains ({len(subs)}):[/bold cyan]")
                    for sub in subs[:20]:
                        self.console.print(f"  • {sub}")
                    if len(subs) > 20:
                        self.console.print(f"  ... and {len(subs) - 20} more")
                
                elif finding.data_type == "domain_tech_stack":
                    techs = finding.raw_data.get("technologies", [])
                    self.console.print(f"\n[bold cyan]Tech Stack:[/bold cyan] {', '.join(techs)}")
                
                elif finding.data_type == "domain_ssl_sans":
                    sans = finding.raw_data.get("sans", [])
                    if sans:
                        self.console.print(f"\n[bold cyan]SSL Cert Domains:[/bold cyan]")
                        for san in sans[:10]:
                            self.console.print(f"  • {san}")
                
                elif finding.data_type == "domain_whois":
                    whois = finding.raw_data
                    self.console.print(f"\n[bold cyan]WHOIS:[/bold cyan]")
                    self.console.print(f"  Registrar: {whois.get('registrar', 'Unknown')}")
                    self.console.print(f"  Created: {whois.get('creation_date', 'Unknown')}")
                    self.console.print(f"  Expires: {whois.get('expiration_date', 'Unknown')}")
                    if whois.get('emails'):
                        self.console.print(f"  Contact Emails: {', '.join(whois['emails'])}")
        
        self.scan_history.append({
            "target": domain,
            "type": "domain",
            "timestamp": time.time(),
            "findings": sum(r.findings_count for r in results),
        })
    
    def _display_social_results(self, target: str, results: List[ScanResult]):
        """Display social scan results"""
        self.console.print()
        self.console.print(Rule(f"[bold green]RESULTS: {target}", style="green"))
        
        profiles = []
        emails = []
        cross_links = []
        
        for result in results:
            for finding in result.findings:
                if finding.data_type == "social_profile":
                    profiles.append(finding)
                elif finding.data_type == "email_social_bio":
                    emails.append(finding)
                elif finding.data_type == "social_cross_link":
                    cross_links.append(finding)
        
        if profiles:
            self.console.print("\n[bold cyan]Profiles Found:[/bold cyan]")
            for profile in profiles:
                platform = profile.raw_data.get("platform", "Unknown")
                username = profile.raw_data.get("username", "")
                name = profile.raw_data.get("display_name", "")
                followers = profile.raw_data.get("followers")
                
                line = f"  [bold green]✓[/bold green] [cyan]{platform}[/cyan]: {username}"
                if name:
                    line += f" ({name})"
                if followers:
                    line += f" — {followers:,} followers"
                self.console.print(line)
        
        if emails:
            self.console.print(f"\n[bold yellow]Emails in bios ({len(emails)}):[/bold yellow]")
            for email in emails[:10]:
                self.console.print(f"  • {email.data_value}")
        
        if cross_links:
            self.console.print(f"\n[bold magenta]Cross-platform links ({len(cross_links)}):[/bold magenta]")
            for link in cross_links[:10]:
                self.console.print(f"  • {link.data_value}")
        
        self.scan_history.append({
            "target": target,
            "type": "social",
            "timestamp": time.time(),
            "findings": sum(r.findings_count for r in results),
        })
    
    def _display_breach_results(self, target: str, results: List[ScanResult]):
        """Display breach check results"""
        self.console.print()
        self.console.print(Rule(f"[bold green]BREACH CHECK: {target}", style="green"))
        
        breaches = []
        possible = []
        
        for result in results:
            for finding in result.findings:
                if finding.data_type == "breach_email":
                    breaches.append(finding)
                elif "possible" in finding.data_type:
                    possible.append(finding)
        
        if breaches:
            self.console.print(f"\n[bold red]⛧ CONFIRMED BREACHES ({len(breaches)}) ⛧[/bold red]")
            for breach in breaches:
                name = breach.raw_data.get("breach_name", "Unknown")
                date = breach.raw_data.get("breach_date", "")
                count = breach.raw_data.get("compromised_accounts", 0)
                classes = breach.raw_data.get("data_classes", [])
                
                self.console.print(f"\n  [bold red]{name}[/bold red] ({date})")
                self.console.print(f"    Accounts: {count:,}")
                self.console.print(f"    Data: {', '.join(classes[:8])}")
        else:
            self.console.print("\n[bold green]✓ No confirmed breaches found.[/bold green]")
        
        if possible:
            self.console.print(f"\n[yellow]Possible data found in {len(possible)} sources:[/yellow]")
            for p in possible:
                self.console.print(f"  • {p.source}: {p.url}")
        
        self.scan_history.append({
            "target": target,
            "type": "breach",
            "timestamp": time.time(),
            "findings": sum(r.findings_count for r in results),
        })
    
    def _display_full_results(self, target: str, results: List[ScanResult]):
        """Display full scan results"""
        self.console.print()
        self.console.print(Rule(f"[bold red]⛧ FULL SCAN RESULTS: {target} ⛧", style="red"))
        
        total_findings = sum(r.findings_count for r in results)
        
        # Summary
        summary = Table(box=None, title="[bold red]Scan Summary")
        summary.add_column("Module", style="bold cyan")
        summary.add_column("Findings", style="yellow", justify="right")
        summary.add_column("Duration", style="green", justify="right")
        summary.add_column("Status", style="white")
        
        for result in results:
            status = "✓" if not result.error else "✗"
            summary.add_row(
                result.module,
                str(result.findings_count),
                f"{result.duration:.2f}s",
                status,
            )
        
        summary.add_row(
            "[bold]TOTAL[/bold]",
            f"[bold]{total_findings}[/bold]",
            "",
            "",
        )
        
        self.console.print(summary)
        
        # Detailed results by module
        for result in results:
            if result.findings_count > 0:
                self.console.print()
                self.console.print(Rule(f"[bold cyan]{result.module.upper()}", style="cyan"))
                
                # Group by data type
                by_type = {}
                for finding in result.findings:
                    if finding.data_type not in by_type:
                        by_type[finding.data_type] = []
                    by_type[finding.data_type].append(finding)
                
                for data_type, findings in by_type.items():
                    self.console.print(f"\n[bold yellow]{data_type}[/bold yellow] ({len(findings)})")
                    for finding in findings[:5]:
                        self.console.print(f"  • {finding.data_value[:80]}")
                    if len(findings) > 5:
                        self.console.print(f"  ... and {len(findings) - 5} more")
        
        self.scan_history.append({
            "target": target,
            "type": "full",
            "timestamp": time.time(),
            "findings": total_findings,
        })
    
    async def _view_results(self):
        """View scan history"""
        self.console.print(Rule("[bold red]SCAN HISTORY", style="red"))
        
        if not self.scan_history:
            self.console.print("[yellow]No scans yet.[/yellow]")
            return
        
        history_table = Table(box=None)
        history_table.add_column("#", style="dim")
        history_table.add_column("Target", style="bold cyan")
        history_table.add_column("Type", style="yellow")
        history_table.add_column("Findings", style="green", justify="right")
        history_table.add_column("Time", style="dim")
        
        for i, scan in enumerate(reversed(self.scan_history[-20:]), 1):
            time_str = time.strftime("%H:%M:%S", time.localtime(scan["timestamp"]))
            history_table.add_row(
                str(i),
                scan["target"],
                scan["type"],
                str(scan["findings"]),
                time_str,
            )
        
        self.console.print(history_table)
        
        # Option to view database
        if Confirm.ask("\nView database statistics?", default=False):
            await self._show_statistics()
    
    async def _show_statistics(self):
        """Show engine statistics"""
        self.console.print(Rule("[bold red]STATISTICS", style="red"))
        
        stats = await self.engine.get_statistics()
        
        # Database stats
        db_stats = stats.get("database", {})
        db_table = Table(title="[bold cyan]Database", box=None)
        db_table.add_column("Metric", style="white")
        db_table.add_column("Value", style="yellow", justify="right")
        
        db_table.add_row("Total Targets", str(db_stats.get("total_targets", 0)))
        db_table.add_row("Total Findings", str(db_stats.get("total_findings", 0)))
        db_table.add_row("Total Scans", str(db_stats.get("total_scans", 0)))
        
        self.console.print(db_table)
        
        # Findings by type
        findings_by_type = db_stats.get("findings_by_type", {})
        if findings_by_type:
            self.console.print("\n[bold cyan]Findings by Type:[/bold cyan]")
            for data_type, count in sorted(findings_by_type.items(), key=lambda x: x[1], reverse=True):
                self.console.print(f"  {data_type}: {count}")
        
        # Crawler stats
        crawler_stats = stats.get("crawler", {})
        if crawler_stats:
            self.console.print(f"\n[bold cyan]Crawler:[/bold cyan]")
            self.console.print(f"  URLs crawled: {crawler_stats.get('urls_crawled', 0)}")
            self.console.print(f"  URLs failed: {crawler_stats.get('urls_failed', 0)}")
            if crawler_stats.get('urls_per_second'):
                self.console.print(f"  Speed: {crawler_stats['urls_per_second']:.1f} urls/sec")
        
        # Resolver stats
        resolver_stats = stats.get("resolver", {})
        if resolver_stats:
            self.console.print(f"\n[bold cyan]Resolver:[/bold cyan]")
            self.console.print(f"  DNS queries: {resolver_stats.get('total_queries', 0)}")
            self.console.print(f"  Cache hit rate: {resolver_stats.get('cache_hit_rate', '0%')}")
        
        # Modules
        modules = stats.get("modules_loaded", [])
        self.console.print(f"\n[bold cyan]Loaded Modules ({len(modules)}):[/bold cyan]")
        for module in modules:
            self.console.print(f"  • {module}")
    
    def _detect_target_type(self, target: str) -> str:
        """Auto-detect target type"""
        if '@' in target and '.' in target:
            return "email"
        elif target.startswith('http') or '.' in target and ' ' not in target:
            # Could be domain or URL
            if target.count('.') >= 1 and not target.replace('.', '').replace('-', '').replace('_', '').isalnum():
                return "domain"
            elif target.replace('.', '').replace('-', '').replace('_', '').isalnum():
                return "username"
            return "domain"
        elif target.startswith('+') or target.replace('+', '').replace('-', '').replace(' ', '').isdigit():
            return "phone"
        else:
            return "username"


def run_tui():
    """Run the TUI"""
    tui = DemonTUI()
    asyncio.run(tui.run())
