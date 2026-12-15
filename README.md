# jestima.github.io

Página pessoal de Jacinto Estima. O site é gerado automaticamente a partir de
`publications.bib`, `projects.toml`, `students.toml` e dos ficheiros em `src/`, e publicado no
GitHub Pages por uma GitHub Action.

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
projects.toml             ← todos os projetos (cartões da página inicial e página de projetos)
students.toml             ← todos os alunos de doutoramento e mestrado
src/layout.html           ← cabeçalho, menu e rodapé comuns a todas as páginas
src/pages/index.html      ← página inicial (notícias, temas, projetos)
src/pages/publications.html
src/pages/students.html   ← moldura da página; as listas vêm do students.toml
src/pages/projects.html   ← moldura da página; as listas vêm do projects.toml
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

**Acrescentar ou terminar um projeto.** Em `projects.toml`, copia um bloco
`[[project]]` e preenche os campos (a lista dos campos está no topo do ficheiro).
Quando um projeto termina, muda `status = "ongoing"` para `status = "closed"` e
move o bloco para o início da lista de fechados. Os cartões da página inicial
mostram os projetos em curso (o texto vem de `summary`), e as contagens de
projetos atualizam-se sozinhas. Para esconder um projeto em curso da página
inicial, junta `home = false`.

**Acrescentar uma notícia.** Em `src/pages/index.html`, copia um `<li>` da
lista "News" para o topo e altera a data e o texto.

**Acrescentar um aluno.** Em `students.toml`, copia um bloco `[[msc]]` ou
`[[phd]]` e preenche os campos (a lista dos campos está no topo do ficheiro).
Os mestrados são agrupados por `year`; os doutoramentos em curso aparecem
primeiro e os concluídos depois. Quando um doutoramento termina, muda
`status = "ongoing"` para `status = "completed"` e junta `year = 2027`. Os
números de alunos na página inicial atualizam-se sozinhos. O campo `programme`
indica o mestrado ou doutoramento (por exemplo `programme = "MEI"`); o nome que
aparece na página vem da secção `[programmes]` do topo do ficheiro.

**Pôr o CV.** Guarda o PDF como `files/CV_Jacinto_Estima.pdf`. O botão
"CV (PDF)" e o link no menu aparecem automaticamente no próximo build.

## Pré-visualizar no teu computador

```
python3 scripts/build.py
python3 -m http.server -d _site 8000
```

O script precisa de Python 3.11 ou mais recente (`python3 --version`), por
causa da leitura do `projects.toml`. No GitHub isso já está garantido.

Depois abre http://localhost:8000.

## Se a Action falhar

Abre a execução no separador **Actions**. O passo "Build the site" diz o erro e
a linha do `publications.bib` (por exemplo, uma chaveta por fechar ou uma
entrada sem ano) ou a entrada do `projects.toml` ou do `students.toml` com problema (por exemplo, um
campo em falta ou aspas por fechar). Corrige, faz push e o site volta a ser gerado. Enquanto
houver erro, fica publicada a última versão que funcionou.
