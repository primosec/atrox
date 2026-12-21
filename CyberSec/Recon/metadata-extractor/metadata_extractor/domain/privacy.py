from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum

from metadata_extractor.domain.fields import FieldKind, MetadataField
from metadata_extractor.domain.text import shorten

MAX_EVIDENCE_LENGTH = 200
MAX_EVIDENCE_VALUES = 5


class Severity(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

    @property
    def label(self) -> str:
        return {Severity.HIGH: "alta", Severity.MEDIUM: "média", Severity.LOW: "baixa"}[self]

    @property
    def rank(self) -> int:
        return {Severity.HIGH: 0, Severity.MEDIUM: 1, Severity.LOW: 2}[self]


class FindingKind(StrEnum):
    GPS = "gps"
    SERIAL_NUMBER = "serial_number"
    USER_NAME = "user_name"
    REVISIONS = "revisions"
    HIDDEN_CONTENT = "hidden_content"
    COMMENTS = "comments"
    NAMES = "names"
    MACHINES = "machines"
    INTERNAL_PATHS = "internal_paths"
    PLACE = "place"
    EMBEDDED_FILES = "embedded_files"
    SOFTWARE = "software"
    DEVICE = "device"


@dataclass(frozen=True, slots=True)
class FindingRule:
    severity: Severity
    title: str
    explanation: str


RULES: dict[FindingKind, FindingRule] = {
    FindingKind.GPS: FindingRule(
        Severity.HIGH,
        "Coordenadas GPS",
        "Mostram onde o arquivo foi criado; numa foto tirada em casa ou no trabalho, revelam o endereço.",
    ),
    FindingKind.SERIAL_NUMBER: FindingRule(
        Severity.HIGH,
        "Número de série",
        "Liga o arquivo a um equipamento específico e a outras fotos ou documentos feitos com ele.",
    ),
    FindingKind.USER_NAME: FindingRule(
        Severity.HIGH,
        "Nome de usuário do sistema",
        "Aparece em caminhos internos; ajuda a deduzir logins e a ligar o arquivo a uma pessoa.",
    ),
    FindingKind.REVISIONS: FindingRule(
        Severity.HIGH,
        "Revisões e versões anteriores",
        "Texto apagado ou alterado continua dentro do arquivo e pode ser recuperado por quem o receber.",
    ),
    FindingKind.HIDDEN_CONTENT: FindingRule(
        Severity.HIGH,
        "Conteúdo oculto",
        "Planilhas ocultas e anotações do apresentador não aparecem na leitura normal, mas vão junto no arquivo.",
    ),
    FindingKind.COMMENTS: FindingRule(
        Severity.MEDIUM,
        "Comentários",
        "Comentários costumam guardar observações internas e não aparecem na impressão nem na leitura rápida.",
    ),
    FindingKind.NAMES: FindingRule(
        Severity.MEDIUM,
        "Nomes de pessoas e organizações",
        "Identificam autores, revisores, empresa e gerente; servem para engenharia social e para montar e-mails.",
    ),
    FindingKind.MACHINES: FindingRule(
        Severity.MEDIUM,
        "Nomes de máquinas e servidores",
        "Ajudam a mapear a rede interna de quem produziu o arquivo.",
    ),
    FindingKind.INTERNAL_PATHS: FindingRule(
        Severity.MEDIUM,
        "Caminhos internos",
        "Mostram a estrutura de pastas, compartilhamentos e servidores de quem produziu o arquivo.",
    ),
    FindingKind.PLACE: FindingRule(
        Severity.MEDIUM,
        "Local declarado",
        "Cidade, estado ou país indicam onde o arquivo foi produzido.",
    ),
    FindingKind.EMBEDDED_FILES: FindingRule(
        Severity.MEDIUM,
        "Arquivos anexados",
        "Anexos viajam junto com o documento e podem ter metadados e conteúdo próprios.",
    ),
    FindingKind.SOFTWARE: FindingRule(
        Severity.LOW,
        "Programas e versões",
        "Ajudam a escolher falhas conhecidas contra quem produziu o arquivo.",
    ),
    FindingKind.DEVICE: FindingRule(
        Severity.LOW,
        "Marca e modelo do equipamento",
        "Indicam o equipamento usado e ajudam a ligar arquivos da mesma origem.",
    ),
}

_KIND_FINDINGS: dict[FieldKind, FindingKind] = {
    FieldKind.GPS: FindingKind.GPS,
    FieldKind.SERIAL: FindingKind.SERIAL_NUMBER,
    FieldKind.USER: FindingKind.USER_NAME,
    FieldKind.REVISION: FindingKind.REVISIONS,
    FieldKind.HIDDEN: FindingKind.HIDDEN_CONTENT,
    FieldKind.COMMENT: FindingKind.COMMENTS,
    FieldKind.PERSON: FindingKind.NAMES,
    FieldKind.ORGANIZATION: FindingKind.NAMES,
    FieldKind.MACHINE: FindingKind.MACHINES,
    FieldKind.PATH: FindingKind.INTERNAL_PATHS,
    FieldKind.PLACE: FindingKind.PLACE,
    FieldKind.EMBEDDED: FindingKind.EMBEDDED_FILES,
    FieldKind.SOFTWARE: FindingKind.SOFTWARE,
    FieldKind.DEVICE: FindingKind.DEVICE,
}


@dataclass(frozen=True, slots=True)
class Finding:
    kind: FindingKind
    evidence: str

    @property
    def rule(self) -> FindingRule:
        return RULES[self.kind]

    @property
    def severity(self) -> Severity:
        return self.rule.severity

    @property
    def title(self) -> str:
        return self.rule.title

    @property
    def explanation(self) -> str:
        return self.rule.explanation


def assess(fields: Iterable[MetadataField]) -> tuple[Finding, ...]:
    grouped: dict[FindingKind, list[str]] = {}
    for field in fields:
        kind = _KIND_FINDINGS.get(field.kind)
        if kind is not None:
            values = grouped.setdefault(kind, [])
            if field.value not in values:
                values.append(field.value)
    findings = [Finding(kind, _evidence(values)) for kind, values in grouped.items()]
    return tuple(sorted(findings, key=lambda finding: (finding.severity.rank, list(FindingKind).index(finding.kind))))


def _evidence(values: list[str]) -> str:
    shown = "; ".join(values[:MAX_EVIDENCE_VALUES])
    hidden = len(values) - MAX_EVIDENCE_VALUES
    if hidden > 0:
        shown += f" (e mais {hidden})"
    return shorten(shown, MAX_EVIDENCE_LENGTH)
