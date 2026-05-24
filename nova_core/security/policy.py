"""Security policy data structures for permission decisions."""

from pydantic import BaseModel

from nova_core.security.risk import RiskLevel


class SecurityPolicy(BaseModel):
    local_only: bool = True
    require_confirmation_for_high_risk: bool = True

    def requires_confirmation(self, risk_level: RiskLevel) -> bool:
        return self.require_confirmation_for_high_risk and risk_level in {
            RiskLevel.HIGH,
            RiskLevel.CRITICAL,
        }
