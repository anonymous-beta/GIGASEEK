"""
Base module class for GIGASEEK OSINT modules
"""

from abc import ABC, abstractmethod
from typing import List, Optional, Any
from ..core.database import Finding


class BaseModule(ABC):
    """Base class for all GIGASEEK modules"""
    
    def __init__(self, engine):
        self.engine = engine
        self.logger = engine.logger
        self.config = engine.config
        self.db = engine.db
        self.crawler = engine.crawler
        self.resolver = engine.resolver
    
    @property
    @abstractmethod
    def name(self) -> str:
        """Module name"""
        pass
    
    @property
    @abstractmethod
    def description(self) -> str:
        """Module description"""
        pass
    
    @abstractmethod
    async def scan(self, target: str, deep: bool = False) -> List[Finding]:
        """
        Run module scan against target
        Returns list of findings
        """
        pass
    
    def validate_target(self, target: str) -> bool:
        """Validate if target is suitable for this module"""
        return True
    
    async def enrich_finding(self, finding: Finding) -> Finding:
        """Enrich a finding with additional data"""
        return finding
