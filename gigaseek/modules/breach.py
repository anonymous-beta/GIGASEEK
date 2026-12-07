"""
GIGASEEK Breach Module
Data breach correlation — check emails, usernames, phones against breach databases
"""

import asyncio
import re
import hashlib
from typing import List, Dict, Optional, Any
from dataclasses import dataclass, field
from urllib.parse import quote

from .base import BaseModule
from ..core.database import Finding


@dataclass
class BreachInfo:
    """Breach information"""
    name: str
    date: Optional[str] = None
    description: Optional[str] = None
    data_classes: List[str] = field(default_factory=list)
    compromised_accounts: Optional[int] = None
    verified: bool = False
    sensitive: bool = False
    retired: bool = False
    spam_list: bool = False


class BreachModule(BaseModule):
    """
    Data breach correlation module
    """
    
    @property
    def name(self) -> str:
        return "breach"
    
    @property
    def description(self) -> str:
        return "Data breach correlation — check targets against breach databases"
    
    async def scan(self, target: str, deep: bool = False) -> List[Finding]:
        """Main breach scan"""
        self.logger.info(f"Starting breach scan: {target}")
        
        findings = []
        
        # Determine target type
        if '@' in target:
            # Email
            findings.extend(await self._check_email_breaches(target))
        elif target.isdigit() or target.startswith('+'):
            # Phone
            findings.extend(await self._check_phone_breaches(target))
        else:
            # Username
            findings.extend(await self._check_username_breaches(target))
        
        # Deep scan for additional sources
        if deep:
            findings.extend(await self._deep_breach_scan(target))
        
        self.logger.success(f"Breach scan complete: {len(findings)} findings")
        return findings
    
    async def _check_email_breaches(self, email: str) -> List[Finding]:
        """Check email against breach databases"""
        findings = []
        
        # Have I Been Pwned
        try:
            hibp_url = f"https://haveibeenpwned.com/api/v3/breachedaccount/{quote(email)}"
            response = await self.crawler.session.get(
                hibp_url,
                headers={
                    "User-Agent": "GIGASEEK/1.0",
                    "hibp-api-key": "",  # Requires API key for full access
                },
                timeout=10,
            )
            
            if response.status == 200:
                import orjson
                breaches = orjson.loads(response.text)
                
                for breach_data in breaches:
                    breach = BreachInfo(
                        name=breach_data.get('Name', 'Unknown'),
                        date=breach_data.get('BreachDate'),
                        description=breach_data.get('Description'),
                        data_classes=breach_data.get('DataClasses', []),
                        compromised_accounts=breach_data.get('PwnCount'),
                        verified=breach_data.get('IsVerified', False),
                        sensitive=breach_data.get('IsSensitive', False),
                        retired=breach_data.get('IsRetired', False),
                        spam_list=breach_data.get('IsSpamList', False),
                    )
                    
                    findings.append(Finding(
                        target_id=0,
                        source="haveibeenpwned",
                        url=f"https://haveibeenpwned.com/PwnedWebsites#{breach.name}",
                        data_type="breach_email",
                        data_value=email,
                        confidence=95 if breach.verified else 75,
                        raw_data={
                            "breach_name": breach.name,
                            "breach_date": breach.date,
                            "description": breach.description,
                            "data_classes": breach.data_classes,
                            "compromised_accounts": breach.compromised_accounts,
                            "verified": breach.verified,
                            "sensitive": breach.sensitive,
                        }
                    ))
                    
                    self.logger.find(f"Breach: {breach.name} ({breach.date}) — {breach.compromised_accounts:,} accounts")
        
        except Exception as e:
            self.logger.debug(f"HIBP check failed: {e}")
        
        # Firefox Monitor (haveibeenpwned alternative)
        try:
            # Firefox Monitor uses HIBP data, skip if HIBP worked
            pass
        except:
            pass
        
        return findings
    
    async def _check_username_breaches(self, username: str) -> List[Finding]:
        """Check username in breach data"""
        findings = []
        
        # Dehashed (requires API key for full results)
        try:
            dehashed_url = f"https://www.dehashed.com/search?query={quote(username)}"
            response = await self.crawler.session.get(dehashed_url, timeout=10)
            
            if response.status == 200:
                # Check if results exist (basic check)
                if 'results' in response.text.lower() or 'found' in response.text.lower():
                    findings.append(Finding(
                        target_id=0,
                        source="dehashed",
                        url=dehashed_url,
                        data_type="breach_username_possible",
                        data_value=username,
                        confidence=60,
                        raw_data={"note": "Possible data found, manual verification required"}
                    ))
                    self.logger.find(f"Possible breach data for username: {username}")
        
        except Exception as e:
            self.logger.debug(f"Dehashed check failed: {e}")
        
        return findings
    
    async def _check_phone_breaches(self, phone: str) -> List[Finding]:
        """Check phone in breach data"""
        findings = []
        
        # Phone breaches are less common but check general databases
        # This is a placeholder for phone-specific breach sources
        
        return findings
    
    async def _deep_breach_scan(self, target: str) -> List[Finding]:
        """Deep breach scan across multiple sources"""
        findings = []
        
        # IntelX
        try:
            intelx_url = f"https://intelx.io/?s={quote(target)}"
            response = await self.crawler.session.get(intelx_url, timeout=10)
            
            if response.status == 200:
                # Check for results indicator
                if 'records' in response.text.lower() or 'results' in response.text.lower():
                    findings.append(Finding(
                        target_id=0,
                        source="intelx",
                        url=intelx_url,
                        data_type="breach_intelx_possible",
                        data_value=target,
                        confidence=55,
                        raw_data={"note": "Possible data in IntelX, manual check recommended"}
                    ))
        
        except Exception as e:
            self.logger.debug(f"IntelX check failed: {e}")
        
        # LeakCheck
        try:
            leakcheck_url = f"https://leakcheck.io/search/{quote(target)}"
            response = await self.crawler.session.get(leakcheck_url, timeout=10)
            
            if response.status == 200:
                findings.append(Finding(
                    target_id=0,
                    source="leakcheck",
                    url=leakcheck_url,
                    data_type="breach_leakcheck",
                    data_value=target,
                    confidence=50,
                    raw_data={"note": "Check LeakCheck for detailed results"}
                ))
        
        except Exception as e:
            self.logger.debug(f"LeakCheck failed: {e}")
        
        return findings
    
    async def check_password_strength(self, password: str) -> Dict[str, Any]:
        """Check if password appears in breach data (k-anonymity)"""
        # This uses HIBP's Pwned Passwords API with k-anonymity
        try:
            # Hash the password
            sha1_hash = hashlib.sha1(password.encode()).hexdigest().upper()
            prefix = sha1_hash[:5]
            suffix = sha1_hash[5:]
            
            # Query HIBP Pwned Passwords
            url = f"https://api.pwnedpasswords.com/range/{prefix}"
            response = await self.crawler.session.get(
                url,
                headers={"User-Agent": "GIGASEEK/1.0"},
                timeout=10,
            )
            
            if response.status == 200:
                # Check if suffix appears in response
                for line in response.text.split('\n'):
                    if ':' in line:
                        hash_suffix, count = line.split(':', 1)
                        if hash_suffix.strip() == suffix:
                            return {
                                "pwned": True,
                                "count": int(count.strip()),
                                "message": f"Password found {count.strip()} times in breach data",
                            }
                
                return {
                    "pwned": False,
                    "count": 0,
                    "message": "Password not found in breach data",
                }
        
        except Exception as e:
            return {
                "pwned": None,
                "error": str(e),
            }
        
        return {"pwned": None, "error": "Unknown error"}
