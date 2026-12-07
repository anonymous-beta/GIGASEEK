"""
GIGASEEK Email Module
Email OSINT — validation, breach checking, account correlation, pattern analysis
"""

import asyncio
import re
import time
from typing import List, Dict, Optional, Any, Set, Tuple
from dataclasses import dataclass, field
from urllib.parse import quote

from .base import BaseModule
from ..core.database import Finding
from ..utils.validators import validate_email


@dataclass
class EmailInfo:
    """Email information structure"""
    email: str
    valid: bool
    disposable: bool
    mx_records: List[str] = field(default_factory=list)
    smtp_valid: Optional[bool] = None
    breaches: List[Dict] = field(default_factory=list)
    accounts: List[Dict] = field(default_factory=list)
    patterns: List[str] = field(default_factory=list)
    related_emails: List[str] = field(default_factory=list)


class EmailModule(BaseModule):
    """
    Email OSINT module
    Validates emails, checks breaches, finds associated accounts
    """
    
    # Disposable email domains
    DISPOSABLE_DOMAINS = {
        'tempmail.com', 'throwaway.email', 'guerrillamail.com', 'mailinator.com',
        'temp-mail.org', 'fakeinbox.com', 'tempinbox.com', 'yopmail.com',
        'mailnesia.com', 'maildrop.cc', 'harakirimail.com', 'sharklasers.com',
        'guerrillamailblock.com', 'pokemail.net', 'spam4.me', 'grr.la',
        'guerrillamail.info', 'guerrillamail.biz', 'guerrillamail.de',
        'spamgourmet.com', '10minutemail.com', '10minutemail.net',
        'tempmail.de', 'tempmail.eu', 'tempmail.it', 'tempmail.org',
        'disposablemail.com', 'dispostable.com', 'mailcatch.com',
        'mailforspam.com', 'mailtemp.info', 'mintemail.com',
        'mytemp.email', 'nowmymail.com', 'spamfree24.org',
        'trashmail.com', 'trashmail.net', 'trashmail.org',
        'wegwerfmail.de', 'wegwerfmail.net', 'wegwerfmail.org',
    }
    
    # Free email providers
    FREE_PROVIDERS = {
        'gmail.com', 'yahoo.com', 'hotmail.com', 'outlook.com', 'aol.com',
        'icloud.com', 'protonmail.com', 'proton.me', 'tutanota.com',
        'mail.com', 'gmx.com', 'gmx.net', 'zoho.com', 'yandex.com',
        'fastmail.com', 'hushmail.com', 'mail.ru', 'bk.ru', 'inbox.ru',
        'list.ru', 'rambler.ru', 'qq.com', '163.com', '126.com',
        'sina.com', 'sohu.com', 'aliyun.com', ' yeah.net',
    }
    
    @property
    def name(self) -> str:
        return "email"
    
    @property
    def description(self) -> str:
        return "Email validation, breach checking, and account correlation"
    
    def validate_target(self, target: str) -> bool:
        is_valid, _ = validate_email(target)
        return is_valid
    
    async def scan(self, target: str, deep: bool = False) -> List[Finding]:
        """Main email scan"""
        self.logger.info(f"Starting email scan: {target}")
        
        if not self.validate_target(target):
            self.logger.warning(f"Invalid email: {target}")
            return []
        
        findings = []
        email_info = EmailInfo(email=target, valid=True, disposable=False)
        
        # Check if disposable
        domain = target.split('@')[1].lower()
        if domain in self.DISPOSABLE_DOMAINS:
            email_info.disposable = True
            findings.append(Finding(
                target_id=0,
                source="email_validation",
                url="",
                data_type="email_disposable",
                data_value=target,
                confidence=95,
                raw_data={"domain": domain, "disposable": True}
            ))
            self.logger.find(f"Disposable email detected: {domain}")
        
        # MX record check
        mx_findings = await self._check_mx_records(target, email_info)
        findings.extend(mx_findings)
        
        # Breach check
        breach_findings = await self._check_breaches(target, email_info)
        findings.extend(breach_findings)
        
        # Account correlation
        account_findings = await self._find_accounts(target, email_info)
        findings.extend(account_findings)
        
        # Pattern analysis for related emails
        if deep:
            pattern_findings = await self._analyze_patterns(target, email_info)
            findings.extend(pattern_findings)
        
        # Gravatar check
        gravatar_findings = await self._check_gravatar(target)
        findings.extend(gravatar_findings)
        
        self.logger.success(f"Email scan complete: {len(findings)} findings")
        return findings
    
    async def _check_mx_records(self, email: str, info: EmailInfo) -> List[Finding]:
        """Check MX records for email domain"""
        findings = []
        domain = email.split('@')[1]
        
        try:
            mx_result = await self.resolver.resolve(domain, "MX")
            if mx_result.values:
                info.mx_records = mx_result.values
                findings.append(Finding(
                    target_id=0,
                    source="dns_mx",
                    url="",
                    data_type="email_mx",
                    data_value=email,
                    confidence=90,
                    raw_data={"domain": domain, "mx_records": mx_result.values}
                ))
                self.logger.info(f"MX records found for {domain}: {len(mx_result.values)}")
        except Exception as e:
            self.logger.debug(f"MX lookup failed for {domain}: {e}")
        
        return findings
    
    async def _check_breaches(self, email: str, info: EmailInfo) -> List[Finding]:
        """Check email against breach databases"""
        findings = []
        
        # Have I Been Pwned (requires API key, but we can try)
        try:
            hibp_url = f"https://haveibeenpwned.com/api/v3/breachedaccount/{quote(email)}"
            response = await self.crawler.session.get(
                hibp_url,
                headers={
                    "User-Agent": "GIGASEEK/1.0",
                    "hibp-api-key": "",  # Would need API key
                },
                timeout=10,
            )
            
            if response.status == 200:
                import orjson
                breaches = orjson.loads(response.text)
                info.breaches = breaches
                
                for breach in breaches:
                    findings.append(Finding(
                        target_id=0,
                        source="haveibeenpwned",
                        url=f"https://haveibeenpwned.com/PwnedWebsites#{breach.get('Name', '')}",
                        data_type="email_breach",
                        data_value=email,
                        confidence=95,
                        raw_data={
                            "breach_name": breach.get('Name'),
                            "breach_date": breach.get('BreachDate'),
                            "added_date": breach.get('AddedDate'),
                            "description": breach.get('Description'),
                            "data_classes": breach.get('DataClasses', []),
                            "is_verified": breach.get('IsVerified'),
                            "is_sensitive": breach.get('IsSensitive'),
                            "is_retired": breach.get('IsRetired'),
                            "is_spam_list": breach.get('IsSpamList'),
                        }
                    ))
                    self.logger.find(f"Breach found: {breach.get('Name')} ({breach.get('BreachDate')})")
        
        except Exception as e:
            self.logger.debug(f"HIBP check failed: {e}")
        
        # Try public breach search via scraping
        try:
            # Dehashed public search (limited without API)
            dehashed_url = f"https://www.dehashed.com/search?query={quote(email)}"
            response = await self.crawler.session.get(dehashed_url, timeout=10)
            
            if response.status == 200:
                # Check if results appear in page
                if 'result' in response.text.lower() and len(response.text) > 5000:
                    findings.append(Finding(
                        target_id=0,
                        source="dehashed",
                        url=dehashed_url,
                        data_type="email_breach_possible",
                        data_value=email,
                        confidence=60,
                        raw_data={"note": "Possible breach data found, manual verification needed"}
                    ))
        except:
            pass
        
        return findings
    
    async def _find_accounts(self, email: str, info: EmailInfo) -> List[Finding]:
        """Find accounts associated with email"""
        findings = []
        
        # Try known account recovery endpoints
        account_checks = [
            {
                "service": "GitHub",
                "url": "https://api.github.com/search/users",
                "params": {"q": f"{email} in:email"},
                "check": "items",
            },
            {
                "service": "Gravatar",
                "url": f"https://www.gravatar.com/{self._md5_hash(email)}",
                "check": "status",
            },
        ]
        
        for check in account_checks:
            try:
                if check["service"] == "GitHub":
                    response = await self.crawler.session.get(
                        check["url"],
                        params=check.get("params", {}),
                        headers={"Accept": "application/vnd.github.v3+json"},
                        timeout=10,
                    )
                    if response.status == 200:
                        import orjson
                        data = orjson.loads(response.text)
                        if data.get('total_count', 0) > 0:
                            for item in data.get('items', [])[:5]:
                                findings.append(Finding(
                                    target_id=0,
                                    source="github",
                                    url=item.get('html_url', ''),
                                    data_type="email_account",
                                    data_value=email,
                                    confidence=85,
                                    raw_data={
                                        "service": "GitHub",
                                        "username": item.get('login'),
                                        "profile_url": item.get('html_url'),
                                    }
                                ))
                                self.logger.find(f"GitHub account: {item.get('login')}")
                
                elif check["service"] == "Gravatar":
                    response = await self.crawler.session.head(
                        check["url"],
                        timeout=10,
                        allow_redirects=False,
                    )
                    if response.status == 200:
                        findings.append(Finding(
                            target_id=0,
                            source="gravatar",
                            url=check["url"],
                            data_type="email_gravatar",
                            data_value=email,
                            confidence=80,
                            raw_data={"gravatar_url": check["url"], "has_profile": True}
                        ))
                        self.logger.find(f"Gravatar profile exists for {email}")
            
            except Exception as e:
                self.logger.debug(f"Account check failed for {check['service']}: {e}")
        
        return findings
    
    async def _analyze_patterns(self, email: str, info: EmailInfo) -> List[Finding]:
        """Analyze email for pattern-based related emails"""
        findings = []
        
        local_part, domain = email.split('@', 1)
        
        # Common email patterns
        patterns = []
        
        # First initial + last name
        parts = re.split(r'[._-]', local_part)
        if len(parts) >= 2:
            patterns.extend([
                f"{parts[0][0]}{parts[-1]}@{domain}",
                f"{parts[0]}.{parts[-1][0]}@{domain}",
                f"{parts[0][0]}.{parts[-1]}@{domain}",
            ])
        
        # Name variations
        if len(parts) == 2:
            patterns.extend([
                f"{parts[1]}.{parts[0]}@{domain}",
                f"{parts[1]}{parts[0]}@{domain}",
                f"{parts[0]}{parts[1]}@{domain}",
            ])
        
        # Numeric variations
        num_match = re.search(r'(\d+)', local_part)
        if num_match:
            num = num_match.group(1)
            patterns.extend([
                local_part.replace(num, str(int(num) + 1)) + f"@{domain}",
                local_part.replace(num, str(int(num) - 1)) + f"@{domain}",
                local_part.replace(num, '') + f"@{domain}",
            ])
        
        info.patterns = patterns[:10]
        
        # Check if pattern emails might exist (MX check only, no sending)
        for pattern_email in patterns[:5]:
            try:
                pattern_domain = pattern_email.split('@')[1]
                mx_result = await self.resolver.resolve(pattern_domain, "MX")
                if mx_result.values:
                    findings.append(Finding(
                        target_id=0,
                        source="email_pattern",
                        url="",
                        data_type="email_pattern_possible",
                        data_value=pattern_email,
                        confidence=40,
                        raw_data={
                            "original_email": email,
                            "pattern": "derived",
                            "mx_exists": True,
                        }
                    ))
            except:
                pass
        
        return findings
    
    async def _check_gravatar(self, email: str) -> List[Finding]:
        """Check Gravatar profile"""
        findings = []
        
        try:
            import hashlib
            email_hash = hashlib.md5(email.lower().encode()).hexdigest()
            gravatar_url = f"https://www.gravatar.com/{email_hash}.json"
            
            response = await self.crawler.session.get(gravatar_url, timeout=10)
            
            if response.status == 200:
                import orjson
                data = orjson.loads(response.text)
                entry = data.get('entry', [{}])[0]
                
                findings.append(Finding(
                    target_id=0,
                    source="gravatar",
                    url=f"https://en.gravatar.com/{email_hash}",
                    data_type="email_gravatar_profile",
                    data_value=email,
                    confidence=90,
                    raw_data={
                        "display_name": entry.get('displayName'),
                        "about_me": entry.get('aboutMe'),
                        "current_location": entry.get('currentLocation'),
                        "websites": [w.get('url') for w in entry.get('urls', [])],
                        "accounts": [
                            {
                                "service": a.get('shortname'),
                                "url": a.get('url'),
                                "username": a.get('username'),
                            }
                            for a in entry.get('accounts', [])
                        ],
                    }
                ))
                self.logger.find(f"Gravatar profile found with {len(entry.get('accounts', []))} linked accounts")
        
        except Exception as e:
            self.logger.debug(f"Gravatar check failed: {e}")
        
        return findings
    
    def _md5_hash(self, text: str) -> str:
        """Generate MD5 hash"""
        import hashlib
        return hashlib.md5(text.lower().encode()).hexdigest()
