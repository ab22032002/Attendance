from enum import Enum


class ApprovalStage(str, Enum):
    FIXED = "FIXED"
    MOD = "MOD"
    VP = "VP"
    PRINCIPAL = "PRINCIPAL"


class ApprovalStatus(str, Enum):
    NOT_STARTED = "NOT_STARTED"
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    TIMED_OUT = "TIMED_OUT"