# Changelog do ATROX Network Mapper

Todas as mudanças relevantes do ATROX Network Mapper (`network.network_mapper`) são registradas neste arquivo.

O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e a ferramenta adota
[Versionamento Semântico](https://semver.org/lang/pt-BR/), independente da versão do ATROX. As tags desta
ferramenta têm o formato `network-mapper/vX.Y.Z`.

## [Não lançado]

## [0.1.1] - 2026-12-30

### Corrigido

- `fd00:ec2::/32` e `fd20:ce::254` (metadados de nuvem em IPv6, dentro da faixa privada) eram aceitos. Agora são
  recusados sempre, inclusive em uma rede que os contenha e na escolha de `--local`.
- Um SIGTERM (tempo esgotado ou cancelamento pelo ATROX) no instante em que o resultado era escrito podia perder a saída.
  Agora a escrita termina antes de a ferramenta sair.

## [0.1.0] - 2026-12-21

### Adicionado

- Primeira versão alfa, catalogável pelo ATROX 0.1.0 com manifesto, categoria `network`, perfil sugerido
  `host-safe`, 7 parâmetros tipados e resultado estruturado (`[output] format = "json"`).
- Mapeamento de uma rede privada de até /22 em IPv4 (1022 hosts) ou /120 em IPv6, de um IP privado ou, com
  `--local`, da rede privada da rota padrão deste computador, descoberta em `/proc/net` sem enviar pacotes.
- Escopo restrito a redes privadas e ao próprio computador, sem opção para endereço público; endereços especiais
  (link local, metadados de nuvem, CGNAT, multicast e reservados) nunca são testados; IPv4 embutido em IPv6 é
  normalizado.
- Descoberta por conexão TCP completa a 7 portas por host (22, 53, 80, 135, 443, 445 e 8080), sem root e sem
  enviar dados, seguida da leitura do cache ARP do Linux; a evidência de cada host fica registrada.
- Identificação pelo MAC com tabela curada de 41 prefixos (virtualização, Docker, Raspberry Pi, equipamentos de
  rede, armazenamento e módulos IoT), MAC administrado localmente, marcadores de gateway padrão e deste computador e
  nome reverso opcional (`--names`).
- Taxa, simultaneidade, espera por conexão, quantidade de conexões e tempo total limitados; planos que não cabem são
  recusados antes de começar; resultado parcial quando o tempo acaba ou quando a execução é interrompida.
- Saída em texto com resumo, tabela de hosts ativos, mapa e observações; JSON (`schema_version` 1); plano sem
  rede (`--plan`) e códigos de saída 0, 1, 2 e 3.
- API Python (`NetworkMapService`) que devolve dataclasses, usada pela CLI.
- Documentação: `README.md` e `GUIA-DE-USO.md`.
- Testes automatizados sem rede externa, com conexões reais somente no loopback e leitura de `/proc` testada com
  textos de exemplo.

[Não lançado]: https://github.com/primosec/atrox/compare/network-mapper/v0.1.1...HEAD
[0.1.1]: https://github.com/primosec/atrox/compare/network-mapper/v0.1.0...network-mapper/v0.1.1
[0.1.0]: https://github.com/primosec/atrox/releases/tag/network-mapper/v0.1.0
