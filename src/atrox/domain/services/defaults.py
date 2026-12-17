from __future__ import annotations

from atrox.domain.entities import Category, ExecutionProfile
from atrox.domain.value_objects import IsolationLevel

UNCATEGORIZED_SLUG = "uncategorized"

DEFAULT_CATEGORIES: tuple[Category, ...] = (
    Category("exploitation", "Exploitation", "Ferramentas de exploração para ambientes autorizados"),
    Category("malware", "Malware", "Amostras e ferramentas de análise de malware"),
    Category("pentest", "Pentest", "Auditoria e testes de intrusão autorizados"),
    Category("recon", "Recon", "Reconhecimento e coleta de informações"),
    Category("forensics", "Forensics", "Análise forense e evidências"),
    Category("network", "Network", "Ferramentas de rede"),
    Category("scripts", "Scripts", "Scripts utilitários"),
    Category("reports", "Reports", "Modelos e relatórios"),
    Category(UNCATEGORIZED_SLUG, "Sem categoria", "Itens sem categoria definida"),
)

DEFAULT_EXECUTION_PROFILES: tuple[ExecutionProfile, ...] = (
    ExecutionProfile(
        slug="inspect-only",
        name="Somente inspeção",
        isolation=IsolationLevel.NONE,
        description="Visualização de metadados, sem execução",
    ),
    ExecutionProfile(
        slug="host-safe",
        name="Host revisado",
        isolation=IsolationLevel.HOST,
        description="Ferramentas locais previamente revisadas, com ambiente mínimo, timeout e limite de saída",
        allowed_interpreters=frozenset(
            {"python3", "python", "bash", "sh", "pwsh", "powershell", "node", "ruby", "java"}
        ),
        network_allowed=True,
        timeout_seconds=300,
        max_output_bytes=1_048_576,
    ),
    ExecutionProfile(
        slug="lab-container",
        name="Container de laboratório",
        isolation=IsolationLevel.CONTAINER,
        description="Execução em container com restrições",
        timeout_seconds=900,
    ),
    ExecutionProfile(
        slug="vm-lab",
        name="VM de laboratório",
        isolation=IsolationLevel.VM,
        description="Execução dentro de VM de laboratório",
        timeout_seconds=1_800,
    ),
    ExecutionProfile(
        slug="malware-analysis-vm",
        name="VM de análise de malware",
        isolation=IsolationLevel.DISPOSABLE_VM,
        description="VM descartável, rede desativada por padrão",
        timeout_seconds=3_600,
    ),
)
