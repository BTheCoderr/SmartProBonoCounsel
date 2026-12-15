# Modified from CaseCite by SmartProBono Counsel.
# Upstream copyright 2026 Thomas Unise. See LICENSE and NOTICE.md.
"""
SQLAlchemy ORM Models — backwards-compatibility re-exports.

Models are split by domain into separate files within this package.
This file re-exports everything so existing imports continue to work.
"""

from app.models.audit import AuditLog  # noqa: F401
from app.models.auth import User  # noqa: F401
from app.models.base import Base  # noqa: F401
from app.models.chat_sessions import ChatMessageDB, ChatSessionDB  # noqa: F401
from app.models.clause_intel import (  # noqa: F401
    ClauseCanonical,
    ClauseDeviationFinding,
    ClauseJurisdictionRule,
    ClauseTagFinding,
    ContractAnalysisRun,
    ContractTypeRequirement,
)
from app.models.contract_analysis import (  # noqa: F401
    ContractDeadline,
    ContractDefinedTerm,
    ContractObligation,
    ContractParty,
)
from app.models.deep_research import DeepResearchRun  # noqa: F401
from app.models.enums import (  # noqa: F401
    DocumentStatus,
    UserRole,
)
from app.models.legal_sources import LegalSource, LegalSourceSection  # noqa: F401
from app.models.matters import Matter, MatterMember  # noqa: F401
from app.models.patent import (  # noqa: F401
    ClaimElement,
    InventionDisclosure,
    PatentWorkspace,
)
from app.models.registry import (  # noqa: F401
    DocumentFolderRow,
    DocumentRegistryRow,
    SharedVersion,
)
from app.models.review_tables import (  # noqa: F401
    ReviewCell,
    ReviewRun,
    ReviewSchema,
    ReviewTable,
)
from app.models.tracking import (  # noqa: F401
    BrandingConfigDB,
    InstanceSecretDB,
    WorkspaceSessionDB,
)
from app.models.transfer_journal import DocumentTransfer  # noqa: F401
from app.models.usage import UsageEvent  # noqa: F401
from app.models.workflows import (  # noqa: F401
    Workflow,
    WorkflowRun,
    WorkflowStepRun,
    WorkflowVersion,
)
