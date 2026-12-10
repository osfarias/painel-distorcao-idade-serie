# Painel da distorção idade-série nos anos finais, Maranhão

Projeto da disciplina Tópicos Avançados em Computação Aplicada 1 (PPGCC/UFMA), com dados do Censo Escolar 2025 do INEP. Autor: Osevaldo Farias. Professor DSc: Luciano Coutinho Reis.

O repositório traz os documentos e os notebooks das fases 1 a 4 do CRISP-DM e o painel interativo (fase 5).

## Estrutura

```
coleta/
  coleta_automatizada_tdi_escolas_2020_2025.ipynb   baixa os dados do INEP
  tabelas-censo-escolar/                            recebe os arquivos baixados (fora do Git)
entregas/
  documentos/
    aplicacao-de-tecnicas-de-ml-dados-educacionais-CRISP-DM-Fase1.pdf
    aplicacao-de-tecnicas-de-ml-dados-educacionais-CRISP-DM-Fase2.pdf
    aplicacao-de-tecnicas-de-ml-dados-educacionais-CRISP-DM-Fase3.pdf
    aplicacao-de-tecnicas-de-ml-dados-educacionais-CRISP-DM-Fase4.pdf
    osevaldo-entrega-projeto-final-fases-CRISP-DM.pdf
    sumario-executivo-do-painel-de-distorcao-idade-serie-crisp-dm.docx.pdf
  primeira-entrega/    documento da fase 1
  segunda-entrega/     documento da fase 2, notebooks 01 e 02 e saidas_fase2/
  terceira-entrega/    documento da fase 3, notebook 03 e saidas_fase3/
  quarta-entrega/      documento da fase 4, notebook 04 e saidas_fase4/
  painel/              painel_app.py e saidas_fase5/
```

## 1. Ambiente

Requer Python 3.12. Com versões mais novas do Python, o pip pode instalar bibliotecas que mudam o visual do painel. Na raiz do repositório:

```bash
python3.12 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Cada terminal novo precisa ativar o ambiente de novo (`source .venv/bin/activate`). Sem isso aparecem erros como `panel: comando não encontrado` ou `No module named 'numpy'`. No VS Code, escolha o `.venv` como kernel do notebook.

O wandb é opcional e está comentado no `requirements.txt`. Sem ele, os notebooks gravam só os arquivos locais.

## 2. Caminho curto: do notebook da fase 4 ao painel

As bases da fase 3 já estão no repositório (`entregas/terceira-entrega/saidas_fase3/`). Não é preciso baixar nada.

1. Abra o Jupyter a partir da pasta do notebook, porque os caminhos são relativos a ela:
   ```bash
   cd entregas/quarta-entrega
   jupyter lab
   ```
2. Execute `04_modelagem.ipynb` do início ao fim (cerca de 10 segundos). Ele regrava os arquivos de `saidas_fase4/`. Com a semente fixa (42), os arquivos saem idênticos aos entregues, e o painel confere isso pelo MD5 em `hashes_fase4.json`.
3. Rode o painel (veja a seção 4).

## 3. Caminho completo: dos dados brutos do INEP

Este caminho exige o repositório obtido com `git clone`. Os notebooks 01 e 02 acham a raiz pela pasta `.git`, que não vem no download em ZIP do GitHub. Sem ela, os dois param com a mensagem "Raiz do repositório não encontrada".

Este caminho baixa os microdados do Censo Escolar e do TDI. O pacote dos microdados é grande, e o download depende da disponibilidade do servidor do INEP. Rode cada notebook a partir da pasta onde ele está.

1. `coleta/coleta_automatizada_tdi_escolas_2020_2025.ipynb`. Com os parâmetros padrão (`ANOS_PROJETO = [2025]`, `BAIXAR_ARQUIVOS = True`), baixa e extrai TDI, cadastro de escolas e matrículas em `coleta/tabelas-censo-escolar/{tdi,escolas,matriculas}/2025`. Se o download automático falhar, baixe os pacotes pelo navegador, coloque-os na subpasta `zip` de cada fonte e mude `BAIXAR_ARQUIVOS` para `False`. A pasta `coleta/tabelas-censo-escolar/` precisa existir, porque o notebook a usa para achar a raiz (ela vem com um `.gitkeep`).
2. `entregas/segunda-entrega/01_coleta_e_filtragem.ipynb`. Gera o recorte do Maranhão do cadastro de escolas (`Tabela_Escola_2025_V2-MARANHAO.csv`), que a fase 3 usa, e a base reduzida de São Luís em `coleta/dados-reduzidos/`.
3. `entregas/segunda-entrega/02_entendimento_dos_dados.ipynb` (fase 2). Análise exploratória, com saídas em `saidas_fase2/`. A fase 3 não depende dele.
4. `entregas/terceira-entrega/03_preparacao_dos_dados.ipynb`. Gera `saidas_fase3/`.
5. `entregas/quarta-entrega/04_modelagem.ipynb`. Gera `saidas_fase4/`.
6. Painel (seção 4).

## 4. Painel

Com o ambiente ativo, a partir de `entregas/painel`:

```bash
cd entregas/painel
panel serve painel_app.py --show     # abre o painel no navegador
```

Sem `--show`, abra o endereço mostrado no terminal (normalmente http://localhost:5006/painel_app).

Versão estática (um único arquivo HTML, sem filtros nem clique no mapa):

```bash
python painel_app.py --estatico      # grava saidas_fase5/painel_distorcao_maranhao.html
```

O painel lê `entregas/quarta-entrega/saidas_fase4/` e confere o MD5 de cada arquivo com `hashes_fase4.json`. A malha dos municípios fica em `saidas_fase5/malha_municipios_ma.geojson`. Se o arquivo faltar, o painel o baixa da API do IBGE. A fonte Nunito vem do Google Fonts. Sem internet, o navegador usa uma fonte de reserva.

## Observações

1. Os notebooks guardam as saídas da execução original. Os caminhos que apareciam nas saídas foram trocados por `<raiz-do-repositorio>`.
2. Os dados brutos do INEP (`coleta/tabelas-censo-escolar/`) não fazem parte do repositório.
