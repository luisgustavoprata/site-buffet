# Regras para mudar este sistema (site do buffet)

Valem para qualquer atualização, modificação, implementação ou exclusão.

1. **Versão certa:** antes de mexer, compare a pasta com o GitHub (luisgustavoprata/site-buffet) e use a mais recente.
   Pergunte se algo foi publicado ou editado por fora (hospedagem, painel do site).
2. **Não sobrescrever:** se um arquivo do notebook mudou desde a leitura, parar e avisar.
3. **Backup e volta:** salvar uma versão antes (`bash salvar-versao.sh "antes de ..."`).
   Exclusão de dados ou arquivos só com confirmação do Luis.
4. **Testar:** `bash testar.sh` passando, e as telas abertas em navegador limpo (celular e computador).
5. **Conferir:** depois de instalar, pedir ao Luis para abrir em janela privada (Ctrl+Shift+N);
   o navegador pode guardar a página antiga do mesmo endereço.
6. **Ligação site e Agenda:** se mudar um lado de `/api/integration`, testar os dois juntos.
7. **Nunca** pedir senha no chat, nem gravar `.env` ou banco em versão. Publicar ou enviar ao
   GitHub só com autorização.
8. No fim, dizer o que mudou, o que não foi testado e como desfazer.

Pasta antiga `~/site-buffet`: versão de novembro, não usar.
