# Etiquetas escolares - Vip Gráfica

Site de pedidos de etiquetas escolares (modelo → tema → WhatsApp).
Hospedado no GitHub Pages em https://etiquetasescolares.vipgraficalimeira.com.br

Os temas e preços são cadastrados no admin do catálogo (botão "Etiquetas escolares"); este site só lê o que foi publicado lá.

## Pedidos (área da equipe)
`pedidos.html` — lista simples dos pedidos feitos pelos clientes (tabela `pedidos_etiquetas`), só para a equipe ver o pedido e baixar a via (PNG). Login com os usuários do sistema. O acompanhamento do pedido é feito em outro sistema.

## Admin das etiquetas
`admin.html` — o administrador edita preços das cartelas, dados da loja (nome, WhatsApp, rodapé) e os temas (enviar imagens, renomear, categoria, ocultar, excluir). Os dados ficam na chave `gc2:etiquetas_publico` (independente do catálogo); se ela não existir, o site usa os dados do catálogo.

## Quadro de etapas (kanban)
`pedidos.html` abre num quadro com as etapas Novo · Arte · Produção · Expedição · Entregue. O cartão anda pelos botões ou arrastando. Voltar da Expedição para a Produção exige motivo (o banco recusa sem motivo) e o cartão fica marcado em vermelho. O botão "Lista" volta para a visão antiga. O CPF aparece no cartão quando o pedido está em Expedição ou Entregue, para conferir na retirada.

### Quem move o quê
Cada pessoa faz um movimento só, e tem um link direto da etapa dela (abre em lista grande, com um botão por pedido e seleção em lote):
- Vendedora: `pedidos.html?etapa=novo`
- Arte (só pedidos com tema personalizado): `pedidos.html?etapa=arte`
- Produção: `pedidos.html?etapa=producao`
- Expedição: `pedidos.html?etapa=expedicao`

A etapa Arte é pulada automaticamente quando o pedido não tem tema personalizado nem kit: de Novo vai direto para Produção.
O quadro completo continua em `pedidos.html`.

### Excluir pedido
Só administrador (role `admin` no cadastro de usuários) vê o botão **Excluir**, no cartão do quadro e na tela de cada etapa. Pede duas confirmações e apaga de vez — não tem como recuperar. A regra está no banco (`pedidos_etq_admin_delete` usando `vip_eh_admin()`), então quem não é admin não apaga nem por fora da tela.

## PDF das etiquetas (tema pronto)
Quando o pedido tem item de **tema pronto**, a função `etiqueta-gerar` do Supabase gera o PDF da etiqueta com o nome e a série do cliente, já em curvas (abre no CorelDRAW sem precisar da fonte), só com os tamanhos daquela cartela (A3-1: 4 tamanhos; A3-2: 4×1 + 6×4; A4: 4×1).
- O botão **Baixar PDF** aparece em cada item (e como "PDF" no cartão e na tela da Produção).
- Se o nome ou a série mudar, o PDF é refeito. O botão "gerar PDF" / "tentar de novo" chama a função na hora.
- Itens de tema personalizado ("a combinar") continuam com a Arte.
- Moldes, áreas e fontes ficam no bucket privado `etiquetas-moldes`; os PDFs no bucket `etiquetas-pdf`; o registro na tabela `etiquetas_pdfs`.

## Kits escolares
Na tela 1, abaixo das cartelas, ficam os kits (cartela + itens personalizados com o mesmo nome e tema). Lista em `KITS` no `index.html`, imagens em `kits/`, preços editáveis no admin (mesma tela dos preços das cartelas).

| Kit | Cartela | Itens | Preço |
|---|---|---|---|
| kit-chaveiro | A3-1 | chaveiro acrílico | R$ 25 |
| kit-toalhinha-caneca | A3-2 | toalhinha, caneca de polímero | R$ 49 |
| kit-completo | A3-1 | toalhinha, caneca, chaveiro | R$ 56 |
| kit-garrafa | A3-2 | toalhinha, garrafa térmica 400 ml, chaveiro | R$ 92 |

No pedido, o item do kit guarda `modelo` = a cartela (a3-1/a3-2), então o PDF das etiquetas sai automático como nas cartelas; o kit vai em `kit`/`kitNome` e os itens extras em `extras`. Enquanto não houver moldes automáticos de toalhinha, caneca, chaveiro e garrafa, pedido com kit passa pela etapa Arte.
