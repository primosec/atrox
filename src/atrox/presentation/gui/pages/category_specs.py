from __future__ import annotations

from atrox.presentation.gui.pages.category_page import CategoryPageSpec, PendingFeature

PENTEST_SPEC = CategoryPageSpec(
    title="Pentest",
    subtitle="Ferramentas de auditoria e exploração para ambientes autorizados.",
    category_slugs=frozenset({"pentest", "exploitation"}),
    pending=(
        PendingFeature(
            "Escopo e autorização",
            "Registro de alvo, escopo autorizado, autorização formal e observações do teste, com bloqueio de "
            "execuções fora do escopo registrado.",
        ),
        PendingFeature(
            "Projetos e resultados",
            "Agrupamento de ferramentas por etapa de auditoria, associação a projetos e laboratórios e registro "
            "de resultados. Relatórios manuais já estão disponíveis na página Relatórios.",
        ),
    ),
)

RECON_SPEC = CategoryPageSpec(
    title="Recon",
    subtitle="Ferramentas de reconhecimento e coleta de informações.",
    category_slugs=frozenset({"recon"}),
    pending=(
        PendingFeature(
            "Projetos e escopo",
            "Organização por projeto e registro de escopo, exigindo confirmação de escopo antes de varreduras.",
        ),
        PendingFeature(
            "Histórico de consultas",
            "Histórico de consultas por projeto e exportação de resultados.",
        ),
    ),
)

FORENSICS_SPEC = CategoryPageSpec(
    title="Forensics",
    subtitle="Ferramentas de análise forense. Preserve os originais e trabalhe sobre cópias.",
    category_slugs=frozenset({"forensics"}),
    pending=(
        PendingFeature(
            "Cadastro de evidências",
            "Registro de evidências com hash, origem, observações e preservação dos originais.",
        ),
        PendingFeature(
            "Linha do tempo",
            "Linha do tempo de eventos e registro das operações realizadas sobre cada evidência.",
        ),
    ),
)

NETWORK_SPEC = CategoryPageSpec(
    title="Network",
    subtitle="Ferramentas de rede e redes virtuais de laboratório.",
    category_slugs=frozenset({"network"}),
    pending=(
        PendingFeature(
            "Interfaces e redes de laboratório",
            "Cadastro de interfaces e redes de laboratório com associação de VMs.",
        ),
        PendingFeature(
            "Histórico de testes autorizados",
            "Registro dos testes de rede autorizados por laboratório.",
        ),
    ),
)
