"""
GIGASEEK Social Module
Deep social media analysis — profile extraction, post analysis, network mapping
"""

import asyncio
import re
import json
from typing import List, Dict, Optional, Any, Set
from dataclasses import dataclass, field
from urllib.parse import quote, urlparse

from .base import BaseModule
from ..core.database import Finding
from ..utils.parser import DataExtractor, ContentAnalyzer


@dataclass
class SocialProfile:
    """Social media profile data"""
    platform: str
    username: str
    url: str
    display_name: Optional[str] = None
    bio: Optional[str] = None
    location: Optional[str] = None
    website: Optional[str] = None
    followers: Optional[int] = None
    following: Optional[int] = None
    posts: Optional[int] = None
    profile_image: Optional[str] = None
    verified: Optional[bool] = None
    created_at: Optional[str] = None
    raw_data: Dict[str, Any] = field(default_factory=dict)


class SocialModule(BaseModule):
    """
    Social media OSINT module
    Deep profile analysis and correlation
    """
    
    @property
    def name(self) -> str:
        return "social"
    
    @property
    def description(self) -> str:
        return "Deep social media analysis — profiles, posts, networks"
    
    async def scan(self, target: str, deep: bool = False) -> List[Finding]:
        """Main social scan"""
        self.logger.info(f"Starting social scan: {target}")
        
        findings = []
        
        # Determine target type and scan accordingly
        if '@' in target and '.' in target:
            # Email — find social accounts
            findings.extend(await self._scan_by_email(target))
        elif target.startswith('http'):
            # URL — analyze specific profile
            findings.extend(await self._scan_by_url(target))
        else:
            # Username — search across platforms
            findings.extend(await self._scan_by_username(target, deep))
        
        self.logger.success(f"Social scan complete: {len(findings)} findings")
        return findings
    
    async def _scan_by_username(self, username: str, deep: bool) -> List[Finding]:
        """Scan by username across platforms"""
        findings = []
        
        # Platform-specific profile fetches
        platforms = [
            ("twitter", f"https://api.twitter.com/2/users/by/username/{username}"),
            ("github", f"https://api.github.com/users/{username}"),
            ("reddit", f"https://www.reddit.com/user/{username}/about.json"),
            ("medium", f"https://medium.com/@{username}"),
            ("dev.to", f"https://dev.to/api/users/by_username?url={username}"),
        ]
        
        for platform, url in platforms:
            try:
                profile = await self._fetch_profile(platform, username, url)
                if profile:
                    finding = Finding(
                        target_id=0,
                        source=platform,
                        url=profile.url,
                        data_type="social_profile",
                        data_value=f"{platform}:{username}",
                        confidence=90,
                        raw_data={
                            "platform": platform,
                            "username": username,
                            "display_name": profile.display_name,
                            "bio": profile.bio,
                            "location": profile.location,
                            "website": profile.website,
                            "followers": profile.followers,
                            "following": profile.following,
                            "profile_image": profile.profile_image,
                        }
                    )
                    findings.append(finding)
                    self.logger.find(f"[{platform}] Profile: {username}")
                    
                    # Extract additional data from bio
                    if profile.bio:
                        extractor = DataExtractor()
                        bio_data = extractor.extract_from_html(profile.bio)
                        
                        if bio_data.emails:
                            for email in bio_data.emails:
                                findings.append(Finding(
                                    target_id=0,
                                    source=f"{platform}_bio",
                                    url=profile.url,
                                    data_type="email_social_bio",
                                    data_value=email,
                                    confidence=80,
                                    raw_data={"platform": platform, "username": username}
                                ))
                                self.logger.find(f"Email in bio: {email}")
            
            except Exception as e:
                self.logger.debug(f"{platform} scan failed: {e}")
        
        return findings
    
    async def _fetch_profile(self, platform: str, username: str, url: str) -> Optional[SocialProfile]:
        """Fetch profile from platform"""
        try:
            headers = {}
            if platform == "reddit":
                headers["User-Agent"] = "GIGASEEK/1.0"
            elif platform == "github":
                headers["Accept"] = "application/vnd.github.v3+json"
            
            response = await self.crawler.session.get(url, headers=headers, timeout=10)
            
            if response.status != 200:
                return None
            
            import orjson
            data = orjson.loads(response.text)
            
            if platform == "twitter":
                user_data = data.get('data', {})
                return SocialProfile(
                    platform=platform,
                    username=username,
                    url=f"https://twitter.com/{username}",
                    display_name=user_data.get('name'),
                    bio=user_data.get('description'),
                    location=user_data.get('location'),
                    website=user_data.get('url'),
                    followers=user_data.get('public_metrics', {}).get('followers_count'),
                    following=user_data.get('public_metrics', {}).get('following_count'),
                    posts=user_data.get('public_metrics', {}).get('tweet_count'),
                    verified=user_data.get('verified'),
                    created_at=user_data.get('created_at'),
                    raw_data=data,
                )
            
            elif platform == "github":
                return SocialProfile(
                    platform=platform,
                    username=username,
                    url=data.get('html_url', f"https://github.com/{username}"),
                    display_name=data.get('name'),
                    bio=data.get('bio'),
                    location=data.get('location'),
                    website=data.get('blog'),
                    followers=data.get('followers'),
                    following=data.get('following'),
                    profile_image=data.get('avatar_url'),
                    created_at=data.get('created_at'),
                    raw_data=data,
                )
            
            elif platform == "reddit":
                user_data = data.get('data', {})
                return SocialProfile(
                    platform=platform,
                    username=username,
                    url=f"https://www.reddit.com/user/{username}",
                    display_name=user_data.get('name'),
                    bio=user_data.get('subreddit', {}).get('public_description'),
                    followers=user_data.get('total_karma'),
                    created_at=user_data.get('created_utc'),
                    raw_data=data,
                )
        
        except Exception as e:
            self.logger.debug(f"Profile fetch failed for {platform}: {e}")
        
        return None
    
    async def _scan_by_email(self, email: str) -> List[Finding]:
        """Find social accounts by email"""
        findings = []
        
        # Gravatar is the best source for email-to-social correlation
        try:
            import hashlib
            email_hash = hashlib.md5(email.lower().encode()).hexdigest()
            gravatar_url = f"https://www.gravatar.com/{email_hash}.json"
            
            response = await self.crawler.session.get(gravatar_url, timeout=10)
            
            if response.status == 200:
                import orjson
                data = orjson.loads(response.text)
                entry = data.get('entry', [{}])[0]
                
                # Extract linked accounts
                accounts = entry.get('accounts', [])
                for account in accounts:
                    findings.append(Finding(
                        target_id=0,
                        source="gravatar",
                        url=account.get('url', ''),
                        data_type="social_account_by_email",
                        data_value=f"{account.get('shortname')}:{account.get('username', '')}",
                        confidence=95,
                        raw_data={
                            "service": account.get('shortname'),
                            "url": account.get('url'),
                            "username": account.get('username'),
                            "email": email,
                        }
                    ))
                    self.logger.find(f"Social account via Gravatar: {account.get('shortname')}:{account.get('username')}")
        
        except Exception as e:
            self.logger.debug(f"Gravatar email scan failed: {e}")
        
        return findings
    
    async def _scan_by_url(self, url: str) -> List[Finding]:
        """Analyze a specific social profile URL"""
        findings = []
        
        try:
            response = await self.crawler.session.get(url, timeout=15)
            
            if response.status == 200:
                analyzer = ContentAnalyzer()
                analysis = analyzer.analyze_response(response.text, url)
                
                # Extract all data from profile page
                extracted = analysis["extracted"]
                
                # Create findings for each data type
                for email in extracted.emails:
                    findings.append(Finding(
                        target_id=0,
                        source="social_profile_page",
                        url=url,
                        data_type="email_profile_page",
                        data_value=email,
                        confidence=85,
                        raw_data={"source_url": url}
                    ))
                
                for phone in extracted.phones:
                    findings.append(Finding(
                        target_id=0,
                        source="social_profile_page",
                        url=url,
                        data_type="phone_profile_page",
                        data_value=phone,
                        confidence=80,
                        raw_data={"source_url": url}
                    ))
                
                for platform, usernames in extracted.social_links.items():
                    for username in usernames:
                        findings.append(Finding(
                            target_id=0,
                            source="social_profile_links",
                            url=url,
                            data_type="social_cross_link",
                            data_value=f"{platform}:{username}",
                            confidence=90,
                            raw_data={"source_url": url, "platform": platform}
                        ))
        
        except Exception as e:
            self.logger.debug(f"URL scan failed: {e}")
        
        return findings
