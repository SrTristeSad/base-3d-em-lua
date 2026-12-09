# Base3D — finalização da Alpha nativa

## Escopo e arquitetura

C++: motor Luanti, renderização, rede, física, armazenamento e geração.
Lua: gameplay VoxeLibre integral. Não reescrever os mods em C++.
O motor experimental em lua-engine/ e o protótipo antigo continuam no histórico.

## Marco 1 — compilação própria (implementação inicial)

- [x] Fixar código-fonte Luanti 5.18.0 e VoxeLibre por gitlink.
- [x] Aplicar alterações verificáveis a src/defaultsettings.cpp antes da compilação: alcance inicial desktop 128 e mobile 64, configuráveis. São valores iniciais para teste, não benchmarks.
- [x] Definir pipeline Linux, Windows x64 e APK debug Android com jogo embutido e identificador separado.
- [ ] Confirmar compilação e testes em CI para as três plataformas.
- [ ] Validar inicialização do mundo, saves e interação em dispositivos reais.

## Marco 2 — Alpha

- [ ] Testar criação de mundos, mineração, crafting, mobs, ciclo dia/noite, morte, reabertura de saves e multiplayer.
- [ ] Medir FPS, RAM e tempos de carregamento em PC e Android modestos.
- [ ] Corrigir bloqueadores, definir versão, empacotamento, licenças e instruções.
- [ ] Validar atualizações e preservação dos mundos; configurar assinatura Android de distribuição (não usar chave de debug).
- [ ] Publicar somente depois dos critérios acima.

Não iniciar Cubic Chunks ou outras alterações exclusivas antes do jogo-base validado.
Não migrar saves LÖVR automaticamente. A marca Base3D e o ID Android com.srtristesad.base3d são identificadores provisórios, não identidade comercial final. Os scripts upstream usam dependências externas; a reprodutibilidade integral e a revisão de segurança/licenças da distribuição ainda estão pendentes. Preservar licenças, créditos e disponibilizar os fontes correspondentes do motor e do jogo. O pipeline antigo continua como fallback.
