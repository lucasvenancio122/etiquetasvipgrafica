# Peças dos kits (toalhinha, caneca, chaveiro, garrafa)

Monta as peças a partir da arte da cartela de cada tema (moldes do bucket `etiquetas-moldes`, baixados em `moldes/`):

1. `python3 camadas.py 22 27` — separa fundo e personagens de cada tema (600 dpi) em `camadas/<tema>/`.
2. `python3 produtos.py 22 "Samuel Piveta"` — gera em `saida/22/`: `toalhinha.pdf` (190×55 mm), `caneca.pdf` (185×85 mm), `chaveiro.pdf` (30×40 mm frente e verso, lado a lado, dobra no meio) e `garrafa.pdf` (nome com 40 mm de largura, só preenchimento, para o laser). Sangria de 2 mm e TrimBox nas peças impressas.

Nome em curvas, na fonte e nas cores da etiqueta grande do tema (1ª linha = estilo do "Nome", 2ª = estilo da "série").
Situação em 17/12/2026: toalhinha ok nos 31 temas; caneca e chaveiro precisam de ajuste em 14 Kuromi, 23 Pets, 26 Roblox, 28 Snoopy e 30 Unicórnio.
