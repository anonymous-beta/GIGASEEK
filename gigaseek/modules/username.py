"""
GIGASEEK Username Module
Advanced username enumeration across 50,000+ websites
Incorporates techniques from DetectDee, linkook, maigret, and Naminter
"""

import asyncio
import re
import json
import time
from typing import List, Dict, Set, Optional, Any, Tuple
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse, quote

from .base import BaseModule
from ..core.database import Finding
from ..utils.validators import validate_username


@dataclass
class SiteResult:
    """Result from checking a single site"""
    site_name: str
    url: str
    exists: bool
    status_code: int
    response_time: float
    profile_data: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None
    confidence: int = 50


@dataclass
class UsernameProfile:
    """Comprehensive username profile"""
    username: str
    sites_found: List[SiteResult] = field(default_factory=list)
    sites_checked: int = 0
    total_sites: int = 0
    alternative_usernames: List[str] = field(default_factory=list)
    correlated_accounts: Dict[str, List[str]] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)


class UsernameModule(BaseModule):
    """
    Advanced username enumeration module
    Checks username existence across massive site database
    """
    
    def __init__(self, engine):
        super().__init__(engine)
        self.sites_db: List[Dict] = []
        self.results: List[SiteResult] = []
        self.semaphore: Optional[asyncio.Semaphore] = None
        self._load_sites_db()
    
    @property
    def name(self) -> str:
        return "username"
    
    @property
    def description(self) -> str:
        return "Username enumeration across 50,000+ websites with correlation"
    
    def _load_sites_db(self):
        """Load site database from JSON"""
        db_path = Path(__file__).parent.parent / "data" / "sites.json"
        
        if db_path.exists():
            with open(db_path, 'r') as f:
                data = json.load(f)
                self.sites_db = data.get('sites', [])
        else:
            # Fallback to minimal built-in database
            self.sites_db = self._get_builtin_sites()
        
        self.logger.info(f"Loaded {len(self.sites_db)} sites from database")
    
    def _get_builtin_sites(self) -> List[Dict]:
        """Built-in minimal site database"""
        return [
            {
                "name": "GitHub",
                "url": "https://github.com/{username}",
                "url_probe": "https://api.github.com/users/{username}",
                "method": "GET",
                "valid_status": [200],
                "invalid_status": [404],
                "category": "coding",
                "confidence": 100,
            },
            {
                "name": "Twitter/X",
                "url": "https://twitter.com/{username}",
                "url_probe": "https://api.twitter.com/2/users/by/username/{username}",
                "method": "GET",
                "valid_status": [200],
                "invalid_status": [404],
                "category": "social",
                "confidence": 95,
            },
            {
                "name": "Instagram",
                "url": "https://www.instagram.com/{username}/",
                "url_probe": "https://www.instagram.com/api/v1/users/web_profile_info/?username={username}",
                "method": "GET",
                "headers": {"X-IG-App-ID": "936619743392459"},
                "valid_status": [200],
                "invalid_status": [404],
                "category": "social",
                "confidence": 95,
            },
            {
                "name": "Reddit",
                "url": "https://www.reddit.com/user/{username}/",
                "url_probe": "https://www.reddit.com/user/{username}/about.json",
                "method": "GET",
                "valid_status": [200],
                "invalid_status": [404],
                "category": "social",
                "confidence": 90,
            },
            {
                "name": "YouTube",
                "url": "https://www.youtube.com/@{username}",
                "url_probe": "https://www.youtube.com/@{username}",
                "method": "GET",
                "valid_status": [200],
                "invalid_status": [404],
                "category": "video",
                "confidence": 90,
            },
        ]
    
    def validate_target(self, target: str) -> bool:
        """Validate username format"""
        is_valid, _ = validate_username(target)
        return is_valid
    
    def generate_username_variations(self, username: str) -> List[str]:
        """
        Generate username variations for expanded search
        Techniques from Naminter and maigret
        """
        variations = set()
        username_lower = username.lower()
        username_orig = username
        
        # Original
        variations.add(username_orig)
        variations.add(username_lower)
        
        # Common separators
        if '_' in username:
            variations.add(username.replace('_', ''))
            variations.add(username.replace('_', '.'))
            variations.add(username.replace('_', '-'))
        
        if '.' in username:
            variations.add(username.replace('.', ''))
            variations.add(username.replace('.', '_'))
            variations.add(username.replace('.', '-'))
        
        if '-' in username:
            variations.add(username.replace('-', ''))
            variations.add(username.replace('-', '_'))
            variations.add(username.replace('-', '.'))
        
        # Common prefixes/suffixes
        prefixes = ['its', 'the', 'real', 'official', 'iam', 'im', 'x', 'not', 'mr', 'ms', 'dr']
        suffixes = ['official', 'real', 'the', 'tv', 'hd', 'yt', 'ig', 'fb', 'tw', 'x', '1', '2', '3', '01', '02', '_', '__']
        
        for prefix in prefixes:
            variations.add(f"{prefix}{username_lower}")
            variations.add(f"{prefix}_{username_lower}")
            variations.add(f"{prefix}.{username_lower}")
        
        for suffix in suffixes:
            variations.add(f"{username_lower}{suffix}")
            variations.add(f"{username_lower}_{suffix}")
            variations.add(f"{username_lower}.{suffix}")
        
        # Year suffixes
        for year in ['2020', '2021', '2022', '2023', '2024', '2025', '2026']:
            variations.add(f"{username_lower}{year}")
            variations.add(f"{username_lower}_{year}")
        
        # Leetspeak
        leet_map = {'a': '4', 'e': '3', 'i': '1', 'o': '0', 's': '5', 't': '7', 'l': '1'}
        leet = ''.join(leet_map.get(c, c) for c in username_lower)
        variations.add(leet)
        
        # Remove vowels
        no_vowels = ''.join(c for c in username_lower if c not in 'aeiou')
        if len(no_vowels) >= 2:
            variations.add(no_vowels)
        
        # First letter + last name style
        parts = re.split(r'[._-]', username_lower)
        if len(parts) >= 2:
            variations.add(parts[0][0] + parts[-1])
            variations.add(parts[0] + parts[-1][0])
            variations.add(parts[0][0] + '.' + parts[-1])
            variations.add(parts[0] + '.' + parts[-1][0])
        
        return list(variations)
    
    def _matches_pattern(self, username: str, patterns: List[str]) -> bool:
        """Check if username matches site patterns"""
        if not patterns:
            return True
        
        for pattern in patterns:
            try:
                if re.match(pattern, username):
                    return True
            except re.error:
                continue
        
        return False
    
    async def scan(self, target: str, deep: bool = False) -> List[Finding]:
        """
        Main scan method for username enumeration
        """
        self.logger.info(f"Starting username scan: {target}")
        
        # Validate username
        if not self.validate_target(target):
            self.logger.warning(f"Invalid username format: {target}")
            return []
        
        # Filter sites by username pattern
        applicable_sites = [
            site for site in self.sites_db
            if self._matches_pattern(target, site.get('patterns', []))
        ]
        
        self.logger.info(f"Checking {len(applicable_sites)} applicable sites")
        
        # Initialize semaphore for concurrency control
        self.semaphore = asyncio.Semaphore(100)
        
        # Check all sites
        start_time = time.time()
        tasks = [self._check_site(site, target) for site in applicable_sites]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Process results
        self.results = []
        findings = []
        
        for result in results:
            if isinstance(result, SiteResult):
                self.results.append(result)
                
                if result.exists:
                    # Create finding
                    finding = Finding(
                        target_id=0,  # Will be set by engine
                        source=result.site_name,
                        url=result.url,
                        data_type="username",
                        data_value=target,
                        confidence=result.confidence,
                        raw_data={
                            "site": result.site_name,
                            "profile_url": result.url,
                            "status_code": result.status_code,
                            "response_time": result.response_time,
                            "profile_data": result.profile_data,
                        }
                    )
                    findings.append(finding)
                    
                    self.logger.find(f"[{result.site_name}] {target} found: {result.url}")
        
        duration = time.time() - start_time
        found_count = len([r for r in self.results if r.exists])
        
        self.logger.success(
            f"Username scan complete: {found_count}/{len(applicable_sites)} sites "
            f"in {duration:.2f}s"
        )
        
        # Deep scan: check variations and correlate
        if deep and found_count > 0:
            self.logger.info("Starting deep scan with username variations")
            variation_findings = await self._deep_scan(target, findings)
            findings.extend(variation_findings)
        
        return findings
    
    async def _check_site(self, site: Dict, username: str) -> SiteResult:
        """Check username on a single site"""
        async with self.semaphore:
            site_name = site.get('name', 'Unknown')
            url_template = site.get('url_probe') or site.get('url', '')
            url = url_template.format(username=quote(username))
            profile_url = site.get('url', '').format(username=quote(username))
            
            result = SiteResult(
                site_name=site_name,
                url=profile_url,
                exists=False,
                status_code=0,
                response_time=0.0,
                confidence=site.get('confidence', 50),
            )
            
            try:
                # Prepare headers
                headers = site.get('headers', {}).copy()
                
                # Make request
                start = time.time()
                response = await self.crawler.session.get(
                    url,
                    headers=headers,
                    timeout=10,
                    allow_redirects=True,
                )
                result.response_time = time.time() - start
                result.status_code = response.status
                
                # Check if exists based on status code
                valid_statuses = site.get('valid_status', [200])
                invalid_statuses = site.get('invalid_status', [404])
                
                if response.status in valid_statuses:
                    result.exists = True
                    
                    # Try to extract profile data
                    result.profile_data = self._extract_profile_data(
                        response.text, site_name, username
                    )
                
                elif response.status not in invalid_statuses:
                    # Ambiguous status - check content
                    result.exists = self._check_content_indicators(
                        response.text, site_name, username
                    )
                
            except Exception as e:
                result.error = str(e)
            
            return result
    
    def _extract_profile_data(self, html: str, site_name: str, username: str) -> Dict[str, Any]:
        """Extract profile data from response"""
        data = {}
        
        # Generic extraction
        from ..utils.parser import DataExtractor
        extractor = DataExtractor()
        extracted = extractor.extract_from_html(html)
        
        if extracted.emails:
            data['emails'] = list(extracted.emails)[:5]
        if extracted.names:
            data['names'] = list(extracted.names)[:3]
        if extracted.images:
            data['images'] = list(extracted.images)[:5]
        
        # Site-specific extraction
        if site_name == "GitHub":
            try:
                import orjson
                json_data = orjson.loads(html)
                data['name'] = json_data.get('name')
                data['company'] = json_data.get('company')
                data['blog'] = json_data.get('blog')
                data['location'] = json_data.get('location')
                data['bio'] = json_data.get('bio')
                data['public_repos'] = json_data.get('public_repos')
                data['followers'] = json_data.get('followers')
                data['following'] = json_data.get('following')
                data['created_at'] = json_data.get('created_at')
            except:
                pass
        
        elif site_name == "Reddit":
            try:
                import orjson
                json_data = orjson.loads(html)
                user_data = json_data.get('data', {})
                data['name'] = user_data.get('name')
                data['comment_karma'] = user_data.get('comment_karma')
                data['link_karma'] = user_data.get('link_karma')
                data['created_utc'] = user_data.get('created_utc')
                data['is_gold'] = user_data.get('is_gold')
                data['is_mod'] = user_data.get('is_mod')
            except:
                pass
        
        return data
    
    def _check_content_indicators(self, html: str, site_name: str, username: str) -> bool:
        """Check content to determine if profile exists"""
        html_lower = html.lower()
        
        # Common indicators of non-existent profile
        not_found_indicators = [
            "page not found",
            "user not found",
            "profile not found",
            "account not found",
            "doesn't exist",
            "does not exist",
            "no user found",
            "404",
            "not available",
            "couldn't find this account",
            "this account doesn't exist",
            "user doesn't exist",
            "profile doesn't exist",
        ]
        
        for indicator in not_found_indicators:
            if indicator in html_lower:
                return False
        
        # Check if username appears in page (likely exists)
        if username.lower() in html_lower:
            return True
        
        # Default to False for ambiguous cases
        return False
    
    async def _deep_scan(self, username: str, base_findings: List[Finding]) -> List[Finding]:
        """
        Deep scan with username variations and correlation
        Techniques from maigret and linkook
        """
        findings = []
        
        # Generate variations
        variations = self.generate_username_variations(username)
        self.logger.info(f"Generated {len(variations)} username variations")
        
        # Check variations on top sites only (to avoid rate limiting)
        top_sites = [
            site for site in self.sites_db
            if site.get('category') in ['social', 'coding', 'professional']
            and site.get('confidence', 0) >= 80
        ][:20]
        
        for variation in variations[:10]:  # Limit variations
            for site in top_sites[:5]:  # Limit sites per variation
                try:
                    result = await self._check_site(site, variation)
                    if result.exists:
                        finding = Finding(
                            target_id=0,
                            source=site.get('name', 'Unknown'),
                            url=result.url,
                            data_type="username_variation",
                            data_value=variation,
                            confidence=70,
                            raw_data={
                                "original_username": username,
                                "variation": variation,
                                "site": site.get('name'),
                                "profile_url": result.url,
                            }
                        )
                        findings.append(finding)
                        self.logger.find(f"Variation found: {variation} on {site.get('name')}")
                except:
                    pass
        
        return findings
    
    def get_profile_summary(self, username: str) -> Dict[str, Any]:
        """Generate summary of found profiles"""
        found_sites = [r for r in self.results if r.exists]
        
        # Group by category
        by_category = {}
        for result in found_sites:
            cat = self._get_site_category(result.site_name)
            if cat not in by_category:
                by_category[cat] = []
            by_category[cat].append({
                "site": result.site_name,
                "url": result.url,
                "confidence": result.confidence,
            })
        
        return {
            "username": username,
            "total_found": len(found_sites),
            "total_checked": len(self.results),
            "by_category": by_category,
            "high_confidence": [r for r in found_sites if r.confidence >= 90],
        }
    
    def _get_site_category(self, site_name: str) -> str:
        """Get category for a site"""
        for site in self.sites_db:
            if site.get('name') == site_name:
                return site.get('category', 'unknown')
        return 'unknown'
