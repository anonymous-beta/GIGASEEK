"""
GIGASEEK Phone Module
Phone number OSINT — validation, carrier lookup, social correlation
"""

import asyncio
import re
from typing import List, Dict, Optional, Any
from dataclasses import dataclass, field

import phonenumbers
from phonenumbers import carrier, geocoder, timezone

from .base import BaseModule
from ..core.database import Finding
from ..utils.validators import validate_phone


@dataclass
class PhoneInfo:
    """Phone information structure"""
    raw: str
    e164: str
    international: str
    national: str
    country_code: int
    region_code: str
    carrier: str
    location: str
    timezones: List[str]
    number_type: str
    is_valid: bool
    is_possible: bool


class PhoneModule(BaseModule):
    """
    Phone number OSINT module
    """
    
    @property
    def name(self) -> str:
        return "phone"
    
    @property
    def description(self) -> str:
        return "Phone number validation, carrier lookup, and social correlation"
    
    def validate_target(self, target: str) -> bool:
        is_valid, _, _ = validate_phone(target)
        return is_valid
    
    async def scan(self, target: str, deep: bool = False) -> List[Finding]:
        """Main phone scan"""
        self.logger.info(f"Starting phone scan: {target}")
        
        is_valid, error, info = validate_phone(target)
        if not is_valid:
            self.logger.warning(f"Invalid phone: {target} — {error}")
            return []
        
        findings = []
        
        # Create phone info
        phone_info = PhoneInfo(
            raw=target,
            e164=info["e164"],
            international=info["international"],
            national=info["national"],
            country_code=info["country_code"],
            region_code=info["region_code"],
            carrier="",
            location="",
            timezones=[],
            number_type=info["number_type"],
            is_valid=True,
            is_possible=info["is_possible"],
        )
        
        # Get carrier and location info
        try:
            parsed = phonenumbers.parse(target, info["region_code"])
            phone_info.carrier = carrier.name_for_number(parsed, "en")
            phone_info.location = geocoder.description_for_number(parsed, "en")
            phone_info.timezones = list(timezone.time_zones_for_number(parsed))
        except:
            pass
        
        # Basic finding
        findings.append(Finding(
            target_id=0,
            source="phone_validation",
            url="",
            data_type="phone_info",
            data_value=phone_info.e164,
            confidence=95,
            raw_data={
                "raw": phone_info.raw,
                "e164": phone_info.e164,
                "international": phone_info.international,
                "national": phone_info.national,
                "country_code": phone_info.country_code,
                "region_code": phone_info.region_code,
                "carrier": phone_info.carrier,
                "location": phone_info.location,
                "timezones": phone_info.timezones,
                "number_type": phone_info.number_type,
            }
        ))
        
        self.logger.info(f"Phone validated: {phone_info.e164} ({phone_info.carrier}, {phone_info.location})")
        
        # Social media correlation
        social_findings = await self._check_social_accounts(phone_info)
        findings.extend(social_findings)
        
        # Deep checks
        if deep:
            deep_findings = await self._deep_scan(phone_info)
            findings.extend(deep_findings)
        
        self.logger.success(f"Phone scan complete: {len(findings)} findings")
        return findings
    
    async def _check_social_accounts(self, phone_info: PhoneInfo) -> List[Finding]:
        """Check for social accounts with this phone"""
        findings = []
        
        # WhatsApp check (via wa.me link pattern)
        try:
            wa_url = f"https://wa.me/{phone_info.country_code}{phone_info.national_number}"
            response = await self.crawler.session.head(wa_url, timeout=10, allow_redirects=False)
            if response.status in [200, 302]:
                findings.append(Finding(
                    target_id=0,
                    source="whatsapp",
                    url=wa_url,
                    data_type="phone_whatsapp",
                    data_value=phone_info.e164,
                    confidence=75,
                    raw_data={"possible_whatsapp": True, "url": wa_url}
                ))
                self.logger.find(f"Possible WhatsApp: {wa_url}")
        except:
            pass
        
        # Telegram check
        try:
            tg_url = f"https://t.me/+{phone_info.country_code}{phone_info.national_number}"
            response = await self.crawler.session.get(tg_url, timeout=10)
            if response.status == 200:
                # Check if user exists (basic content check)
                if 'tgme_page_title' in response.text:
                    findings.append(Finding(
                        target_id=0,
                        source="telegram",
                        url=tg_url,
                        data_type="phone_telegram",
                        data_value=phone_info.e164,
                        confidence=70,
                        raw_data={"possible_telegram": True}
                    ))
                    self.logger.find(f"Possible Telegram account found")
        except:
            pass
        
        return findings
    
    async def _deep_scan(self, phone_info: PhoneInfo) -> List[Finding]:
        """Deep phone scan"""
        findings = []
        
        # Search for phone number in various formats
        search_formats = [
            phone_info.e164,
            phone_info.international,
            phone_info.national,
            phone_info.e164.replace('+', ''),
            f"{phone_info.country_code}{phone_info.national_number}",
        ]
        
        # Search engines (basic approach)
        for fmt in search_formats[:3]:
            try:
                # DuckDuckGo instant answer
                ddg_url = f"https://api.duckduckgo.com/?q={fmt}&format=json"
                response = await self.crawler.session.get(ddg_url, timeout=10)
                
                if response.status == 200:
                    import orjson
                    data = orjson.loads(response.text)
                    
                    if data.get('AbstractText') or data.get('Heading'):
                        findings.append(Finding(
                            target_id=0,
                            source="duckduckgo",
                            url=data.get('AbstractURL', ''),
                            data_type="phone_search_result",
                            data_value=fmt,
                            confidence=50,
                            raw_data={
                                "heading": data.get('Heading'),
                                "abstract": data.get('AbstractText'),
                                "source_url": data.get('AbstractURL'),
                            }
                        ))
            except:
                pass
        
        return findings
