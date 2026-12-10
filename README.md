# jestima.github.io

Página pessoal de Jacinto Estima. O site é gerado automaticamente a partir de
`publications.bib` e dos ficheiros em `src/`, e publicado no GitHub Pages por
uma GitHub Action.

## Instalação (uma vez)

1. Copia para a raiz do repositório todo o conteúdo desta pasta, incluindo a
   pasta escondida `.github/`.
2. Mantém na raiz `jestima.jpg` e `dei-uc.png`.
3. Apaga o `index.html` antigo da raiz. A página passa a ser gerada a partir de
   `src/pages/index.html`.
4. No GitHub: **Settings → Pages → Build and deployment → Source → GitHub Actions**.
5. Faz commit e push. No separador **Actions** aparece "Build and deploy site";
   quando ficar verde (1–2 minutos), o site está atualizado.

## Estrutura

```
publications.bib          ← todas as publicações (a única fonte da lista)
src/layout.html           ← cabeçalho, menu e rodapé comuns a todas as páginas
src/pages/index.html      ← página inicial (notícias, temas, projetos)
src/pages/publications.html
src/pages/students.html   ← orientações (PhD e MSc)
src/pages/projects.html
src/pages/teaching.html
src/pages/service.html
src/assets/style.css      ← aspeto
src/assets/site.js        ← menu no telemóvel e filtros das publicações
scripts/build.py          ← gerador (só Python, sem dependências)
.github/workflows/pages.yml
```

Não edites a pasta `_site/`: é gerada a cada build e não vai para o repositório.

## Tarefas habituais

**Acrescentar uma publicação.** Cola a entrada BibTeX em `publications.bib`
(por exemplo, a exportada pelo Google Scholar, Zotero ou pela editora). A ordem
dentro de cada ano é a ordem no ficheiro. Campos opcionais usados pelo site:

```bibtex
keywords = {q1, isi, scopus, selected}
```

- `q1`…`q4`, `isi`, `scopus`, `core-a`/`core-b`/`core-c` mostram etiquetas.
- `selected` põe a publicação também na página inicial.

As contagens (17 artigos em revista, 50 em conferência, etc.) atualizam-se
sozinhas, e o botão "Copy APA" de cada entrada também é gerado a partir do
`.bib`. A APA 7 pede títulos de artigos em "sentence case" (só a primeira
palavra e nomes próprios com maiúscula): o site usa o título tal como está no
`.bib`, por isso é aí que se acerta, se quiseres.

**Acrescentar uma notícia.** Em `src/pages/index.html`, copia um `<li>` da
lista "News" para o topo e altera a data e o texto.

**Acrescentar um aluno.** Em `src/pages/students.html`, acrescenta um `<li>` no
ano certo. Os números de alunos na página inicial atualizam-se sozinhos.

**Pôr o CV.** Guarda o PDF como `files/CV_Jacinto_Estima.pdf`. O botão
"CV (PDF)" e o link no menu aparecem automaticamente no próximo build.

## Pré-visualizar no teu computador

```
python3 scripts/build.py
python3 -m http.server -d _site 8000
```

Depois abre http://localhost:8000.

## Se a Action falhar

Abre a execução no separador **Actions**. O passo "Build the site" diz o erro e
a linha do `publications.bib` (por exemplo, uma chaveta por fechar ou uma
entrada sem ano). Corrige, faz push e o site volta a ser gerado. Enquanto
houver erro, fica publicada a última versão que funcionou.
