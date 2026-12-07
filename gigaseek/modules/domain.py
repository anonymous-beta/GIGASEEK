"""
GIGASEEK Domain Module
Domain infrastructure analysis — DNS, subdomains, certificates, tech stack
"""

import asyncio
import re
import ssl
import socket
import json
from typing import List, Dict, Optional, Any, Set
from dataclasses import dataclass, field
from datetime import datetime
from urllib.parse import urlparse

from .base import BaseModule
from ..core.database import Finding
from ..utils.validators import validate_domain


@dataclass
class DomainInfo:
    """Comprehensive domain information"""
    domain: str
    ips: List[str] = field(default_factory=list)
    subdomains: List[str] = field(default_factory=list)
    mx_records: List[str] = field(default_factory=list)
    ns_records: List[str] = field(default_factory=list)
    txt_records: List[str] = field(default_factory=list)
    whois_data: Dict[str, Any] = field(default_factory=dict)
    ssl_cert: Dict[str, Any] = field(default_factory=dict)
    tech_stack: List[str] = field(default_factory=list)
    dnssec: bool = False
    email_security: Dict[str, Any] = field(default_factory=dict)


class DomainModule(BaseModule):
    """
    Domain infrastructure OSINT module
    """
    
    @property
    def name(self) -> str:
        return "domain"
    
    @property
    def description(self) -> str:
        return "Domain infrastructure analysis — DNS, subdomains, SSL, tech stack"
    
    def validate_target(self, target: str) -> bool:
        is_valid, _ = validate_domain(target)
        return is_valid
    
    async def scan(self, target: str, deep: bool = False) -> List[Finding]:
        """Main domain scan"""
        self.logger.info(f"Starting domain scan: {target}")
        
        # Clean domain
        domain = re.sub(r'^https?://', '', target)
        domain = re.sub(r'^www\.', '', domain)
        domain = domain.split('/')[0]
        
        if not self.validate_target(domain):
            self.logger.warning(f"Invalid domain: {domain}")
            return []
        
        findings = []
        info = DomainInfo(domain=domain)
        
        # DNS resolution
        dns_findings = await self._analyze_dns(domain, info)
        findings.extend(dns_findings)
        
        # Subdomain enumeration
        sub_findings = await self._enumerate_subdomains(domain, info)
        findings.extend(sub_findings)
        
        # SSL certificate
        ssl_findings = await self._analyze_ssl(domain, info)
        findings.extend(ssl_findings)
        
        # WHOIS
        whois_findings = await self._analyze_whois(domain, info)
        findings.extend(whois_findings)
        
        # Tech stack detection
        tech_findings = await self._detect_tech_stack(domain, info)
        findings.extend(tech_findings)
        
        # Email security (SPF, DKIM, DMARC)
        email_sec_findings = await self._check_email_security(domain, info)
        findings.extend(email_sec_findings)
        
        # Deep scan
        if deep:
            deep_findings = await self._deep_scan(domain, info)
            findings.extend(deep_findings)
        
        self.logger.success(f"Domain scan complete: {len(findings)} findings")
        return findings
    
    async def _analyze_dns(self, domain: str, info: DomainInfo) -> List[Finding]:
        """Analyze DNS records"""
        findings = []
        
        try:
            # Get comprehensive domain info from resolver
            domain_info = await self.resolver.get_domain_info(domain)
            
            info.ips = list(domain_info.ips)
            info.mx_records = domain_info.mx_records
            info.ns_records = domain_info.ns_records
            info.txt_records = domain_info.txt_records
            
            # Create findings
            if info.ips:
                findings.append(Finding(
                    target_id=0,
                    source="dns",
                    url="",
                    data_type="domain_ips",
                    data_value=domain,
                    confidence=100,
                    raw_data={"ips": info.ips}
                ))
                self.logger.info(f"IPs found: {', '.join(info.ips)}")
            
            if info.mx_records:
                findings.append(Finding(
                    target_id=0,
                    source="dns_mx",
                    url="",
                    data_type="domain_mx",
                    data_value=domain,
                    confidence=100,
                    raw_data={"mx_records": info.mx_records}
                ))
                
                # Extract email providers from MX
                for mx in info.mx_records:
                    if 'google' in mx.lower():
                        findings.append(Finding(
                            target_id=0,
                            source="dns_mx_analysis",
                            url="",
                            data_type="domain_email_provider",
                            data_value=domain,
                            confidence=90,
                            raw_data={"provider": "Google Workspace", "mx": mx}
                        ))
                    elif 'outlook' in mx.lower() or 'microsoft' in mx.lower():
                        findings.append(Finding(
                            target_id=0,
                            source="dns_mx_analysis",
                            url="",
                            data_type="domain_email_provider",
                            data_value=domain,
                            confidence=90,
                            raw_data={"provider": "Microsoft 365", "mx": mx}
                        ))
            
            if info.ns_records:
                findings.append(Finding(
                    target_id=0,
                    source="dns_ns",
                    url="",
                    data_type="domain_ns",
                    data_value=domain,
                    confidence=100,
                    raw_data={"ns_records": info.ns_records}
                ))
                
                # Identify DNS provider
                ns_str = ' '.join(info.ns_records).lower()
                dns_providers = {
                    'cloudflare': 'Cloudflare',
                    'awsdns': 'Amazon Route 53',
                    'googledomains': 'Google Domains',
                    'namecheap': 'Namecheap',
                    'godaddy': 'GoDaddy',
                    'azure-dns': 'Azure DNS',
                    'dnsmadeeasy': 'DNS Made Easy',
                    'digitalocean': 'DigitalOcean',
                }
                
                for key, provider in dns_providers.items():
                    if key in ns_str:
                        findings.append(Finding(
                            target_id=0,
                            source="dns_ns_analysis",
                            url="",
                            data_type="domain_dns_provider",
                            data_value=domain,
                            confidence=85,
                            raw_data={"provider": provider}
                        ))
                        break
        
        except Exception as e:
            self.logger.error(f"DNS analysis failed: {e}")
        
        return findings
    
    async def _enumerate_subdomains(self, domain: str, info: DomainInfo) -> List[Finding]:
        """Enumerate subdomains"""
        findings = []
        
        try:
            subdomains = await self.resolver.enumerate_subdomains(domain)
            info.subdomains = list(subdomains)
            
            if subdomains:
                findings.append(Finding(
                    target_id=0,
                    source="subdomain_enum",
                    url="",
                    data_type="domain_subdomains",
                    data_value=domain,
                    confidence=95,
                    raw_data={"subdomains": sorted(subdomains), "count": len(subdomains)}
                ))
                self.logger.find(f"Found {len(subdomains)} subdomains")
                
                # Check for interesting subdomains
                interesting = [
                    'admin', 'dashboard', 'panel', 'internal', 'dev', 'staging',
                    'api', 'vpn', 'mail', 'webmail', 'remote', 'git', 'jenkins',
                ]
                
                for sub in subdomains:
                    for keyword in interesting:
                        if keyword in sub.lower():
                            findings.append(Finding(
                                target_id=0,
                                source="subdomain_enum_interesting",
                                url=f"https://{sub}",
                                data_type="domain_subdomain_interesting",
                                data_value=sub,
                                confidence=80,
                                raw_data={"subdomain": sub, "keyword": keyword}
                            ))
                            self.logger.find(f"Interesting subdomain: {sub}")
                            break
        
        except Exception as e:
            self.logger.error(f"Subdomain enumeration failed: {e}")
        
        return findings
    
    async def _analyze_ssl(self, domain: str, info: DomainInfo) -> List[Finding]:
        """Analyze SSL certificate"""
        findings = []
        
        try:
            # Get SSL certificate info
            context = ssl.create_default_context()
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE
            
            with socket.create_connection((domain, 443), timeout=10) as sock:
                with context.wrap_socket(sock, server_hostname=domain) as ssock:
                    cert = ssock.getpeercert(binary_form=True)
                    
                    # Parse certificate
                    from cryptography import x509
                    from cryptography.hazmat.backends import default_backend
                    
                    x509_cert = x509.load_der_x509_certificate(cert, default_backend())
                    
                    # Extract info
                    subject = x509_cert.subject.rfc4514_string()
                    issuer = x509_cert.issuer.rfc4514_string()
                    not_before = x509_cert.not_valid_before
                    not_after = x509_cert.not_valid_after
                    
                    # Get SANs (Subject Alternative Names)
                    sans = []
                    try:
                        ext = x509_cert.extensions.get_extension_for_class(x509.SubjectAlternativeName)
                        sans = ext.value.get_values_for_type(x509.DNSName)
                    except:
                        pass
                    
                    info.ssl_cert = {
                        "subject": subject,
                        "issuer": issuer,
                        "not_before": not_before.isoformat(),
                        "not_after": not_after.isoformat(),
                        "sans": sans,
                    }
                    
                    findings.append(Finding(
                        target_id=0,
                        source="ssl_cert",
                        url=f"https://{domain}",
                        data_type="domain_ssl",
                        data_value=domain,
                        confidence=100,
                        raw_data=info.ssl_cert
                    ))
                    
                    # Check for interesting SANs
                    interesting_sans = [s for s in sans if '*' not in s and s != domain]
                    if interesting_sans:
                        findings.append(Finding(
                            target_id=0,
                            source="ssl_cert_sans",
                            url="",
                            data_type="domain_ssl_sans",
                            data_value=domain,
                            confidence=90,
                            raw_data={"sans": interesting_sans}
                        ))
                        self.logger.find(f"SSL cert reveals {len(interesting_sans)} additional domains")
        
        except Exception as e:
            self.logger.debug(f"SSL analysis failed: {e}")
        
        return findings
    
    async def _analyze_whois(self, domain: str, info: DomainInfo) -> List[Finding]:
        """Analyze WHOIS data"""
        findings = []
        
        try:
            import whois
            
            # Run in executor to avoid blocking
            loop = asyncio.get_event_loop()
            whois_data = await loop.run_in_executor(None, whois.whois, domain)
            
            if whois_data:
                info.whois_data = {
                    "registrar": whois_data.registrar,
                    "creation_date": str(whois_data.creation_date) if whois_data.creation_date else None,
                    "expiration_date": str(whois_data.expiration_date) if whois_data.expiration_date else None,
                    "updated_date": str(whois_data.updated_date) if whois_data.updated_date else None,
                    "name_servers": whois_data.name_servers,
                    "status": whois_data.status,
                    "emails": whois_data.emails if isinstance(whois_data.emails, list) else [whois_data.emails] if whois_data.emails else [],
                    "org": whois_data.org,
                    "country": whois_data.country,
                }
                
                findings.append(Finding(
                    target_id=0,
                    source="whois",
                    url=f"https://whois.domaintools.com/{domain}",
                    data_type="domain_whois",
                    data_value=domain,
                    confidence=95,
                    raw_data=info.whois_data
                ))
                
                # Extract emails from WHOIS
                if info.whois_data.get('emails'):
                    for email in info.whois_data['emails']:
                        if email and '@' in email:
                            findings.append(Finding(
                                target_id=0,
                                source="whois_email",
                                url="",
                                data_type="email_whois",
                                data_value=email,
                                confidence=85,
                                raw_data={"domain": domain, "source": "whois"}
                            ))
                            self.logger.find(f"WHOIS email: {email}")
        
        except Exception as e:
            self.logger.debug(f"WHOIS analysis failed: {e}")
        
        return findings
    
    async def _detect_tech_stack(self, domain: str, info: DomainInfo) -> List[Finding]:
        """Detect technology stack"""
        findings = []
        
        try:
            url = f"https://{domain}"
            response = await self.crawler.session.get(url, timeout=15)
            
            if response.status == 200:
                html = response.text
                headers = response.headers
                
                tech_indicators = {
                    "Cloudflare": ["cf-ray", "cloudflare", "__cf_bm", "cf-chl"],
                    "AWS": ["x-amz", "cloudfront", "aws"],
                    "Google Cloud": ["x-cloud-trace-context", "gcp"],
                    "Nginx": ["nginx"],
                    "Apache": ["apache"],
                    "IIS": ["iis", "microsoft-iis"],
                    "WordPress": ["wp-content", "wp-includes", "wordpress"],
                    "Joomla": ["joomla", "jos_"],
                    "Drupal": ["drupal", "sites/default"],
                    "React": ["react", "__react", "reactjs"],
                    "Angular": ["angular", "ng-app", "angularjs"],
                    "Vue.js": ["vue", "vuejs", "__vue__"],
                    "jQuery": ["jquery"],
                    "Bootstrap": ["bootstrap"],
                    "Tailwind CSS": ["tailwind"],
                    "PHP": ["php", "x-powered-by: php"],
                    "ASP.NET": ["asp.net", "x-powered-by: asp.net", "__viewstate"],
                    "Node.js": ["node.js", "x-powered-by: express"],
                    "Python": ["python", "django", "flask", "wsgi"],
                    "Ruby on Rails": ["rails", "ruby"],
                    "Java": ["java", "tomcat", "jetty", "spring"],
                }
                
                detected = []
                
                # Check headers
                header_str = str(headers).lower()
                for tech, indicators in tech_indicators.items():
                    for indicator in indicators:
                        if indicator.lower() in header_str:
                            detected.append(tech)
                            break
                
                # Check HTML
                html_lower = html.lower()
                for tech, indicators in tech_indicators.items():
                    if tech in detected:
                        continue
                    for indicator in indicators:
                        if indicator.lower() in html_lower:
                            detected.append(tech)
                            break
                
                info.tech_stack = detected
                
                if detected:
                    findings.append(Finding(
                        target_id=0,
                        source="tech_detection",
                        url=url,
                        data_type="domain_tech_stack",
                        data_value=domain,
                        confidence=85,
                        raw_data={"technologies": detected}
                    ))
                    self.logger.info(f"Tech stack: {', '.join(detected)}")
        
        except Exception as e:
            self.logger.debug(f"Tech stack detection failed: {e}")
        
        return findings
    
    async def _check_email_security(self, domain: str, info: DomainInfo) -> List[Finding]:
        """Check email security records"""
        findings = []
        
        try:
            # SPF
            spf_result = await self.resolver.resolve(domain, "TXT")
            spf_records = [r for r in spf_result.values if 'v=spf1' in r]
            
            if spf_records:
                info.email_security['spf'] = spf_records[0]
                findings.append(Finding(
                    target_id=0,
                    source="dns_spf",
                    url="",
                    data_type="domain_spf",
                    data_value=domain,
                    confidence=100,
                    raw_data={"spf_record": spf_records[0]}
                ))
            
            # DMARC
            dmarc_domain = f"_dmarc.{domain}"
            dmarc_result = await self.resolver.resolve(dmarc_domain, "TXT")
            dmarc_records = [r for r in dmarc_result.values if 'v=DMARC1' in r]
            
            if dmarc_records:
                info.email_security['dmarc'] = dmarc_records[0]
                findings.append(Finding(
                    target_id=0,
                    source="dns_dmarc",
                    url="",
                    data_type="domain_dmarc",
                    data_value=domain,
                    confidence=100,
                    raw_data={"dmarc_record": dmarc_records[0]}
                ))
                
                # Parse DMARC policy
                if 'p=reject' in dmarc_records[0]:
                    policy = "reject"
                elif 'p=quarantine' in dmarc_records[0]:
                    policy = "quarantine"
                elif 'p=none' in dmarc_records[0]:
                    policy = "none"
                else:
                    policy = "unknown"
                
                findings.append(Finding(
                    target_id=0,
                    source="dns_dmarc_policy",
                    url="",
                    data_type="domain_dmarc_policy",
                    data_value=domain,
                    confidence=100,
                    raw_data={"policy": policy}
                ))
            
            # DKIM (common selectors)
            common_selectors = ['default', 'google', 'selector1', 'selector2', 'mail', 'dkim']
            for selector in common_selectors:
                dkim_domain = f"{selector}._domainkey.{domain}"
                dkim_result = await self.resolver.resolve(dkim_domain, "TXT")
                dkim_records = [r for r in dkim_result.values if 'v=DKIM1' in r]
                
                if dkim_records:
                    info.email_security['dkim'] = dkim_records[0]
                    findings.append(Finding(
                        target_id=0,
                        source="dns_dkim",
                        url="",
                        data_type="domain_dkim",
                        data_value=domain,
                        confidence=95,
                        raw_data={"selector": selector, "dkim_record": dkim_records[0][:200]}
                    ))
                    break
        
        except Exception as e:
            self.logger.debug(f"Email security check failed: {e}")
        
        return findings
    
    async def _deep_scan(self, domain: str, info: DomainInfo) -> List[Finding]:
        """Deep domain scan"""
        findings = []
        
        # Certificate transparency logs
        try:
            ct_url = f"https://crt.sh/?q=%.{domain}&output=json"
            response = await self.crawler.session.get(ct_url, timeout=15)
            
            if response.status == 200:
                import orjson
                ct_data = orjson.loads(response.text)
                
                # Extract unique subdomains from CT logs
                ct_subdomains = set()
                for entry in ct_data:
                    name_value = entry.get('name_value', '')
                    for name in name_value.split('\n'):
                        name = name.strip()
                        if name and '*' not in name:
                            ct_subdomains.add(name.lower())
                
                if ct_subdomains:
                    findings.append(Finding(
                        target_id=0,
                        source="cert_transparency",
                        url=f"https://crt.sh/?q=%.{domain}",
                        data_type="domain_ct_subdomains",
                        data_value=domain,
                        confidence=90,
                        raw_data={
                            "subdomains": sorted(ct_subdomains),
                            "count": len(ct_subdomains),
                        }
                    ))
                    self.logger.find(f"Certificate transparency reveals {len(ct_subdomains)} subdomains")
        
        except Exception as e:
            self.logger.debug(f"CT log check failed: {e}")
        
        return findings
