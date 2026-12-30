# Changelog do ATROX Port Inventory

Todas as mudanças relevantes do ATROX Port Inventory (`recon.port_inventory`) são registradas neste arquivo.

O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e a ferramenta adota
[Versionamento Semântico](https://semver.org/lang/pt-BR/), independente da versão do ATROX. As tags desta
ferramenta têm o formato `port-inventory/vX.Y.Z`.

## [Não lançado]

## [0.1.1] - 2026-12-30

### Corrigido

- `fd00:ec2::/32` e `fd20:ce::254` (metadados de nuvem em IPv6, dentro da faixa privada) eram aceitos como laboratório, e
  `168.63.129.16` era aceito com `--authorized-public`. Metadados de nuvem agora são recusados sempre, inclusive em
  uma rede que os contenha.
- Um SIGTERM (tempo esgotado ou cancelamento pelo ATROX) no instante em que o resultado era escrito podia perder a saída.
  Agora a escrita termina antes de a ferramenta sair.

## [0.1.0] - 2026-12-18

### Adicionado

- Primeira versão alfa, catalogável pelo ATROX 0.1.0 com manifesto, perfil sugerido `host-safe`, 9 parâmetros
  tipados e resultado estruturado (`[output] format = "json"`).
- Inventário de portas TCP por conexão completa, sem root e sem enviar dados, para um IP, uma rede privada de até
  256 endereços ou um nome de host.
- Escopo restrito a redes privadas e ao próprio computador; um endereço público por vez só com
  `--authorized-public` e até 20 conexões por segundo; endereços especiais nunca são testados; nomes são resolvidos
  uma vez e o endereço obtido passa pela mesma regra.
- Catálogo próprio com 91 portas, conjuntos `common`, `web`, `database`, `remote` e `system`, lista livre com
  `--ports`, serviço provável e pontos de atenção.
- Taxa, simultaneidade, quantidade de conexões e tempo total limitados; resultado parcial quando o tempo acaba ou
  quando a execução é interrompida.
- Leitura opcional do banner que o serviço envia sozinho (`--banner`).
- Plano sem rede (`--plan`), saída em texto ou JSON (`schema_version` 1) e códigos de saída 0, 1, 2 e 3.
- API Python (`InventoryService`) que devolve dataclasses, usada pela CLI.
- Documentação: `README.md` e `GUIA-DE-USO.md`.
- Testes automatizados sem rede externa, com conexões reais somente no loopback.

[Não lançado]: https://github.com/primosec/atrox/compare/port-inventory/v0.1.1...HEAD
[0.1.1]: https://github.com/primosec/atrox/compare/port-inventory/v0.1.0...port-inventory/v0.1.1
[0.1.0]: https://github.com/primosec/atrox/releases/tag/port-inventory/v0.1.0
