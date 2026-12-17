# Política de segurança

O ATROX é uma ferramenta de segurança e, por isso, é tratado como software sensível: ele cataloga ferramentas
ofensivas, guarda histórico de operações e administra laboratórios onde código potencialmente malicioso é
analisado. Este documento resume o que o ATROX protege, o que ele não protege e como relatar vulnerabilidades.

O modelo de ameaças completo, com STRIDE e mapeamento para o código, está em
[docs/threat-model.md](docs/threat-model.md).

## Versões suportadas

| Versão | Suporte a correções de segurança |
| --- | --- |
| 0.1.x (alfa) | Sim, na versão mais recente |
| Anteriores | Não |

## Resumo do modelo de ameaças

O ATROX é um aplicativo de usuário único, executado localmente, sem servidor e sem rede própria. As principais
ameaças consideradas são:

- Acesso ao banco e aos arquivos de dados por quem obtém uma cópia do disco, de um backup ou do perfil do usuário.
- Execução acidental de uma ferramenta ou amostra descoberta pelo scanner.
- Ferramenta catalogada que foi alterada depois da revisão (troca do arquivo de entrada).
- Injeção de argumentos ou de comandos de shell na execução.
- Vazamento de segredos (senhas, tokens, chaves) em logs, histórico e relatórios.
- Laboratório de malware com rede, pastas ou clipboard compartilhados com o host.
- Tentativas repetidas de adivinhar a senha pela interface.

## O que é protegido

| Controle | Como |
| --- | --- |
| Confidencialidade em repouso | Banco SQLite criptografado com SQLCipher. Chave de 256 bits derivada da senha com Argon2id (t=3, m=64 MiB, p=4) e salt próprio, distinto do salt de verificação |
| Verificação de senha | Hash Argon2id em formato PHC em `vault.json`. A senha nunca é armazenada |
| Força bruta pela interface | Bloqueio progressivo: 5 tentativas livres, depois 30 s dobrando até 15 min. Nunca permanente |
| Execução acidental | Scanner sem execução; execução exige perfil, revisão do plano e confirmação explícita |
| Integridade da ferramenta | SHA-256 do arquivo de entrada conferido antes de cada execução; alteração revoga o perfil |
| Injeção de comandos | Lista de argumentos, `shell=False`, limites de quantidade e tamanho de argumentos |
| Privilégios | O executor bloqueia qualquer execução quando o processo está elevado; o instalador e os scripts `run` recusam root e Administrador |
| Exposição do ambiente | Processos recebem ambiente mínimo, sem herdar variáveis sensíveis |
| Segredos em logs | Redação de padrões de segredo em auditoria, logs técnicos e argumentos exibidos |
| Permissões | Diretórios `0700` e arquivos `0600` em POSIX |
| Laboratórios | Avaliação da configuração da VM (bridge, NAT, pastas, clipboard, USB). VM de malware com achado crítico não é iniciada |

## O que não é protegido

Estas limitações são intrínsecas e estão documentadas para evitar falsa sensação de segurança:

- **Root ou Administrador na mesma máquina.** A senha de login protege o uso normal da interface. Ela não impede
  que alguém com controle administrativo ou com controle da sua conta de usuário leia a memória do processo,
  instale um keylogger, altere o código do ATROX ou capture a senha quando ela for digitada.
- **Máquina comprometida.** Se o sistema operacional já estiver comprometido, nenhum controle do ATROX é confiável.
- **Força da senha.** A criptografia em repouso é tão forte quanto a senha escolhida. Use uma frase-senha longa.
- **Perda da senha.** Não há recuperação. Sem a senha, o banco criptografado e seus backups são irrecuperáveis.
- **Fallback sem SQLCipher.** Se o módulo `sqlcipher3` não estiver disponível ao criar o banco, o ATROX usa SQLite
  comum. Esse estado é exibido no dashboard e no `atrox doctor` como "sem criptografia". Um banco criado com
  SQLCipher nunca é aberto sem criptografia: o login falha com erro explícito.
- **Arquivos fora do banco.** Logs de execução, relatórios Markdown e exportações ficam no sistema de arquivos com
  permissões restritas, mas sem criptografia própria. Use criptografia de disco (LUKS, BitLocker).
- **Ferramentas executadas no host.** O perfil `host-safe` reduz riscos (ambiente mínimo, timeout, limite de
  saída, hash verificado), mas não é sandbox: a ferramenta roda com os privilégios do seu usuário e tem acesso à
  rede quando o perfil permite.
- **Isolamento de virtualização.** A avaliação cobre a configuração declarada da VM. Ela não garante ausência de
  vulnerabilidades no hipervisor nem isolamento absoluto.
- **Memória.** Chaves derivadas são mantidas em `bytearray` e zeradas após o uso quando viável, mas o Python não
  oferece garantias de limpeza de memória.

## Uso seguro

- Use o ATROX somente em sistemas, redes e aplicações que você possui ou para os quais tem autorização formal e
  por escrito, com escopo definido.
- Nunca execute amostras de malware no host. Use uma VM dedicada e descartável.
- Na VM de malware: rede desativada ou isolada, nunca em bridge com a rede doméstica ou corporativa; sem pastas
  compartilhadas; sem clipboard compartilhado; sem redirecionamento USB.
- Crie um snapshot limpo antes de cada análise e reverta ao final.
- Mantenha amostras em diretório separado das ferramentas e fora de pastas sincronizadas com a nuvem.
- Revise o plano de execução com atenção: comando, argumentos, diretório de trabalho, rede, limites e avisos.
- Mantenha o sistema, o Python e as dependências atualizados. Faça backups regulares e guarde-os com o mesmo
  cuidado do banco.
- Habilite criptografia de disco completo no host.
- Não execute o ATROX com `sudo` nem como Administrador. Ele vai recusar, e essa recusa é intencional.

## Relatando uma vulnerabilidade

Relate problemas de segurança de forma privada. **Não abra issues públicas** para vulnerabilidades.

- Contato: **a definir pelo mantenedor** (endereço de e-mail dedicado ou GitHub Security Advisories do
  repositório, quando publicado).
- Inclua: versão do ATROX, sistema operacional, passos para reproduzir, impacto esperado e, se possível, uma prova
  de conceito mínima e inofensiva.
- Não inclua dados reais de terceiros, credenciais válidas nem amostras de malware ativas no relato.

Compromissos do mantenedor:

| Etapa | Prazo alvo |
| --- | --- |
| Confirmação de recebimento | 5 dias úteis |
| Avaliação inicial e severidade | 15 dias úteis |
| Correção ou mitigação para severidade alta ou crítica | 90 dias, coordenados com quem relatou |

Pesquisas de boa-fé que respeitem esta política, não acessem dados de terceiros e não degradem serviços não
serão objeto de ação por parte do mantenedor. Créditos serão dados no CHANGELOG, salvo pedido em contrário.

## Fora de escopo

- Ataques que exigem root, Administrador ou controle prévio da conta do usuário.
- Comportamento de ferramentas de terceiros catalogadas pelo usuário.
- Vulnerabilidades em hipervisores, no sistema operacional ou em dependências sem impacto demonstrado no ATROX
  (relate ao projeto correspondente).
- Engenharia social e ataques físicos.
