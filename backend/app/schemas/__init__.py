# app/schema/__init__.py

from .document import BinaryMetadata as BinaryMetadata
from .document import CustomMetadata as CustomMetadata
from .document import DateSensitiveMetadata as DateSensitiveMetadata
from .document import FixedValidityMetadata as FixedValidityMetadata
from .document import ProcessMetadata as ProcessMetadata
from .document import ProcessStep as ProcessStep
from .document import SharedMetadata as SharedMetadata
from .onboarding import (
    ChildSchema as ChildSchema,
)
from .onboarding import (
    MovingSituation as MovingSituation,
)
from .onboarding import (
    OnboardingRequest as OnboardingRequest,
)
from .onboarding import (
    OnboardingResponse as OnboardingResponse,
)
from .onboarding import (
    OnboardingStepRequest as OnboardingStepRequest,
)
from .onboarding import (
    PartnerSchema as PartnerSchema,
)
from .onboarding import (
    VisaType as VisaType,
)
