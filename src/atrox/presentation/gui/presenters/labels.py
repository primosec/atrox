from __future__ import annotations

from atrox.domain.entities import SkipReason
from atrox.domain.value_objects import (
    AuditEventType,
    DatabaseEncryption,
    ExecutionStatus,
    FindingSeverity,
    LabPurpose,
    Language,
    MachineState,
    NetworkAttachmentKind,
    RiskLevel,
)

RISK_LABELS: dict[RiskLevel, str] = {
    RiskLevel.UNKNOWN: "Desconhecido",
    RiskLevel.LOW: "Baixo",
    RiskLevel.MEDIUM: "Médio",
    RiskLevel.HIGH: "Alto",
    RiskLevel.CRITICAL: "Crítico",
}

LANGUAGE_LABELS: dict[Language, str] = {
    Language.PYTHON: "Python",
    Language.SHELL: "Shell",
    Language.JAVASCRIPT: "JavaScript",
    Language.TYPESCRIPT: "TypeScript",
    Language.RUBY: "Ruby",
    Language.GO: "Go",
    Language.RUST: "Rust",
    Language.POWERSHELL: "PowerShell",
    Language.JAVA: "Java",
    Language.BINARY: "Binário",
    Language.DOCUMENTATION: "Documentação",
    Language.CONFIGURATION: "Configuração",
    Language.UNKNOWN: "Desconhecida",
}

STATUS_LABELS: dict[ExecutionStatus, str] = {
    ExecutionStatus.RUNNING: "Em execução",
    ExecutionStatus.SUCCEEDED: "Concluída",
    ExecutionStatus.FAILED: "Falhou",
    ExecutionStatus.CANCELLED: "Interrompida",
    ExecutionStatus.TIMED_OUT: "Tempo esgotado",
    ExecutionStatus.REJECTED: "Recusada",
}

PURPOSE_LABELS: dict[LabPurpose, str] = {
    LabPurpose.GENERAL: "Geral",
    LabPurpose.PENTEST: "Pentest",
    LabPurpose.MALWARE_ANALYSIS: "Análise de malware",
}

MACHINE_STATE_LABELS: dict[MachineState, str] = {
    MachineState.RUNNING: "Ligada",
    MachineState.PAUSED: "Pausada",
    MachineState.SHUT_OFF: "Desligada",
    MachineState.CRASHED: "Falhou",
    MachineState.UNKNOWN: "Desconhecido",
}

NETWORK_KIND_LABELS: dict[NetworkAttachmentKind, str] = {
    NetworkAttachmentKind.NONE: "Sem rede",
    NetworkAttachmentKind.ISOLATED: "Isolada",
    NetworkAttachmentKind.NAT: "NAT",
    NetworkAttachmentKind.BRIDGE: "Bridge",
    NetworkAttachmentKind.USER: "Usuário (SLIRP)",
    NetworkAttachmentKind.DIRECT: "Direta (macvtap)",
    NetworkAttachmentKind.UNKNOWN: "Desconhecido",
}

SEVERITY_LABELS: dict[FindingSeverity, str] = {
    FindingSeverity.INFO: "Informativo",
    FindingSeverity.WARNING: "Aviso",
    FindingSeverity.CRITICAL: "Crítico",
}

ENCRYPTION_LABELS: dict[DatabaseEncryption, str] = {
    DatabaseEncryption.SQLCIPHER: "SQLCipher",
    DatabaseEncryption.NONE: "Sem criptografia",
}

SKIP_REASON_LABELS: dict[SkipReason, str] = {
    SkipReason.SYMLINK: "Link simbólico",
    SkipReason.IGNORED: "Ignorado pela configuração",
    SkipReason.PERMISSION_DENIED: "Permissão negada",
    SkipReason.CYCLE: "Ciclo de diretórios",
    SkipReason.TOO_LARGE: "Arquivo grande demais para hash",
    SkipReason.NOT_REGULAR: "Não é arquivo regular",
    SkipReason.DEPTH_LIMIT: "Limite de profundidade",
    SkipReason.INVALID_MANIFEST: "Manifesto inválido",
}

AUDIT_LABELS: dict[AuditEventType, str] = {
    AuditEventType.VAULT_INITIALIZED: "Configuração inicial",
    AuditEventType.LOGIN_SUCCEEDED: "Login",
    AuditEventType.LOGIN_FAILED: "Falha de login",
    AuditEventType.ACCOUNT_LOCKED: "Acesso bloqueado",
    AuditEventType.SESSION_LOCKED: "Sessão bloqueada",
    AuditEventType.SESSION_UNLOCKED: "Sessão desbloqueada",
    AuditEventType.LOGOUT: "Sessão encerrada",
    AuditEventType.PASSWORD_CHANGED: "Senha alterada",
    AuditEventType.CONFIG_CHANGED: "Configuração alterada",
    AuditEventType.DIRECTORY_ADDED: "Diretório adicionado",
    AuditEventType.DIRECTORY_REMOVED: "Diretório removido",
    AuditEventType.SCAN_COMPLETED: "Varredura",
    AuditEventType.TOOL_REGISTERED: "Ferramenta cadastrada",
    AuditEventType.TOOL_UPDATED: "Ferramenta atualizada",
    AuditEventType.TOOL_CONTENT_CHANGED: "Conteúdo alterado",
    AuditEventType.TOOL_SCAFFOLDED: "Ferramenta gerada",
    AuditEventType.PROFILE_CHANGED: "Perfil alterado",
    AuditEventType.EXECUTION_REJECTED: "Execução recusada",
    AuditEventType.EXECUTION_STARTED: "Execução iniciada",
    AuditEventType.EXECUTION_FINISHED: "Execução finalizada",
    AuditEventType.PROCESS_INTERRUPTED: "Processo interrompido",
    AuditEventType.LAB_REGISTERED: "Laboratório cadastrado",
    AuditEventType.LAB_REMOVED: "Laboratório removido",
    AuditEventType.VM_STARTED: "VM iniciada",
    AuditEventType.VM_STOPPED: "VM desligada",
    AuditEventType.SNAPSHOT_REVERTED: "Snapshot revertido",
    AuditEventType.BACKUP_CREATED: "Backup criado",
    AuditEventType.BACKUP_RESTORED: "Backup restaurado",
    AuditEventType.REPORT_CREATED: "Relatório criado",
    AuditEventType.REPORT_EXPORTED: "Relatório exportado",
    AuditEventType.CATALOG_EXPORTED: "Catálogo exportado",
}


def yes_no(value: bool | None) -> str:
    if value is None:
        return "Não verificado"
    return "Sim" if value else "Não"
