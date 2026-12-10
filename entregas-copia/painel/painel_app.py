# Painel da distorção idade-série nos anos finais, Maranhão, Censo Escolar 2025.
# TECA1, Ciência de Dados, PPGCC/UFMA. Fase 5 do CRISP-DM.
# Versão servida: panel serve painel_app.py --show
# Versão estática: python painel_app.py --estatico (grava o HTML em saidas_fase5).
import os, io, re, sys, json, time, hashlib, datetime, urllib.request
import numpy as np
import pandas as pd
import panel as pn
import plotly
import plotly.graph_objects as go
from bokeh.models.widgets.tables import HTMLTemplateFormatter

# Pasta com as bases da fase 4, relativa a este script.
# Pode ser trocada pela variável de ambiente PASTA_FASE4.
PASTA_SCRIPT = os.path.dirname(os.path.abspath(__file__))
PASTA_FASE4 = os.environ.get('PASTA_FASE4', os.path.join(PASTA_SCRIPT, '..', 'quarta-entrega', 'saidas_fase4'))

# Pasta de saídas da fase 5, onde ficam a malha dos municípios e o HTML estático.
PASTA_SAIDAS = os.environ.get('PASTA_SAIDAS', os.path.join(PASTA_SCRIPT, 'saidas_fase5'))
ARQUIVO_HTML = 'painel_distorcao_maranhao.html'

# Malha dos municípios do Maranhão (código 21), da API de malhas do IBGE.
# É baixada uma vez e gravada em saidas_fase5; o painel passa a ler o arquivo local.
ARQUIVO_MALHA = 'malha_municipios_ma.geojson'
URL_MALHA = ('https://servicodados.ibge.gov.br/api/v3/malhas/estados/21'
             '?formato=application/vnd.geo+json&qualidade=intermediaria&intrarregiao=municipio')

# Fonte Nunito, a mesma usada pelo QEdu, carregada do Google Fonts.
# Sem internet, o navegador usa a próxima fonte da lista.
URL_FONTE = 'https://fonts.googleapis.com/css2?family=Nunito:wght@400;600;700;800&display=swap'
FAMILIA_FONTE = "Nunito, 'Segoe UI', Roboto, sans-serif"

# Carrega as extensões do Panel usadas no painel e a folha da fonte.
pn.extension('plotly', 'tabulator', sizing_mode='stretch_width', css_files=[URL_FONTE])


# FIX: Issue: o círculo de carregamento padrão do cabeçalho destoava do visual do painel.
# Indicador de carregamento da versão servida. Troque só este valor até a apresentação:
# 'pilula' mostra Atualizando o painel numa pílula no cabeçalho;
# 'arco' é um arco fino azul-marinho no cabeçalho;
# 'pontos' são três pontos azuis no cabeçalho;
# 'barra' é uma barra fina no topo da página;
# 'padrao' mantém o círculo original do Panel;
# 'nenhum' tira o indicador do cabeçalho.
INDICADOR_CARREGAMENTO = 'pontos'

# Com True, o componente que está sendo refeito fica esmaecido, com um arco azul-marinho por cima.
# Combina com qualquer opção acima; com 'nenhum', é o único sinal de carregamento.
ESMAECER_COMPONENTES = False

# Opções aceitas em INDICADOR_CARREGAMENTO.
OPCOES_INDICADOR = ['pilula', 'arco', 'pontos', 'barra', 'padrao', 'nenhum']

# FIX: Issue: os três pontos apareciam ao lado do título, e não no canto direito superior, onde ficava o círculo original.
# Indicadores que ficam presos no canto direito superior da tela, no lugar do círculo original.
# Para levar o arco ao canto também, acrescente 'arco' à lista.
INDICADORES_NO_CANTO = ['pontos']

# Distância, em pixels, do topo e da borda direita da tela. Ajuste se o desenho ficar fora do cabeçalho.
CANTO_TOPO_PX = 14
CANTO_DIREITA_PX = 24
# FIX.
# FIX.

# Arquivos da fase 4 lidos pelo painel.
ARQUIVOS_FASE4 = {
    'escolas': 'painel_fase4.csv',
    'grupos': 'grupos_fase4.csv',
    'coeficientes': 'coeficientes_fase4.csv',
    'regressao': 'regressao_fase4.csv',
    'avaliacao': 'avaliacao_fase4.csv',
    'escolha_k': 'escolha_k_fase4.csv',
    'antes_depois': 'antes_depois_fase4.csv',
}
ARQUIVO_HASHES = 'hashes_fase4.json'

# Colunas das taxas e rótulos dos anos e das passagens.
COLUNAS_TAXA = ['FUN_06_CAT_0', 'FUN_07_CAT_0', 'FUN_08_CAT_0', 'FUN_09_CAT_0']
ANOS = ['6º ano', '7º ano', '8º ano', '9º ano']
ANOS_CURTOS = ['6º', '7º', '8º', '9º']
PASSAGENS = ['6º para 7º', '7º para 8º', '8º para 9º']

# Cor fixa de cada grupo, mantida desde o início. A mesma cor vale em todos os gráficos e cartões.
CORES_GRUPO = {
    'Grupo 1': '#257de0',
    'Grupo 2': '#f47230',
    'Grupo 3': '#00b894',
    'Grupo 4': '#8e44ad',
}
SEM_GRUPO = 'Sem grupo'

# Paleta inspirada na plataforma QEdu (https://qedu.org.br/): azul-marinho nos títulos e números, azul nas ações,
# cinzas claros no texto de apoio e fundo quase branco.
COR_TITULO = '#1E3A8A'
COR_ACAO = '#2563EB'
COR_TEXTO = '#111827'
COR_TEXTO_SECUNDARIO = '#4B5563'
COR_TEXTO_APOIO = '#9CA3AF'
COR_GRADE = '#E5E7EB'
COR_FUNDO = '#F9FAFB'
COR_NEUTRA = '#9CA3AF'
COR_SEM_DADO = '#E5E7EB'
COR_ESTADO = '#FBBF24'

# Cores dos modelos no confronto com o trivial.
CORES_MODELO = {
    'trivial': '#9CA3AF',
    'linear': '#257de0',
    'linear + rede + localização': '#f47230',
}

# Escala de uma só cor para as taxas na tabela: quanto mais escura, maior a taxa.
FAIXAS_TAXA = [(15, '#cce3fd'), (30, '#9dc8f7'), (45, '#6aabf1'), (60, '#338ced'), (101, '#1b64be')]

# Faixas do mapa para a média das quatro taxas do município: limite superior, rótulo e cor.
# Cores do QEdu, do verde (menos distorção) ao vermelho (mais distorção).
# Com os cortes 15, 20 e 30, os 216 municípios com dados ficam em 38, 61, 83 e 34.
FAIXAS_MAPA = [
    (15, 'até 15%', '#047857'),
    (20, '15 a 20%', '#FBBF24'),
    (30, '20 a 30%', '#B45309'),
    (101, 'acima de 30%', '#B91C1C'),
]

# FIX: Issue: o mapa era pequeno e fixo; municípios menores ficavam difíceis de ver e de clicar.
# Altura inicial do mapa em pixels e limites do controle de tamanho na aba Mapa.
ALTURA_MAPA = 740
ALTURA_MAPA_MINIMA = 400
ALTURA_MAPA_MAXIMA = 1600
# FIX.

# Consistência com a taxa agregada registrada na fase 4 e limite usado na marcação.
CONSISTENCIA_FASE4 = 77.4
LIMITE_CONSISTENCIA_PP = 2

# Ano dos dados do INEP.
ANO_CENSO = 2025

# FIX: Issue: o painel não identificava o autor, a disciplina e o professor.
# Identificação do trabalho, mostrada na aba Sobre e no rodapé. Complete AUTOR com o nome completo, se quiser.
AUTOR = 'Osevaldo Farias'
DISCIPLINA = 'Tópicos Avançados em Computação Aplicada 1'
PROFESSOR = 'Prof. DSc Luciano Coutinho Reis'
# FIX.

# FIX: Issue: as taxas apareciam sem a matrícula, e as taxas extremas pareciam reais em turmas muito pequenas.
# Matriculados em cada ano, do 6º ao 9º, na mesma ordem das taxas, e o total dos anos finais.
COLUNAS_MATRICULA = ['QT_MAT_FUND_AF_6', 'QT_MAT_FUND_AF_7', 'QT_MAT_FUND_AF_8', 'QT_MAT_FUND_AF_9']
COLUNA_MATRICULA_TOTAL = 'QT_MAT_FUND_AF'
COLUNA_TAXA_AGREGADA = 'FUN_AF_CAT_0'

# Até este número de alunos no ano, um só aluno muda muito a taxa; a célula ganha fundo cinza.
LIMITE_POUCOS_ALUNOS = 5
# FIX.

# FIX: Issue: a silhueta ficava longe do grupo, e o grupo 3, pouco compacto, parecia tão firme quanto os outros.
# Silhueta média abaixo deste valor indica grupo pouco compacto, com muitas escolas perto de outro grupo.
SILHUETA_POUCO_COMPACTO = 0.10
# FIX.

# FIX: Issue: a tabela de detalhe abria com todas as colunas, inclusive as menos usadas.
# Colunas escondidas ao abrir a aba Escolas (detalhe); a caixa Mostrar todas as colunas as traz de volta.
# O CSV baixado traz todas as colunas, visíveis ou não.
COLUNAS_OCULTAS_DETALHE = ['observacao', 'maior_aumento_pp']
# FIX.

# FIX: Issue: faltava espaço entre as seções, e os blocos pareciam colados uns nos outros.
# Altura, em pixels, do espaço vazio entre as seções do painel.
ESPACO_SECAO = 18
# FIX.

# Por que uma escola cai em cada grupo, em linguagem simples.
# Os valores entre chaves vêm do grupos_fase4.csv.
TEXTOS_GRUPO = {
    'Grupo 1': 'Atraso baixo e estável. A taxa média vai de {t6}% no 6º ano a {t9}% no 9º ano. '
               'A escola cai aqui quando tem poucos alunos atrasados em todos os anos.',
    'Grupo 2': 'Pico no 7º ano. A taxa média sobe de {t6}% no 6º para {t7}% no 7º ano e recua até {t9}% no 9º. '
               'A escola cai aqui quando o atraso se concentra no meio da etapa.',
    'Grupo 3': 'Salto no 9º ano. A taxa média fica em {t8}% no 8º ano e chega a {t9}% no 9º. '
               'A escola cai aqui quando o atraso dispara no fim da etapa. {rurais}% das escolas do grupo são rurais.',
    'Grupo 4': 'Atraso alto em todos os anos. A taxa média passa de {t6}% no 6º para {t9}% no 9º ano. '
               'A escola cai aqui quando mais da metade dos alunos já está atrasada desde o 6º ano. '
               '{estaduais}% das escolas são estaduais, o maior peso entre os grupos.',
}

# Frase curta de cada grupo, mostrada nos cartões e usada no nome do grupo.
# FIX: Issue: os nomes dos grupos não seguiam os nomes oficiais da fase 4.
# TEXTOS_CURTOS = {
#     'Grupo 1': 'Baixa e estável',
#     'Grupo 2': 'Pico no 7º ano',
#     'Grupo 3': 'Salto no 9º ano',
#     'Grupo 4': 'Alta em todos os anos',
# }
TEXTOS_CURTOS = {
    'Grupo 1': 'Distorção baixa e estável',
    'Grupo 2': 'Pico no 7º ano',
    'Grupo 3': 'Salto no 9º ano',
    'Grupo 4': 'Distorção alta em todos os anos',
}
# FIX.

# FIX: Issue: os grupos apareciam como Grupo 1 a Grupo 4, sem dizer o que cada um agrupa.
# Nome de cada grupo no painel: o perfil em palavras e a sigla entre parênteses, como Baixa e estável (G1).
NOMES_GRUPO = {numero: '{} (G{})'.format(TEXTOS_CURTOS['Grupo {}'.format(numero)], numero) for numero in range(1, 5)}
SIGLAS_GRUPO = {NOMES_GRUPO[numero]: 'G{}'.format(numero) for numero in range(1, 5)}

# Troca as chaves Grupo 1 a Grupo 4 pelos nomes novos nos dicionários de cor e de texto.
CORES_GRUPO = {NOMES_GRUPO[int(chave.split()[1])]: valor for chave, valor in CORES_GRUPO.items()}
TEXTOS_GRUPO = {NOMES_GRUPO[int(chave.split()[1])]: valor for chave, valor in TEXTOS_GRUPO.items()}
TEXTOS_CURTOS = {NOMES_GRUPO[int(chave.split()[1])]: valor for chave, valor in TEXTOS_CURTOS.items()}
# FIX.

# Nomes legíveis dos atributos da regressão.
NOMES_ATRIBUTOS = {
    'indice_infraestrutura': 'Índice de infraestrutura',
    'porte_salas': 'Porte (número de salas)',
    'prop_salas_climatizadas': 'Proporção de salas climatizadas',
    'apoio_por_sala': 'Ambientes de apoio por sala',
    'equipamentos_por_sala': 'Equipamentos por sala',
}
TERMOS_ATRIBUTOS = {
    'indice_infraestrutura': 'infraestrutura',
    'porte_salas': 'salas',
    'prop_salas_climatizadas': 'salas climatizadas',
    'apoio_por_sala': 'ambientes de apoio por sala',
    'equipamentos_por_sala': 'equipamentos por sala',
}

# Variáveis que faltaram na regressão e onde buscá-las (critério de negócio 2).
VARIAVEIS_AUSENTES = [
    ('ATU', 'Média de alunos por turma', 'Tamanho das turmas',
     'INEP, Indicadores Educacionais: média de alunos por turma, por escola'),
    ('IRD', 'Indicador de Regularidade do Docente', 'Permanência dos professores na escola ao longo dos anos',
     'INEP, Indicadores Educacionais: regularidade do corpo docente, por escola'),
    ('AFD', 'Indicador de Adequação da Formação Docente', 'Professores com formação adequada à disciplina que lecionam',
     'INEP, Indicadores Educacionais: adequação da formação docente, por escola'),
    ('INSE', 'Indicador de Nível Socioeconômico', 'Contexto socioeconômico dos alunos',
     'INEP, resultados do Saeb: INSE por escola, edição mais recente'),
]

# Colunas e títulos da tabela de escolas.
# FIX: Issue: as taxas apareciam sem a matrícula, e as taxas extremas pareciam reais em turmas muito pequenas.
# FIX: Issue: o resíduo vinha no meio da tabela, perto das taxas, e podia ser lido como ordem de prioridade.
# FIX: Issue: a silhueta ficava longe do grupo, e o grupo 3, pouco compacto, parecia tão firme quanto os outros.
# TITULOS_TABELA = {
#     'CO_ENTIDADE': 'Código INEP',
#     'NO_ENTIDADE': 'Escola',
#     'NO_MUNICIPIO': 'Município',
#     'NO_DEPENDENCIA': 'Rede',
#     'NO_CATEGORIA': 'Localização',
#     'grupo_rotulo': 'Grupo',
#     'FUN_06_CAT_0': '6º',
#     'FUN_07_CAT_0': '7º',
#     'FUN_08_CAT_0': '8º',
#     'FUN_09_CAT_0': '9º',
#     'previsao_9ano': 'Previsão 9º (%)',
#     'residuo_9ano_pp': 'Resíduo 9º (p.p., auxiliar)',
#     'conferir_rotulo': 'Conferir',
#     'motivo_conferencia': 'Motivo da conferência',
#     'ano_maior_taxa': 'Ano de maior taxa',
#     'passagem_maior_aumento': 'Maior aumento',
#     'maior_aumento_pp': 'Aumento (p.p.)',
#     'silhueta_escola': 'Silhueta',
#     'fronteira': 'Fronteira',
#     'observacao': 'Observação',
# }
# Taxa e matrícula de cada ano lado a lado; o cabeçalho de cada par diz o ano.
TITULOS_TAXA_MATRICULA = {}
for coluna_taxa, coluna_matricula in zip(COLUNAS_TAXA, COLUNAS_MATRICULA):
    TITULOS_TAXA_MATRICULA[coluna_taxa] = 'Taxa (%)'
    TITULOS_TAXA_MATRICULA[coluna_matricula] = 'Alunos'
#.

# Grupos de colunas do Tabulator: um por ano, com a taxa e a matrícula.
GRUPOS_COLUNAS = {ano: [coluna_taxa, coluna_matricula]
                  for ano, coluna_taxa, coluna_matricula in zip(ANOS, COLUNAS_TAXA, COLUNAS_MATRICULA)}

# Grupo e silhueta juntos; taxas com a matrícula; conferência; e, por último, a previsão e o resíduo auxiliar.
TITULOS_TABELA = {
    'CO_ENTIDADE': 'Código INEP',
    'NO_ENTIDADE': 'Escola',
    'NO_MUNICIPIO': 'Município',
    'NO_DEPENDENCIA': 'Rede',
    'NO_CATEGORIA': 'Localização',
    'grupo_rotulo': 'Grupo',
    'silhueta_escola': 'Silhueta',
    'fronteira': 'Fronteira',
    **TITULOS_TAXA_MATRICULA,
    # FIX: Issue: a previsão do 9º ano ficava no fim da tabela, longe da taxa agregada do INEP.
    # 'FUN_AF_CAT_0': 'Agregada (%)',
    # Previsão do 9º ano ao lado da taxa agregada do INEP, para comparar as duas.
    'FUN_AF_CAT_0': 'Agregada INEP (%)',
    'previsao_9ano': 'Previsão 9º (%)',
    # FIX.
    'QT_MAT_FUND_AF': 'Alunos nos anos finais',
    'conferir_rotulo': 'Conferir',
    'motivo_conferencia': 'Motivo da conferência',
    'ano_maior_taxa': 'Ano de maior taxa',
    'passagem_maior_aumento': 'Maior aumento',
    'maior_aumento_pp': 'Aumento (p.p.)',
    'observacao': 'Observação',
    # FIX: Issue: a previsão do 9º ano ficava no fim da tabela, longe da taxa agregada do INEP.
    # 'previsao_9ano': 'Previsão 9º (%)',
    # FIX.
    'residuo_9ano_pp': 'Resíduo 9º (p.p., só sinal auxiliar)',
}
# FIX.
# FIX.
# FIX.

# Colunas e títulos da tabela da aba Grupos e escolas e da aba Município.
# O código INEP fica oculto e serve para localizar a escola clicada; o restante aparece na ficha.
TITULOS_ANALISE = {
    'CO_ENTIDADE': 'Código INEP',
    'NO_ENTIDADE': 'Escola',
    'NO_MUNICIPIO': 'Município',
    'NO_DEPENDENCIA': 'Rede',
    'NO_CATEGORIA': 'Localização',
    'grupo_rotulo': 'Grupo',
    # FIX: Issue: as taxas apareciam sem a matrícula, e as taxas extremas pareciam reais em turmas muito pequenas.
    # FIX: Issue: a silhueta ficava longe do grupo, e o grupo 3, pouco compacto, parecia tão firme quanto os outros.
    # 'FUN_06_CAT_0': '6º',
    # 'FUN_07_CAT_0': '7º',
    # 'FUN_08_CAT_0': '8º',
    # 'FUN_09_CAT_0': '9º',
    # 'silhueta_escola': 'Silhueta',
    'silhueta_escola': 'Silhueta',
    **TITULOS_TAXA_MATRICULA,
    # FIX.
    # FIX.
    'conferir_rotulo': 'Conferir',
}

# FIX: Issue: na aba Grupos e escolas, as taxas e os alunos ficavam fora da tela e era preciso rolar a tabela para o lado.
# Tabela enxuta da aba Grupos e escolas na versão servida: sem as taxas e os alunos de cada série,
# que aparecem abaixo da tabela quando uma escola é selecionada.
COLUNAS_SERIES = COLUNAS_TAXA + COLUNAS_MATRICULA
TITULOS_ANALISE_ENXUTA = {coluna: titulo for coluna, titulo in TITULOS_ANALISE.items() if coluna not in COLUNAS_SERIES}
# FIX.

# Colunas e títulos da lista de perfis incompletos.
TITULOS_INCOMPLETOS = {
    'CO_ENTIDADE': 'Código INEP',
    'NO_ENTIDADE': 'Escola',
    'NO_MUNICIPIO': 'Município',
    'NO_DEPENDENCIA': 'Rede',
    'NO_CATEGORIA': 'Localização',
    'padrao_ausencia': 'Padrão',
    'padrao_descricao': 'O que falta',
    # FIX: Issue: as taxas apareciam sem a matrícula, e as taxas extremas pareciam reais em turmas muito pequenas.
    # 'FUN_06_CAT_0': '6º',
    # 'FUN_07_CAT_0': '7º',
    # 'FUN_08_CAT_0': '8º',
    # 'FUN_09_CAT_0': '9º',
    **TITULOS_TAXA_MATRICULA,
    # FIX.
}

# Estilos dos blocos em HTML do painel, com a paleta e a fonte do painel.
CSS_PAINEL = """
:host { font-family: Nunito, 'Segoe UI', Roboto, sans-serif; color: #111827; }
.cabecalho-sobre { font-size: 11px; letter-spacing: .06em; text-transform: uppercase; color: #2563EB; font-weight: 700; }
.cabecalho-recorte { font-size: 14px; color: #9CA3AF; margin-top: 2px; }
.cartoes { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; }
.cartao { background: #ffffff; border: 1px solid #E5E7EB; border-radius: 14px; padding: 14px 16px; }
.cartao-rotulo { font-size: 13px; color: #4B5563; }
.cartao-valor { font-size: 30px; font-weight: 800; margin: 4px 0; }
.cartao-detalhe { font-size: 12px; color: #4B5563; line-height: 1.55; }
.cartao-titulo { font-size: 15px; font-weight: 700; display: flex; flex-wrap: wrap; justify-content: space-between; gap: 2px 8px; color: #1E3A8A; }
.cartao-texto { font-size: 13px; color: #4B5563; line-height: 1.5; margin: 6px 0; }
.marca { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 6px; vertical-align: middle; }
.quadro { border-collapse: collapse; width: 100%; font-size: 13px; }
.quadro th { font-size: 11px; color: #4B5563; font-weight: 700; border-bottom: 1px solid #E5E7EB; padding: 6px 8px; }
.quadro td { border-bottom: 1px solid #F3F4F6; padding: 6px 8px; color: #111827; vertical-align: top; }
.titulo-secao { font-size: 16px; font-weight: 800; color: #1E3A8A; margin: 6px 0 2px; }
.texto { font-size: 13px; color: #4B5563; line-height: 1.55; }
.nota { font-size: 12px; color: #9CA3AF; line-height: 1.5; }
.selo-fronteira { background: #fde2c8; color: #7a3405; border-radius: 999px; padding: 1px 8px; font-weight: 700; }
.ficha { background: #ffffff; border: 1px solid #E5E7EB; border-radius: 14px; padding: 12px 14px; }
.ficha-nome { font-size: 15px; font-weight: 800; color: #1E3A8A; }
.ficha-linha { font-size: 12px; color: #4B5563; margin-top: 4px; line-height: 1.5; }
.taxa { display: inline-block; min-width: 46px; text-align: center; border-radius: 6px; padding: 2px 4px; margin-right: 4px; font-size: 12px; }
.selo-conferir { background: #FEF3C7; color: #92400E; border-radius: 999px; padding: 1px 8px; font-weight: 700; }
.rodape { font-size: 12px; color: #9CA3AF; border-top: 1px solid #E5E7EB; padding-top: 8px; margin-top: 8px; }
.alerta-versao { color: #B91C1C; font-weight: 700; }
"""

# Todos os tamanhos saem de TAMANHO_FONTE, inclusive os blocos em HTML; basta mudar este número.
# FIX: Issue: a fonte base de 21 px deixava números e textos grandes demais e a tela carregada.
# TAMANHO_FONTE = 21
# Para a projeção na apresentação, volte a 21; todo o painel acompanha.
TAMANHO_FONTE = 18
# FIX.

# Proporção de cada bloco em relação ao tamanho base.
PROPORCOES_FONTE = [
    (':host', 1.0), ('.cabecalho-sobre', 0.81), ('.cabecalho-recorte', 1.0),
    ('.cartao-rotulo', 0.94), ('.cartao-valor', 2.25), ('.cartao-detalhe', 0.88),
    ('.cartao-titulo', 1.12), ('.cartao-texto', 0.94), ('.quadro', 0.94), ('.quadro th', 0.81),
    ('.titulo-secao', 1.19), ('.texto', 1.0), ('.nota', 0.88), ('.rodape', 0.88),
    ('.ficha-nome', 1.19), ('.ficha-linha', 0.94), ('.taxa', 0.94),
    ('.grafico-titulo', 1.12), ('.grafico-subtitulo', 0.88), ('.grafico-legenda', 0.88),
    ('.titulo-painel', 1.9), ('.subtitulo-painel', 0.94), ('.numero-grande', 2.6),
    ('.mini-rotulo', 0.75), ('.mini-valor', 1.12), ('.fonte-cartao', 0.75), ('.trilha', 0.94),
]

# Gera as regras de tamanho a partir das proporções.
for seletor, proporcao in PROPORCOES_FONTE:
    CSS_PAINEL += '{} {{ font-size: {}px; }}\n'.format(seletor, round(TAMANHO_FONTE * proporcao))
#.

# Regras dos cabeçalhos dos gráficos, escritos em HTML acima de cada figura.
CSS_PAINEL += """
.taxa { min-width: 3.4em; }
.marca { width: 0.75em; height: 0.75em; }
.grafico-titulo { font-weight: 800; color: #1E3A8A; line-height: 1.3; }
.grafico-subtitulo { color: #9CA3AF; margin-top: 2px; line-height: 1.35; }
.grafico-legenda { display: flex; flex-wrap: wrap; gap: 4px 18px; margin-top: 6px; color: #4B5563; }
.legenda-item { display: inline-flex; align-items: center; white-space: nowrap; }
.legenda-tracejado { display: inline-block; width: 1.6em; border-top: 3px dashed; margin-right: 6px; }
"""

# Estilos de blocos de explicação, cartões enxutos e indicadores da ficha da escola.
CSS_PAINEL += """
.explicacao { background: #EFF6FF; border-radius: 10px; padding: 8px 12px;
              color: #4B5563; line-height: 1.5; font-size: 0.88em; }
.cartao-curto { font-weight: 600; color: #4B5563; margin-top: 4px; }
.ficha-topo { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 12px; }
.selo-grupo { border-radius: 999px; padding: 2px 10px; font-weight: 700; font-size: 0.9em; white-space: nowrap; }
.indicadores { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }
.indicador { border-radius: 10px; padding: 4px 12px; text-align: center; background: #EFF6FF; }
.indicador-rotulo { font-size: 0.72em; opacity: 0.85; }
.indicador-valor { font-weight: 800; }
[title] { cursor: help; }
"""

# FIX: Issue: os grupos apareciam como Grupo 1 a Grupo 4, sem dizer o que cada um agrupa.
# Ícone de interrogação que abre, com um clique, a descrição do grupo logo abaixo do nome.
CSS_PAINEL += """
.ajuda > summary { list-style: none; cursor: pointer; }
.ajuda > summary::-webkit-details-marker { display: none; }
.ajuda-icone { display: inline-flex; align-items: center; justify-content: center; width: 1.25em; height: 1.25em;
               border-radius: 50%; border: 1.5px solid #2563EB; color: #2563EB; font-size: 0.75em; font-weight: 800;
               margin-left: 6px; vertical-align: middle; }
.ajuda[open] .ajuda-icone { background: #2563EB; color: #ffffff; }
.ajuda-texto { background: #EFF6FF; border-radius: 10px; padding: 8px 12px; margin-top: 6px; color: #4B5563;
               font-weight: 400; line-height: 1.5; font-size: 0.85em; }
"""
# FIX.

# FIX: Issue: as taxas apareciam sem a matrícula, e as taxas extremas pareciam reais em turmas muito pequenas.
# Linha de alunos sob cada taxa da ficha e aviso de grupo pouco compacto nos cartões.
CSS_PAINEL += """
.indicador-rodape { font-size: 0.72em; opacity: 0.85; }
.aviso-compacto { color: #92400E; background: #FEF3C7; border-radius: 8px; padding: 4px 8px; margin-top: 6px;
                  font-size: 0.82em; line-height: 1.4; }
"""
# FIX.

# Estilos no padrão do QEdu: título grande, card do município,
# números em destaque, mini-cartões, trilha de navegação e fonte no pé de cada cartão.
CSS_PAINEL += """
.titulo-painel { font-weight: 800; color: #1E3A8A; line-height: 1.15; }
.subtitulo-painel { color: #9CA3AF; margin-top: 4px; }
.cartao-metrica { background: #EFF6FF; border: none; }
.cartao-metrica .cartao-valor { color: #1E3A8A; }
.card-municipio { background: #ffffff; border: 1px solid #E5E7EB; border-radius: 16px; padding: 16px 18px; }
.card-cabeca { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }
.card-nome { font-weight: 800; color: #1E3A8A; font-size: 1.15em; }
.card-recorte { color: #2563EB; font-size: 0.82em; margin-top: 2px; }
.numero-grande { font-weight: 800; color: #1E3A8A; line-height: 1.1; margin-top: 10px; }
.barra-grupos { display: flex; height: 12px; border-radius: 999px; overflow: hidden; background: #EFF6FF; margin: 10px 0 6px; }
.minis { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; margin-top: 10px; }
.mini { background: #EFF6FF; border-radius: 10px; padding: 6px 4px; text-align: center; }
.mini-rotulo { color: #4B5563; }
.mini-valor { font-weight: 800; color: #1E3A8A; }
.fonte-cartao { color: #9CA3AF; text-align: right; margin-top: 10px; }
.trilha { display: flex; gap: 10px; align-items: center; color: #4B5563; }
.trilha-item { border: 1px solid #E5E7EB; border-radius: 999px; padding: 2px 12px; background: #ffffff; }
.trilha-atual { font-weight: 800; color: #1E3A8A; }
.legenda-mapa { display: flex; flex-wrap: wrap; gap: 6px 18px; color: #4B5563; margin-top: 4px; }
.pilula-indicador { display: inline-block; border: 1px solid #E5E7EB; border-radius: 999px; padding: 4px 16px;
                    background: #ffffff; font-weight: 800; color: #1E3A8A; }
"""

# FIX: Issue: faltava espaço entre as seções, e os blocos pareciam colados uns nos outros.
# Mais espaço entre e dentro dos cartões, linhas um pouco mais altas e o selo pequeno de grupo pouco compacto.
CSS_PAINEL += """
.cartoes { gap: 16px; }
.cartao { padding: 16px 20px; }
.card-municipio { padding: 18px 22px; }
.ficha { padding: 14px 18px; }
.texto, .cartao-detalhe { line-height: 1.6; }
.selo-compacto { background: #FEF3C7; color: #92400E; border-radius: 999px; padding: 1px 8px; font-weight: 700;
                 font-size: 0.82em; margin-left: 6px; white-space: nowrap; }
"""
# FIX.

# FIX: Issue: os cartões das séries eram pequenos, e a taxa e os alunos de cada ano pouco se destacavam.
# Cartões das séries abaixo da tabela: cinco colunas que dividem a largura por igual.
# A taxa acompanha a largura do próprio cartão (24cqi), entre 1 e 1,6 vez a fonte base; até 100,0% cabe sem vazar.
CSS_PAINEL += """
.series { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 10px; margin-top: 8px; }
.serie { background: #ffffff; border: 1px solid #E5E7EB; border-radius: 12px; padding: 10px 12px; min-width: 0; overflow: hidden;
         container-type: inline-size; }
.serie-total { background: #EFF6FF; border: none; }
.serie-ano { font-weight: 800; color: #2563EB; font-size: 0.95em; white-space: nowrap; }
.serie-taxa { font-weight: 800; color: #111827; font-size: clamp(1em, 24cqi, 1.6em); line-height: 1.15; margin-top: 4px;
              white-space: nowrap; overflow: hidden; }
.serie-ausente { color: #9CA3AF; font-style: italic; font-weight: 600; }
.serie-barra { height: 8px; border-radius: 4px; background: #EFF6FF; margin: 8px 0; overflow: hidden; }
.serie-barra > div { height: 8px; border-radius: 4px; background: #338ced; }
.serie-sem-barra { background: transparent; }
.serie-alunos { color: #4B5563; font-size: 0.9em; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.serie-poucos { color: #6B7280; font-style: italic; }
.serie-total .serie-alunos { white-space: normal; line-height: 1.2; }
"""
# FIX.

# FIX: Issue: os cartões das séries não traziam o ícone dos alunos da prévia escolhida  (modelo A).
# Ícone do tamanho do texto, alinhado à linha, com um pequeno espaço antes do número.
CSS_PAINEL += """
.icone-alunos { width: 1.05em; height: 1.05em; vertical-align: -0.17em; margin-right: 5px; }
.serie-alunos { white-space: normal; line-height: 1.3; }
.alunos-numero { white-space: nowrap; }
"""
# FIX.

# FIX: Issue: não havia onde ver quantos alunos estão com distorção em cada grupo.
# Linha da estimativa nos cartões dos grupos, com o número em azul-marinho.
CSS_PAINEL += """
.cartao-alunos { margin-top: 6px; color: #4B5563; line-height: 1.4; }
.cartao-alunos b { color: #1E3A8A; font-weight: 800; }
"""
# FIX.

# FIX: Issue: o cartão Anos finais mostrava só o total de alunos, sem a taxa agregada do INEP para comparar com as séries.
# No cartão de fundo azul-claro, a barra ganha trilho branco para continuar visível.
CSS_PAINEL += """
.serie-total .serie-barra { background: #ffffff; }
"""
# FIX.

# Estilo aplicado dentro de cada widget, tabela e conjunto de abas do Panel.
CSS_COMPONENTE = ':host, :host * {{ font-size: {}px; font-family: {}; }}'.format(TAMANHO_FONTE - 1, FAMILIA_FONTE)
CSS_ABAS = (':host .bk-tab {{ font-size: {}px; padding: 6px 14px; font-family: {}; color: #4B5563; }}'
            ':host .bk-tab.bk-active {{ color: #1E3A8A; font-weight: 800; }}').format(TAMANHO_FONTE + 1, FAMILIA_FONTE)

# Estilo dos filtros em pílula, como os seletores do QEdu.
CSS_FILTRO = CSS_COMPONENTE + """
:host select.bk-input, :host input.bk-input { border-radius: 999px; border: 1px solid #D1D5DB; background: #ffffff;
                                              padding: 6px 16px; color: #1E3A8A; }
:host .choices__inner { border-radius: 22px; border: 1px solid #D1D5DB; background: #ffffff; }
:host label { color: #4B5563; }
"""

# Proporção entre o tamanho atual e o tamanho de referência (16 px), usada nas alturas dos gráficos.
ESCALA_FONTE = TAMANHO_FONTE / 16

# Rotina que calcula o hash MD5 de um arquivo, lendo em blocos.
def calcular_md5(caminho):
    md5 = hashlib.md5()
    with open(caminho, 'rb') as arquivo:
        for bloco in iter(lambda: arquivo.read(65536), b''):
            md5.update(bloco)
    #.
    return md5.hexdigest()
#.

# Rotina que lê as bases da fase 4 e confere o MD5 de cada uma com o hashes_fase4.json.
# Devolve um dicionário com as tabelas, o quadro de conferência e a versão da base principal.
def ler_bases(pasta):
    # Lê os hashes registrados na fase 4.
    with open(os.path.join(pasta, ARQUIVO_HASHES), encoding='utf-8') as arquivo:
        hashes = json.load(arquivo)
    #.

    # Lê cada base e compara o MD5 calculado com o registrado.
    bases = {}
    conferencia = []
    for chave, nome in ARQUIVOS_FASE4.items():
        caminho = os.path.join(pasta, nome)
        tipos = {'padrao_ausencia': str} if chave == 'escolas' else None
        bases[chave] = pd.read_csv(caminho, dtype=tipos)
        md5 = calcular_md5(caminho)
        conferencia.append({'arquivo': nome, 'md5_calculado': md5,
                            'md5_fase4': hashes.get(nome, ''), 'confere': md5 == hashes.get(nome, '')})
    #.

    # Guarda o quadro de conferência e a versão da base principal.
    bases['hashes'] = pd.DataFrame(conferencia)
    linha_principal = bases['hashes'].set_index('arquivo').loc[ARQUIVOS_FASE4['escolas']]
    bases['versao'] = linha_principal['md5_calculado']
    bases['versao_confere'] = bool(linha_principal['confere'])
    return bases
#.

# Rotina que lê a malha dos municípios do Maranhão.
# Na primeira execução baixa a malha do IBGE e a grava na pasta de saídas; depois lê o arquivo local.
# Sem internet e sem o arquivo, devolve None e o painel mostra um aviso no lugar do mapa.
def ler_malha(pasta):
    caminho = os.path.join(pasta, ARQUIVO_MALHA)

    # Baixa e grava a malha quando o arquivo ainda não existe.
    if not os.path.exists(caminho):
        try:
            os.makedirs(pasta, exist_ok=True)
            with urllib.request.urlopen(URL_MALHA, timeout=60) as resposta:
                conteudo = resposta.read().decode('utf-8')
            with open(caminho, 'w', encoding='utf-8') as arquivo:
                arquivo.write(conteudo)
        except Exception as erro:
            print('Não foi possível baixar a malha do IBGE: {}'.format(erro))
            return None
        #.
    #.

    # Lê a malha gravada e confere se há um município por feição.
    with open(caminho, encoding='utf-8') as arquivo:
        malha = json.load(arquivo)
    #.
    print('Malha dos municípios lida: {} feições.'.format(len(malha.get('features', []))))
    # FIX: Issue: o mapa saía todo vermelho; os anéis do IBGE estão no sentido contrário ao que o Plotly espera.
    # return malha
    return orientar_malha(malha)
    # FIX.
#.

# Rotina que calcula a área com sinal de um anel de coordenadas (fórmula do laço).
# Valor positivo indica sentido anti-horário; valor negativo, sentido horário.
def area_anel(anel):
    area = 0.0
    for (x1, y1), (x2, y2) in zip(anel[:-1], anel[1:]):
        area += x1 * y2 - x2 * y1
    #.
    return area / 2
#.

# Rotina que acerta o sentido dos anéis da malha para o Plotly.
# O Plotly desenha os mapas com o d3-geo, que espera o contorno externo no sentido horário e os buracos
# no anti-horário. A malha do IBGE segue a norma GeoJSON, no sentido contrário; sem a correção,
# cada município vira o globo inteiro menos ele, e a cor da última faixa cobre todo o quadro.
def orientar_malha(malha):
    for feicao in malha['features']:
        geometria = feicao['geometry']
        poligonos = geometria['coordinates'] if geometria['type'] == 'MultiPolygon' else [geometria['coordinates']]

        # O primeiro anel de cada polígono é o contorno externo; os demais são buracos.
        for poligono in poligonos:
            for posicao, anel in enumerate(poligono):
                if (area_anel(anel) > 0) == (posicao == 0):
                    anel.reverse()
    #.
    return malha
#.

# Rotina que corrige o padrão de ausência gravado como número na fase 4.
# O valor 111.0 volta a ser 0111, com quatro dígitos do 6º ao 9º ano.
def corrigir_padrao(valor):
    if pd.isna(valor) or str(valor).strip() == '':
        return ''
    #.
    texto = str(valor).strip()
    if texto.endswith('.0'):
        texto = texto[:-2]
    #.
    return texto.zfill(4)
#.

# Rotina que junta uma lista de anos em português: 6º, 7º e 9º.
def juntar_anos(anos):
    if len(anos) == 1:
        return anos[0]
    #.
    return '{} e o {}'.format(', o '.join(anos[:-1]), anos[-1])
#.

# Rotina que explica o padrão de ausência em palavras.
# Cada dígito vale para um ano, do 6º ao 9º: 1 indica taxa publicada e 0 indica taxa ausente.
def descrever_padrao(padrao):
    if len(padrao) != 4:
        return ''
    #.
    publicados = [ANOS_CURTOS[i] for i, digito in enumerate(padrao) if digito == '1']
    ausentes = [ANOS_CURTOS[i] for i, digito in enumerate(padrao) if digito == '0']
    if not publicados:
        return 'nenhuma taxa publicada'
    #.
    if len(ausentes) == 1:
        return 'sem o {} ano'.format(ausentes[0])
    #.
    return 'só o {} ano'.format(juntar_anos(publicados))
#.

# Rotina que prepara a base de escolas para o painel.
# Acrescenta rótulos legíveis sem alterar as colunas da fase 4.
def preparar_escolas(escolas):
    tabela = escolas.copy()

    # Devolve os quatro dígitos ao padrão de ausência e o explica em palavras.
    tabela['padrao_ausencia'] = tabela['padrao_ausencia'].map(corrigir_padrao)
    tabela['padrao_descricao'] = tabela['padrao_ausencia'].map(descrever_padrao)

    # Rótulo do grupo, com as escolas de perfil incompleto à parte.
    tabela['grupo_rotulo'] = tabela['grupo'].map(
        # FIX: Issue: os grupos apareciam como Grupo 1 a Grupo 4, sem dizer o que cada um agrupa.
        # lambda grupo: 'Grupo {}'.format(int(grupo)) if pd.notna(grupo) else SEM_GRUPO)
        lambda grupo: NOMES_GRUPO[int(grupo)] if pd.notna(grupo) else SEM_GRUPO)
        # FIX.

    # Escolas de fronteira têm silhueta negativa.
    tabela['fronteira'] = np.where(tabela['silhueta_escola'] < 0, 'fronteira', '')

    # FIX: Issue: células sem valor apareciam como NaN na tabela, sem dizer por que o dado falta.
    # Ano de maior taxa e passagem com maior aumento só existem no perfil completo.
    # Nas incompletas, o texto diz o motivo da falta e vira uma opção a mais no filtro do cabeçalho.
    for coluna in ['ano_maior_taxa', 'passagem_maior_aumento']:
        tabela[coluna] = tabela[coluna].fillna(TEXTO_PERFIL_INCOMPLETO)
    #.
    # FIX.

    # Marcação de conferência e observação das escolas federais.
    tabela['conferir'] = tabela['conferir'].astype(bool)
    tabela['conferir_rotulo'] = np.where(tabela['conferir'], 'sim', 'não')
    tabela['motivo_conferencia'] = tabela['motivo_conferencia'].fillna('')
    tabela['observacao'] = np.where(tabela['escola_federal'].astype(bool), 'Escola federal, só comparação', '')

    # Código do município em texto, no mesmo formato da malha do IBGE (sete dígitos).
    tabela['codigo_municipio'] = tabela['CO_MUNICIPIO'].astype('int64').astype(str)

    # FIX: Issue: as taxas apareciam sem a matrícula, e as taxas extremas pareciam reais em turmas muito pequenas.
    # Matrículas como números inteiros, para a tabela e a ficha.
    for coluna in COLUNAS_MATRICULA + [COLUNA_MATRICULA_TOTAL]:
        tabela[coluna] = tabela[coluna].fillna(0).astype(int)
    #.
    # FIX.
    return tabela
#.

# Rotina que recalcula a consistência com a taxa agregada nas escolas de perfil completo.
# Conta a parcela de escolas com a média das quatro taxas a até 2 p.p. da taxa agregada.
def calcular_consistencia(escolas):
    completas = escolas[escolas['situacao_perfil'] == 'completo']
    # FIX: Issue: a consistência era recalculada sem arredondar a diferença e dava 77,3% em vez de 77,4%.
    # diferenca = (completas[COLUNAS_TAXA].mean(axis=1) - completas['FUN_AF_CAT_0']).abs()
    # Arredonda a diferença para 2 casas antes de comparar com o limite, como na fase 4.
    diferenca = (completas[COLUNAS_TAXA].mean(axis=1) - completas['FUN_AF_CAT_0']).abs().round(2)
    # FIX.
    return 100 * (diferenca <= LIMITE_CONSISTENCIA_PP).mean()
#.

# FIX: Issue: as taxas apareciam sem a matrícula, e as taxas extremas pareciam reais em turmas muito pequenas.
# Rotina que resume as escolas com o 9º ano em 0% ou 100%.
# Devolve quantas são e a mediana de alunos no 9º ano, que mostra o peso das turmas pequenas.
def resumir_extremos(escolas):
    extremas = escolas[escolas['FUN_09_CAT_0'].isin([0, 100])]
    mediana = extremas['QT_MAT_FUND_AF_9'].median() if not extremas.empty else np.nan
    return len(extremas), mediana
#.

# Rotina que escreve uma mediana de alunos: inteira quando possível, com uma casa quando cai entre dois números.
def formatar_mediana(valor):
    if pd.isna(valor):
        return ''
    #.
    return formatar_decimal(valor, 0 if float(valor).is_integer() else 1)
#.
# FIX.

# Rotina que aplica os filtros do topo.
# Município vazio vale como todos; nos seletores, o valor vazio vale como todas as opções.
def filtrar(escolas, municipios, rede, local, grupo, situacao, so_conferir):
    filtro = pd.Series(True, index=escolas.index)
    if municipios:
        filtro &= escolas['NO_MUNICIPIO'].isin(municipios)
    #.
    criterios = [('NO_DEPENDENCIA', rede), ('NO_CATEGORIA', local),
                 ('grupo_rotulo', grupo), ('situacao_perfil', situacao)]
    for coluna, escolhido in criterios:
        if escolhido:
            filtro &= escolas[coluna] == escolhido
    #.
    if so_conferir:
        filtro &= escolas['conferir']
    #.
    return escolas[filtro]
#.

# Rotina que escreve um inteiro com ponto de milhar.
def formatar_inteiro(valor):
    return '{:,}'.format(int(valor)).replace(',', '.')
#.

# Rotina que escreve um decimal com vírgula.
def formatar_decimal(valor, casas=1):
    if pd.isna(valor):
        return ''
    #.
    return '{:.{}f}'.format(float(valor), casas).replace('.', ',')
#.

# Rotina que calcula uma porcentagem protegida contra divisão por zero.
def porcentagem(parte, total):
    return 100 * parte / total if total else 0.0
#.

# Rotina que cria um bloco HTML com os estilos do painel.
def html_pane(conteudo, **opcoes):
    return pn.pane.HTML(conteudo, stylesheets=[CSS_PAINEL], sizing_mode='stretch_width', **opcoes)
#.

# FIX: Issue: faltava espaço entre as seções, e os blocos pareciam colados uns nos outros.
# Rotina que cria o espaço vazio entre duas seções.
def espaco(altura=ESPACO_SECAO):
    return pn.Spacer(height=altura, sizing_mode='stretch_width')
#.
# FIX.

# Blocos de explicação da sessão atual. A Rotina montar_conteudo esvazia a lista
# e liga cada bloco à caixa Mostrar explicações da barra de filtros.
EXPLICACOES = []

# Rotina que cria um bloco de explicação, escondido até a caixa Mostrar explicações ser marcada.
def explicacao(conteudo):
    bloco = html_pane('<div class="explicacao">{}</div>'.format(conteudo), visible=False)
    EXPLICACOES.append(bloco)
    return bloco
#.

# Rotina que tira as marcas HTML de um texto, para usá-lo na dica ao passar o mouse.
def texto_simples(conteudo):
    return re.sub(r'<[^>]+>', '', conteudo).replace('"', "'")
#.

# Rotina que monta um quadro HTML simples a partir de linhas já formatadas.
def html_tabela(linhas, titulos, alinhamentos=None):
    alinhamentos = alinhamentos or ['left'] * len(titulos)
    cabecalho = ''.join('<th style="text-align:{};">{}</th>'.format(a, t) for a, t in zip(alinhamentos, titulos))
    corpo = ''
    for linha in linhas:
        celulas = ''.join('<td style="text-align:{};">{}</td>'.format(a, v) for a, v in zip(alinhamentos, linha))
        corpo += '<tr>{}</tr>'.format(celulas)
    #.
    return '<table class="quadro"><thead><tr>{}</tr></thead><tbody>{}</tbody></table>'.format(cabecalho, corpo)
#.

# Rotina que monta um cartão de indicador no estilo do QEdu: rótulo pequeno e número grande em azul-marinho.
def html_cartao(rotulo, valor, detalhe, cor=COR_TITULO):
    return ('<div class="cartao cartao-metrica"><div class="cartao-rotulo">{}</div>'
            '<div class="cartao-valor" style="color:{};">{}</div>'
            '<div class="cartao-detalhe">{}</div></div>').format(rotulo, cor, valor, detalhe)
#.

# FIX: Issue: os grupos apareciam como Grupo 1 a Grupo 4, sem dizer o que cada um agrupa.
# Rotina que escreve o nome do grupo com a marca colorida e o ícone de interrogação.
# Um clique no nome ou no ícone abre, logo abaixo, a descrição do grupo e o que ele agrupa.
def html_grupo_com_ajuda(rotulo, cor, descricao):
    return ('<details class="ajuda"><summary><b>{}{}</b><span class="ajuda-icone" title="O que este grupo agrupa">?</span>'
            '</summary><div class="ajuda-texto">{}</div></details>').format(html_marca(cor), rotulo, descricao)
#.
# FIX.

# Rotina que cria a marca colorida que acompanha o rótulo de um grupo.
def html_marca(cor):
    return '<span class="marca" style="background:{};"></span>'.format(cor)
#.

# Rotina que aplica o layout comum a todos os gráficos Plotly.
# Fonte Nunito, grade discreta e separador decimal com vírgula. Título, subtítulo e legenda ficam num
# cabeçalho em HTML acima da figura (Rotina pane_plotly); a figura guarda o título em meta.
def aplicar_layout(figura, titulo, titulo_y, altura=380, titulo_x=None):
    # Altura proporcional à fonte e margem de topo pequena, pois o título fica fora da figura.
    margem_topo = 16
    altura = round(altura * ESCALA_FONTE)
    figura.update_layout(
        meta=dict(titulo=titulo or ''),
        template='plotly_white',
        separators=',.',
        height=altura,
        margin=dict(l=60, r=round(90 * ESCALA_FONTE), t=margem_topo, b=50),
        font=dict(family=FAMILIA_FONTE, size=TAMANHO_FONTE - 1, color=COR_TEXTO_SECUNDARIO),
        hoverlabel=dict(bgcolor='#ffffff', font=dict(family=FAMILIA_FONTE, color=COR_TEXTO, size=TAMANHO_FONTE - 1)),
        barcornerradius=6,
    )
    figura.update_yaxes(title=titulo_y, gridcolor=COR_GRADE, zeroline=False)
    figura.update_xaxes(title=titulo_x, showgrid=False, linecolor=COR_GRADE)

    # Com fontes maiores, as margens dos eixos crescem sozinhas para não cortar os nomes.
    figura.update_annotations(font_size=TAMANHO_FONTE - 1)
    figura.update_xaxes(automargin=True)
    figura.update_yaxes(automargin=True)
    return figura
#.

# Rotina que devolve um gráfico vazio com uma mensagem, para filtros sem escolas.
def figura_vazia(titulo, mensagem):
    figura = go.Figure()
    figura.add_annotation(text=mensagem, showarrow=False, x=0.5, y=0.5, xref='paper', yref='paper',
                          font=dict(size=14, color=COR_TEXTO_SECUNDARIO))
    figura.update_xaxes(visible=False)
    figura.update_yaxes(visible=False)
    return aplicar_layout(figura, titulo, None)
#.

# Rotina que monta o cabeçalho em HTML de um gráfico: título, subtítulo e legenda.
# O título vem de aplicar_layout; as linhas depois de <br> viram subtítulo.
# Cada item da legenda é (nome, cor, tracejado).
def html_cabecalho_grafico(titulo, itens_legenda):
    partes = [parte for parte in titulo.split('<br>') if parte.strip()]
    principal = partes[0] if partes else ''
    subtitulo = ' '.join(parte.replace('<sup>', '').replace('</sup>', '') for parte in partes[1:])
    itens = ''
    for nome, cor, tracejado in itens_legenda:
        if tracejado:
            marca = '<span class="legenda-tracejado" style="border-top-color:{};"></span>'.format(cor)
        else:
            marca = html_marca(cor)
        itens += '<span class="legenda-item">{}{}</span>'.format(marca, nome)
    #.
    conteudo = '<div class="grafico-titulo">{}</div>'.format(principal)
    if subtitulo:
        conteudo += '<div class="grafico-subtitulo">{}</div>'.format(subtitulo)
    #.
    if itens:
        conteudo += '<div class="grafico-legenda">{}</div>'.format(itens)
    #.
    return conteudo
#.

# Rotina que lê da figura os itens da legenda: nome, cor e se a linha é tracejada.
def itens_legenda(figura):
    itens = []
    if figura.layout.showlegend is False:
        return itens
    #.
    for serie in figura.data:
        if serie.showlegend is False or not serie.name:
            continue
        linha = getattr(serie, 'line', None)
        cor = serie.marker.color if isinstance(serie.marker.color, str) else (linha.color if linha is not None else COR_NEUTRA)
        tracejado = linha is not None and linha.dash == 'dash'
        itens.append((serie.name, cor, tracejado))
    #.
    return itens
#.

# Rotina que exibe uma figura Plotly dentro do Panel, com o cabeçalho em HTML acima dela.
def pane_plotly(figura):
    meta = figura.layout.meta if isinstance(figura.layout.meta, dict) else {}
    cabecalho = html_cabecalho_grafico(meta.get('titulo', ''), itens_legenda(figura))
    figura.update_layout(showlegend=False)
    grafico = pn.pane.Plotly(figura, sizing_mode='stretch_width', config={'displaylogo': False, 'responsive': True})
    return pn.Column(html_pane(cabecalho, margin=(10, 10, 0, 10)), grafico, sizing_mode='stretch_width')
#.

# Rotina que monta o cabeçalho do painel no estilo do QEdu: título grande e recorte logo abaixo.
# FIX: Issue: o título se repetia no cabeçalho do modelo e no cabeçalho da página.
# def componente_cabecalho():
#     conteudo = ('<div class="cabecalho-sobre">Painel de apoio à correção de fluxo</div>'
#                 '<div class="titulo-painel">Distorção idade-série no Maranhão</div>'
#                 '<div class="subtitulo-painel">Anos finais do ensino fundamental, rede pública, '
#                 'Censo Escolar {} (INEP). Uma linha por escola, com o grupo atribuído na fase 4.</div>').format(ANO_CENSO)
#     return html_pane(conteudo)
# O título fica só na barra do modelo; aqui entra uma linha com o recorte.
def componente_cabecalho():
    conteudo = ('<div class="subtitulo-painel"><b>Maranhão</b>, anos finais do ensino fundamental, rede pública, '
                'Censo Escolar {} (INEP). Uma linha por escola, com o grupo atribuído na fase 4.</div>').format(ANO_CENSO)
    return html_pane(conteudo)
# FIX.
#.

# Rotina que monta os quatro cartões do cabeçalho a partir das escolas filtradas.
def componente_cartoes(escolas):
    total = len(escolas)
    por_rede = escolas['NO_DEPENDENCIA'].value_counts()
    agrupadas = escolas[escolas['grupo_rotulo'] != SEM_GRUPO]
    incompletas = int((escolas['situacao_perfil'] == 'incompleto').sum())
    conferir = int(escolas['conferir'].sum())

    # Cartão 1: total de escolas, por rede, e municípios.
    detalhe_rede = '{} municipais, {} estaduais e {} federais, em {} municípios'.format(
        formatar_inteiro(por_rede.get('Municipal', 0)), formatar_inteiro(por_rede.get('Estadual', 0)),
        formatar_inteiro(por_rede.get('Federal', 0)), formatar_inteiro(escolas['CO_MUNICIPIO'].nunique()))
    cartao_total = html_cartao('Escolas públicas com anos finais', formatar_inteiro(total), detalhe_rede)

    # FIX: Issue: o cartão dos grupos no topo repetia a silhueta, que já aparece na aba Grupos e escolas.
    # # Cartão 2: escolas por grupo, cada uma com a cor fixa do grupo.
    # linhas_grupo = []
    # for rotulo, cor in CORES_GRUPO.items():
    #     quantidade = int((agrupadas['grupo_rotulo'] == rotulo).sum())
    #     silhueta = agrupadas.loc[agrupadas['grupo_rotulo'] == rotulo, 'silhueta_escola'].mean()
    #     texto_silhueta = ', silhueta {}'.format(formatar_decimal(silhueta, 2)) if quantidade else ''
    #     linhas_grupo.append('{}{}: {}{}'.format(html_marca(cor), rotulo, formatar_inteiro(quantidade), texto_silhueta))
    # #.
    # cartao_grupos = html_cartao('Escolas agrupadas pelo perfil do 6º ao 9º', formatar_inteiro(len(agrupadas)),
    #                             '<br>'.join(linhas_grupo))
    # Cartão 2: escolas por grupo, na barra colorida com G1 a G4, a mesma do card do município.
    cartao_grupos = html_cartao('Escolas agrupadas pelo perfil do 6º ao 9º', formatar_inteiro(len(agrupadas)),
                                html_barra_grupos(escolas))
    # FIX.

    # Cartão 3: perfis incompletos, em quantidade e porcentagem.
    cartao_incompletos = html_cartao('Perfil incompleto, listadas à parte', formatar_inteiro(incompletas),
                                     '{}% do recorte, sem imputação'.format(formatar_decimal(porcentagem(incompletas, total))))

    # Cartão 4: escolas marcadas para conferência.
    cartao_conferir = html_cartao('Marcadas para conferência', formatar_inteiro(conferir),
                                  '{}% do recorte, revisar antes de agir'.format(formatar_decimal(porcentagem(conferir, total))),
                                  cor='#B45309')
    conteudo = '<div class="cartoes">{}{}{}{}</div>'.format(cartao_total, cartao_grupos, cartao_incompletos, cartao_conferir)
    return html_pane(conteudo)
#.

# Rotina que escreve, para cada grupo, por que uma escola cai nele, com os valores do grupos_fase4.csv.
def textos_grupos(grupos):
    textos = {}
    for _, linha in grupos.iterrows():
        # FIX: Issue: os grupos apareciam como Grupo 1 a Grupo 4, sem dizer o que cada um agrupa.
        # rotulo = 'Grupo {}'.format(int(linha['grupo']))
        rotulo = NOMES_GRUPO[int(linha['grupo'])]
        # FIX.
        valores = {'t6': formatar_decimal(linha['6º ano']), 't7': formatar_decimal(linha['7º ano']),
                   't8': formatar_decimal(linha['8º ano']), 't9': formatar_decimal(linha['9º ano']),
                   'rurais': formatar_decimal(linha['rurais_%']), 'estaduais': formatar_decimal(linha['estaduais_%'])}
        textos[rotulo] = TEXTOS_GRUPO[rotulo].format(**valores)
    #.
    return textos
#.

# FIX: Issue: não havia onde ver quantos alunos estão com distorção em cada grupo.
# Rotina que estima quantos alunos estão com distorção num conjunto de escolas.
# O INEP publica só a taxa; a estimativa soma, escola a escola, a taxa agregada vezes os alunos dos anos finais.
def estimar_alunos_distorcao(escolas):
    return float((escolas[COLUNA_TAXA_AGREGADA].fillna(0) * escolas[COLUNA_MATRICULA_TOTAL] / 100).sum())
#.

# Rotina que escreve uma estimativa arredondada para a dezena, com ponto de milhar, como 39.530.
# Abaixo de 10, arredonda para a unidade, para não escrever zero quando há alunos.
def formatar_estimativa(valor):
    return formatar_inteiro(round(valor, -1) if valor >= 10 else round(valor))
#.

# Texto da dica que explica a estimativa, repetido nos cartões e na aba Sobre.
DICA_ESTIMATIVA = ('Valor aproximado: o INEP publica só a taxa. A conta soma, escola a escola, a taxa agregada dos anos '
                   'finais vezes o número de alunos, e arredonda para a dezena.')
# FIX.

# Rotina que monta os cartões enxutos de cada grupo: cor, nome, quantidade e uma frase curta.
# A explicação completa e os números do grupo aparecem ao passar o mouse sobre o cartão.
# O grupo da escola selecionada ganha borda e fundo na cor do grupo.
def componente_cartoes_grupos(escolas, grupos, grupo_destaque=None):
    textos = textos_grupos(grupos)
    cartoes = []
    # FIX: Issue: não havia onde ver quantos alunos estão com distorção em cada grupo.
    # Total estimado de alunos com distorção no recorte filtrado, base da parcela de cada grupo.
    total_distorcao = estimar_alunos_distorcao(escolas)
    # FIX.
    for rotulo, cor in CORES_GRUPO.items():
        parte = escolas[escolas['grupo_rotulo'] == rotulo]

        # Dica ao passar o mouse: por que a escola cai no grupo e os números do filtro atual.
        dica = textos[rotulo]
        if not parte.empty:
            passagem = parte['passagem_maior_aumento'].value_counts()
            dica += ' Maior aumento mais comum: {} ({}% das escolas). Silhueta média {}; {} de fronteira.'.format(
                passagem.index[0], formatar_decimal(porcentagem(passagem.iloc[0], len(parte))),
                formatar_decimal(parte['silhueta_escola'].mean(), 2), formatar_inteiro((parte['silhueta_escola'] < 0).sum()))
        estilo = 'border:2px solid {0}; background:{0}14;'.format(cor) if rotulo == grupo_destaque else ''
        # FIX: Issue: os grupos apareciam como Grupo 1 a Grupo 4, sem dizer o que cada um agrupa.
        # cartoes.append(('<div class="cartao" style="{}" title="{}"><div class="cartao-titulo"><span>{}{}</span>'
        #                 '<span class="nota">{} escolas</span></div>'
        #                 '<div class="cartao-curto">{}</div></div>').format(
        #     estilo, texto_simples(dica), html_marca(cor), rotulo, formatar_inteiro(len(parte)), TEXTOS_CURTOS[rotulo]))
        # FIX: Issue: a silhueta ficava longe do grupo, e o grupo 3, pouco compacto, parecia tão firme quanto os outros.
        # cartoes.append(('<div class="cartao" style="{}"><div class="cartao-titulo">{}</div>'
        #                 '<div class="cartao-curto">{} escolas</div></div>').format(
        #     estilo, html_grupo_com_ajuda(rotulo, cor, dica), formatar_inteiro(len(parte))))
        # Silhueta média e parcela de escolas de fronteira junto da quantidade.
        silhueta = parte['silhueta_escola'].mean()
        detalhe = '{} escolas'.format(formatar_inteiro(len(parte)))
        if not parte.empty:
            detalhe += '; silhueta média {}, {}% de fronteira'.format(formatar_decimal(silhueta, 2), formatar_decimal(
                porcentagem((parte['silhueta_escola'] < 0).sum(), len(parte)), 0))

        # Grupo pouco compacto: o perfil médio vale como tendência, não como retrato de cada escola.
        aviso = ''
        # FIX: Issue: o aviso amarelo de grupo pouco compacto ocupava muito espaço no cartão.
        # if not parte.empty and silhueta < SILHUETA_POUCO_COMPACTO:
        #     aviso = ('<div class="aviso-compacto">Grupo pouco compacto: muitas escolas ficam perto de outro grupo. '
        #              'Leia o perfil médio como tendência e confira a silhueta de cada escola.</div>')
        # O aviso vira um selo pequeno ao lado da quantidade; o texto completo aparece ao passar o mouse.
        if not parte.empty and silhueta < SILHUETA_POUCO_COMPACTO:
            detalhe += ('<span class="selo-compacto" title="Muitas escolas ficam perto de outro grupo. Leia o perfil '
                        'médio como tendência e confira a silhueta de cada escola.">pouco compacto</span>')
        # FIX.
        # FIX: Issue: não havia onde ver quantos alunos estão com distorção em cada grupo.
        # cartoes.append(('<div class="cartao" style="{}"><div class="cartao-titulo">{}</div>'
        #                 '<div class="cartao-curto">{}</div>{}</div>').format(
        #     estilo, html_grupo_com_ajuda(rotulo, cor, dica), detalhe, aviso))
        # Linha com a estimativa de alunos com distorção e a parcela do recorte; o til e a dica sinalizam que é aproximado.
        linha_alunos = ''
        if not parte.empty:
            estimativa = estimar_alunos_distorcao(parte)
            # FIX: Issue: a estimativa usava o símbolo ~, fora do padrão do texto do painel.
            # linha_alunos = ('<div class="cartao-alunos" title="{}">{}<b>~{}</b> alunos com distorção '
            #                 '<span class="nota">(cerca de {}% do recorte, aproximado)</span></div>').format(
            linha_alunos = ('<div class="cartao-alunos" title="{}">{}cerca de <b>{}</b> alunos com distorção '
                            '<span class="nota">({}% do recorte, valor aproximado)</span></div>').format(
            # FIX.
                DICA_ESTIMATIVA, ICONE_ALUNOS, formatar_estimativa(estimativa),
                formatar_decimal(porcentagem(estimativa, total_distorcao)))
        cartoes.append(('<div class="cartao" style="{}"><div class="cartao-titulo">{}</div>'
                        '<div class="cartao-curto">{}</div>{}{}</div>').format(
            estilo, html_grupo_com_ajuda(rotulo, cor, dica), detalhe, linha_alunos, aviso))
        # FIX.
        # FIX.
        # FIX.
    #.
    return html_pane('<div class="cartoes">{}</div>'.format(''.join(cartoes)))
#.

# Rotina que desenha a taxa média do 6º ao 9º ano em cada grupo, com cor fixa por grupo.
# Com uma escola selecionada, o perfil dela entra tracejado e os outros grupos ficam esmaecidos.
# Com um município clicado no mapa, a média das escolas dele entra tracejada e os grupos
# sem escolas no município ficam esmaecidos.
# FIX: Issue: o gráfico dos grupos não mudava com o clique no município do mapa.
# def figura_perfis(escolas, escola=None, altura=420):
def figura_perfis(escolas, escola=None, altura=420, municipio=None):
# FIX.
    titulo = 'Taxa média de distorção do 6º ao 9º ano, por grupo'
    agrupadas = escolas[escolas['grupo_rotulo'] != SEM_GRUPO]
    if agrupadas.empty and escola is None:
        return figura_vazia(titulo, 'Nenhuma escola com grupo no filtro atual.')
    #.
    grupo_escola = None if escola is None else escola['grupo_rotulo']
    figura = go.Figure()
    # FIX: Issue: o gráfico dos grupos não mudava com o clique no município do mapa.
    tem_municipio = municipio is not None and not municipio.empty
    grupos_municipio = set(municipio['grupo_rotulo']) if tem_municipio else set()
    # FIX.

    # Linha de cada grupo; com escola selecionada, só o grupo dela fica em cor cheia.
    for rotulo, cor in CORES_GRUPO.items():
        parte = agrupadas[agrupadas['grupo_rotulo'] == rotulo]
        if parte.empty:
            continue
        medias = parte[COLUNAS_TAXA].mean().values
        opacidade = 1.0 if escola is None or rotulo == grupo_escola else 0.3
        # FIX: Issue: o gráfico dos grupos não mudava com o clique no município do mapa.
        if tem_municipio:
            opacidade = 1.0 if rotulo in grupos_municipio else 0.3
        # FIX.
        figura.add_trace(go.Scatter(
            x=ANOS, y=medias, mode='lines+markers', name=rotulo, opacity=opacidade,
            line=dict(color=cor, width=3), marker=dict(size=10, color=cor, line=dict(color='#ffffff', width=2)),
            customdata=[len(parte)] * len(ANOS),
            hovertemplate='<b>{}</b><br>%{{x}}: %{{y:.1f}}%<br>Escolas: %{{customdata}}<extra></extra>'.format(rotulo)))
        # FIX: Issue: os grupos apareciam como Grupo 1 a Grupo 4, sem dizer o que cada um agrupa.
        # figura.add_annotation(x=ANOS[-1], y=medias[-1], text=rotulo, showarrow=False, xanchor='left', xshift=12,
        # Só a sigla no fim da linha, para os nomes longos não se sobreporem; o nome completo está na legenda.
        figura.add_annotation(x=ANOS[-1], y=medias[-1], text=SIGLAS_GRUPO[rotulo], showarrow=False, xanchor='left', xshift=12,
                              font=dict(color=COR_TEXTO, size=12), opacity=opacidade)
        # FIX.
    #.

    # Perfil da escola selecionada, tracejado; anos sem taxa publicada ficam em branco.
    if escola is not None:
        valores = [escola[coluna] for coluna in COLUNAS_TAXA]
        nome = escola['NO_ENTIDADE']
        figura.add_trace(go.Scatter(
            x=ANOS, y=valores, mode='lines+markers', name='Escola selecionada', connectgaps=False,
            line=dict(color=COR_TEXTO, width=2, dash='dash'),
            marker=dict(size=11, symbol='diamond', color=COR_TEXTO, line=dict(color='#ffffff', width=2)),
            hovertemplate='<b>{}</b><br>%{{x}}: %{{y:.1f}}%<extra></extra>'.format(nome)))
        # FIX: Issue: os grupos apareciam como Grupo 1 a Grupo 4, sem dizer o que cada um agrupa.
        # titulo = '{}<br><sup>Tracejado: {} ({})</sup>'.format(titulo, nome, grupo_escola)
        titulo = '{}<br><sup>Tracejado: {}, {}</sup>'.format(titulo, nome, grupo_escola)
        # FIX.
    #.

    # FIX: Issue: o gráfico dos grupos não mudava com o clique no município do mapa.
    # Média das escolas do município clicado, tracejada em azul-marinho sobre as linhas dos grupos.
    if tem_municipio:
        nome_municipio = municipio['NO_MUNICIPIO'].iloc[0]
        figura.add_trace(go.Scatter(
            x=ANOS, y=municipio[COLUNAS_TAXA].mean().values, mode='lines+markers', name=nome_municipio,
            line=dict(color=COR_TITULO, width=3, dash='dash'),
            marker=dict(size=11, symbol='diamond', color=COR_TITULO, line=dict(color='#ffffff', width=2)),
            hovertemplate='<b>{}</b><br>%{{x}}: %{{y:.1f}}%<extra></extra>'.format(nome_municipio)))
        titulo = '{}<br><sup>Tracejado: média das {} escolas de {}; grupos ausentes no município ficam esmaecidos</sup>'.format(
            titulo, formatar_inteiro(len(municipio)), nome_municipio)
    #.
    # FIX.
    figura = aplicar_layout(figura, titulo, 'Taxa de distorção (%)', altura=altura)
    figura.update_yaxes(rangemode='tozero', ticksuffix='%')
    return figura
#.

# Rotina que desenha, em cada grupo, a parcela de escolas em cada categoria de uma coluna.
# Usada para o ano de maior taxa e para a passagem com maior aumento.
# Com uma escola selecionada, a barra do grupo e da categoria dela ganha contorno escuro.
def figura_distribuicao(escolas, coluna, categorias, titulo, titulo_x, escola=None, altura=380):
    agrupadas = escolas[escolas['grupo_rotulo'] != SEM_GRUPO]
    if agrupadas.empty:
        return figura_vazia(titulo, 'Nenhuma escola com grupo no filtro atual.')
    #.
    figura = go.Figure()
    for rotulo, cor in CORES_GRUPO.items():
        parte = agrupadas[agrupadas['grupo_rotulo'] == rotulo]
        if parte.empty:
            continue
        contagem = parte[coluna].value_counts().reindex(categorias, fill_value=0)

        # Contorno da barra da escola selecionada.
        cores_contorno = ['#ffffff'] * len(categorias)
        larguras = [2] * len(categorias)
        if escola is not None and escola['grupo_rotulo'] == rotulo and escola[coluna] in categorias:
            posicao = categorias.index(escola[coluna])
            cores_contorno[posicao] = COR_TEXTO
            larguras[posicao] = 3
        figura.add_trace(go.Bar(
            x=categorias, y=100 * contagem.values / len(parte), name=rotulo,
            marker=dict(color=cor, line=dict(color=cores_contorno, width=larguras)), customdata=contagem.values,
            hovertemplate='<b>{}</b><br>%{{x}}: %{{y:.1f}}% das escolas do grupo<br>Escolas: %{{customdata}}<extra></extra>'.format(rotulo)))
    #.

    # Subtítulo com a categoria da escola selecionada.
    if escola is not None and pd.notna(escola[coluna]) and escola[coluna] != '':
        # FIX: Issue: os grupos apareciam como Grupo 1 a Grupo 4, sem dizer o que cada um agrupa.
        # titulo = '{}<br><sup>Escola selecionada: {} ({}), barra contornada</sup>'.format(
        #     titulo, escola[coluna], escola['grupo_rotulo'])
        titulo = '{}<br><sup>Escola selecionada: {}, {}; barra contornada</sup>'.format(
            titulo, escola[coluna], escola['grupo_rotulo'])
        # FIX.
    #.
    figura = aplicar_layout(figura, titulo, '% das escolas do grupo', titulo_x=titulo_x, altura=altura)
    figura.update_layout(barmode='group', bargap=0.25, bargroupgap=0.08)
    figura.update_yaxes(rangemode='tozero', ticksuffix='%')
    return figura
#.

# Rotina que desenha quantas escolas há em cada padrão de ausência.
def figura_padroes(incompletas):
    titulo = 'Escolas fora do agrupamento por padrão de ausência'
    if incompletas.empty:
        return figura_vazia(titulo, 'Nenhuma escola com perfil incompleto no filtro atual.')
    #.
    contagem = incompletas.groupby(['padrao_ausencia', 'padrao_descricao']).size().reset_index(name='escolas')
    contagem = contagem.sort_values('escolas')
    rotulos = ['{}  {}'.format(p, d) for p, d in zip(contagem['padrao_ausencia'], contagem['padrao_descricao'])]
    figura = go.Figure(go.Bar(
        x=contagem['escolas'], y=rotulos, orientation='h', marker=dict(color=COR_TITULO),
        text=contagem['escolas'], textposition='outside',
        hovertemplate='%{y}<br>Escolas: %{x}<extra></extra>'))
    figura = aplicar_layout(figura, titulo, None, altura=max(300, 34 * len(contagem) + 110), titulo_x='Escolas')
    figura.update_layout(showlegend=False, margin=dict(l=210, r=40, t=16, b=50))
    figura.update_xaxes(showgrid=True, gridcolor=COR_GRADE)
    figura.update_yaxes(gridcolor='rgba(0,0,0,0)')
    return figura
#.

# Rotina que desenha os coeficientes padronizados, com a variação entre dobras.
def figura_coeficientes(coeficientes):
    tabela = coeficientes.sort_values('coef_medio_pp', ascending=False)
    nomes = [NOMES_ATRIBUTOS.get(a, a) for a in tabela['atributo']]
    figura = go.Figure(go.Bar(
        x=tabela['coef_medio_pp'], y=nomes, orientation='h', marker=dict(color=COR_ACAO),
        error_x=dict(type='data', array=tabela['coef_dp'], color=COR_TEXTO_SECUNDARIO, thickness=1.5, width=4),
        # O valor fica dentro da barra, junto do zero, longe da barra de variação.
        text=[formatar_decimal(v, 2) for v in tabela['coef_medio_pp']], textposition='inside',
        insidetextanchor='start', textfont=dict(color='#ffffff', size=TAMANHO_FONTE - 1), constraintext='none',
        customdata=tabela[['coef_dp', 'mesmo_sinal_%']].values,
        hovertemplate='%{y}<br>Coeficiente: %{x:.2f} p.p.<br>Desvio entre dobras: %{customdata[0]:.2f}'
                      '<br>Mesmo sinal em %{customdata[1]:.0f}% das dobras<extra></extra>'))
    # Margem direita proporcional à fonte, para o 0 e a ponta do eixo caberem.
    figura = aplicar_layout(figura, 'Associação de cada característica com a taxa do 9º ano', None, altura=340,
                            titulo_x='Variação na taxa do 9º ano (p.p.)')
    figura.update_layout(showlegend=False, margin=dict(l=230, r=round(40 * ESCALA_FONTE), t=16, b=60))
    figura.update_xaxes(showgrid=True, gridcolor=COR_GRADE, zeroline=True, zerolinecolor=COR_TEXTO_SECUNDARIO)
    figura.update_yaxes(gridcolor='rgba(0,0,0,0)')
    return figura
#.

# Rotina que confronta o erro da regressão com o do modelo trivial, em cada tipo de validação.
# Barras horizontais com o erro e o ganho sobre o trivial escritos ao lado de cada barra.
def figura_regressao(regressao):
    # Nomes legíveis dos modelos e dos tipos de validação.
    nomes_modelo = {'trivial': 'trivial (prevê a média)', 'linear': 'regressão',
                    'linear + rede + localização': 'regressão com rede e localização'}
    nomes_teste = {'repetida': 'Validação repetida', 'por município': 'Dobras por município'}
    tabela = regressao.copy()
    tabela['rotulo'] = ['{}<br>{}'.format(nomes_teste.get(t, t), nomes_modelo.get(m, m))
                        for t, m in zip(tabela['teste'], tabela['modelo'])]

    # Ganho de cada linha sobre o trivial do mesmo tipo de validação.
    trivial = tabela[tabela['modelo'] == 'trivial'].set_index('teste')['rmse']
    tabela['texto'] = [
        '{} p.p.'.format(formatar_decimal(rmse, 2)) if modelo == 'trivial' else
        '{} p.p. ({} a menos que o trivial)'.format(formatar_decimal(rmse, 2), formatar_decimal(trivial[teste] - rmse, 2))
        for teste, modelo, rmse in zip(tabela['teste'], tabela['modelo'], tabela['rmse'])]

    # Ordem de leitura: validação repetida primeiro, trivial antes das regressões.
    ordem_teste = list(dict.fromkeys(tabela['teste']))
    ordem_modelo = list(CORES_MODELO)
    tabela['ordem'] = [ordem_teste.index(t) * 10 + ordem_modelo.index(m) for t, m in zip(tabela['teste'], tabela['modelo'])]
    tabela = tabela.sort_values('ordem')

    # Uma série por modelo, para manter a cor fixa.
    figura = go.Figure()
    for modelo, cor in CORES_MODELO.items():
        parte = tabela[tabela['modelo'] == modelo]
        if parte.empty:
            continue
        figura.add_trace(go.Bar(
            x=parte['rmse'], y=parte['rotulo'], orientation='h', name=nomes_modelo.get(modelo, modelo).capitalize(),
            marker=dict(color=cor, line=dict(color='#ffffff', width=2)),
            text=parte['texto'], textposition='outside', cliponaxis=False,
            textfont=dict(color=COR_TEXTO, size=TAMANHO_FONTE - 1),
            customdata=parte[['rmse_dp', 'r2']].values,
            hovertemplate='%{y}<br><br>Erro médio: %{x:.2f} p.p.<br>Variação entre dobras: %{customdata[0]:.2f} p.p.'
                          '<br>R²: %{customdata[1]:.3f}<extra></extra>'))
    #.

    # Layout com o eixo nomeado como erro e espaço à direita para os textos.
    figura = aplicar_layout(figura, 'Quanto a previsão do 9º ano erra fora da amostra (menor é melhor)', None,
                            altura=70 * len(tabela) + 120, titulo_x='Erro médio da previsão (p.p.)')
    figura.update_layout(barmode='overlay', bargap=0.3, showlegend=False)
    figura.update_yaxes(categoryorder='array', categoryarray=list(tabela['rotulo'])[::-1], gridcolor='rgba(0,0,0,0)')
    figura.update_xaxes(range=[0, tabela['rmse'].max() * 1.9], showgrid=True, gridcolor=COR_GRADE)
    return figura
#.

# Rotina que devolve a posição da faixa do mapa para uma média, ou -1 quando não há média.
def faixa_mapa(media):
    if pd.isna(media):
        return -1
    #.
    for indice, (limite, _, _) in enumerate(FAIXAS_MAPA):
        if media < limite:
            return indice
    #.
    return len(FAIXAS_MAPA) - 1
#.

# Rotina que resume as escolas por município, para o mapa e o card.
# A média de cada escola usa as quatro taxas; a do município é a média simples das escolas
# com perfil completo, de modo que cada escola pesa o mesmo.
def resumir_municipios(escolas):
    completas = escolas[escolas['situacao_perfil'] == 'completo']
    media_escola = completas[COLUNAS_TAXA].mean(axis=1)

    # Contagens por município, sobre todas as escolas do filtro.
    resumo = escolas.groupby('codigo_municipio').agg(
        municipio=('NO_MUNICIPIO', 'first'), escolas=('CO_ENTIDADE', 'size'), conferir=('conferir', 'sum'))

    # Média e número de escolas com perfil completo.
    resumo['media'] = media_escola.groupby(completas['codigo_municipio']).mean()
    resumo['completas'] = completas.groupby('codigo_municipio').size()
    resumo['completas'] = resumo['completas'].fillna(0).astype(int)
    resumo['faixa'] = resumo['media'].map(faixa_mapa)
    return resumo
#.

# Rotina que desenha o mapa dos municípios, pintados pela faixa da média das quatro taxas.
# Todos os municípios entram numa camada cinza de base; por cima, uma camada por faixa.
# O município destacado ganha contorno azul-marinho.
# A altura vem do controle de tamanho; o zoom e o arrasto ficam guardados entre um clique e outro.
# FIX: Issue: o mapa era pequeno e fixo; municípios menores ficavam difíceis de ver e de clicar.
# def figura_mapa(escolas, malha, codigo_destacado=''):
def figura_mapa(escolas, malha, codigo_destacado='', altura=ALTURA_MAPA):
# FIX.
    resumo = resumir_municipios(escolas)
    codigos = [feicao['properties']['codarea'] for feicao in malha['features']]
    figura = go.Figure()

    # Camada de base, em cinza, para os municípios sem escolas no filtro atual.
    figura.add_trace(go.Choropleth(
        geojson=malha, featureidkey='properties.codarea', locations=codigos, z=[0] * len(codigos),
        colorscale=[[0, COR_SEM_DADO], [1, COR_SEM_DADO]], showscale=False,
        marker=dict(line=dict(color='#ffffff', width=0.6)),
        hovertemplate='Sem escolas com perfil completo no filtro atual<extra></extra>'))

    # Uma camada por faixa, com a cor fixa da faixa.
    for indice, (_, rotulo, cor) in enumerate(FAIXAS_MAPA):
        parte = resumo[resumo['faixa'] == indice]
        if parte.empty:
            continue
        # Valores já escritos em texto, com vírgula decimal, para a dica ao passar o mouse.
        dados = np.column_stack([parte['municipio'].astype(str), parte['media'].map(formatar_decimal),
                                 parte['escolas'].map(formatar_inteiro), parte['conferir'].map(formatar_inteiro)])
        figura.add_trace(go.Choropleth(
            geojson=malha, featureidkey='properties.codarea', locations=parte.index.tolist(), z=[indice] * len(parte),
            colorscale=[[0, cor], [1, cor]], showscale=False, name=rotulo,
            marker=dict(line=dict(color='#ffffff', width=0.6)), customdata=dados,
            hovertemplate='<b>%{customdata[0]}</b><br>Média das quatro taxas: %{customdata[1]}%'
                          '<br>Escolas: %{customdata[2]}<br>Para conferência: %{customdata[3]}<extra></extra>'))
    #.

    # Contorno do município clicado.
    if codigo_destacado in codigos:
        figura.add_trace(go.Choropleth(
            geojson=malha, featureidkey='properties.codarea', locations=[codigo_destacado], z=[0],
            colorscale=[[0, 'rgba(0,0,0,0)'], [1, 'rgba(0,0,0,0)']], showscale=False,
            marker=dict(line=dict(color=COR_TITULO, width=3)), hoverinfo='skip'))
    #.

    # FIX: Issue: o mapa era pequeno e fixo; municípios menores ficavam difíceis de ver e de clicar.
    # # Enquadra o estado, sem fundo de mapa e sem zoom pelo arrasto.
    # figura.update_geos(fitbounds='locations', visible=False, bgcolor='rgba(0,0,0,0)')
    # figura.update_layout(
    #     height=round(560 * ESCALA_FONTE), margin=dict(l=0, r=0, t=0, b=0), showlegend=False,
    #     separators=',.', paper_bgcolor='rgba(0,0,0,0)', dragmode=False,
    # Enquadra o estado sem fundo de mapa. O arrasto move o mapa e a roda do mouse aproxima;
    # uirevision mantém o zoom quando o mapa é redesenhado pelo clique ou pelos filtros.
    figura.update_geos(fitbounds='locations', visible=False, bgcolor='rgba(0,0,0,0)', uirevision='mapa')
    figura.update_layout(
        height=int(altura), margin=dict(l=0, r=0, t=0, b=0), showlegend=False,
        separators=',.', paper_bgcolor='rgba(0,0,0,0)', dragmode='pan', uirevision='mapa',
    # FIX.
        font=dict(family=FAMILIA_FONTE, size=TAMANHO_FONTE - 1, color=COR_TEXTO_SECUNDARIO),
        hoverlabel=dict(bgcolor='#ffffff', font=dict(family=FAMILIA_FONTE, color=COR_TEXTO, size=TAMANHO_FONTE - 1)))
    return figura
#.

# Rotina que monta a legenda do mapa, com as faixas e a nota sobre o cálculo.
# FIX: Issue: as notas de fonte repetidas em cada bloco poluíam a tela; a fonte fica só no rodapé.
# def html_legenda_mapa():
#     itens = ''.join('<span class="legenda-item">{}{}</span>'.format(html_marca(cor), rotulo)
#                     for _, rotulo, cor in FAIXAS_MAPA)
#     itens += '<span class="legenda-item">{}sem dado no filtro</span>'.format(html_marca(COR_SEM_DADO))
#     return ('<div class="legenda-mapa">{}</div>'
#             '<div class="nota" style="margin-top:6px;">Cada município recebe a média das quatro taxas (6º ao 9º ano) '
#             'das suas escolas com perfil completo. Verde indica pouca distorção e vermelho, muita.</div>'
#             '<div class="fonte-cartao">Fonte: INEP, Censo Escolar {}; malha municipal do IBGE</div>').format(itens, ANO_CENSO)
# A legenda fica só com as faixas; a nota sobre o cálculo vai para as explicações e a fonte, para o rodapé.
def html_legenda_mapa():
    itens = ''.join('<span class="legenda-item">{}{}</span>'.format(html_marca(cor), rotulo)
                    for _, rotulo, cor in FAIXAS_MAPA)
    itens += '<span class="legenda-item">{}sem dado no filtro</span>'.format(html_marca(COR_SEM_DADO))
    return '<div class="legenda-mapa">{}</div>'.format(itens)
#.

# Nota sobre o cálculo da cor de cada município, mostrada com a caixa Mostrar explicações.
NOTA_MAPA = ('Cada município recebe a média das quatro taxas (6º ao 9º ano) das suas escolas com perfil completo. '
             'Verde indica pouca distorção e vermelho, muita.')
# FIX.

# Rotina que monta a barra colorida com a parcela de escolas em cada grupo.
def html_barra_grupos(escolas):
    total = len(escolas)
    segmentos = ''
    contagens = []
    for rotulo, cor in CORES_GRUPO.items():
        quantidade = int((escolas['grupo_rotulo'] == rotulo).sum())
        # FIX: Issue: os grupos apareciam como Grupo 1 a Grupo 4, sem dizer o que cada um agrupa.
        # contagens.append('{} {}'.format(rotulo.replace('Grupo ', 'G'), quantidade))
        contagens.append('{} {}'.format(SIGLAS_GRUPO[rotulo], quantidade))
        # FIX.
        segmentos += '<div style="width:{:.2f}%;background:{};"></div>'.format(porcentagem(quantidade, total), cor)
    #.
    incompletas = int((escolas['grupo_rotulo'] == SEM_GRUPO).sum())
    if incompletas:
        contagens.append('sem grupo {}'.format(incompletas))
    #.
    return ('<div class="barra-grupos">{}</div><div class="nota">{}</div>').format(segmentos, ', '.join(contagens))
#.

# Rotina que monta os quatro mini-cartões com a taxa média de cada ano.
def html_minis(escolas):
    medias = escolas[COLUNAS_TAXA].mean()
    minis = ''.join('<div class="mini"><div class="mini-rotulo">{}</div><div class="mini-valor">{}</div></div>'.format(
        ano, formatar_decimal(medias[coluna])) for ano, coluna in zip(ANOS, COLUNAS_TAXA))
    return '<div class="minis">{}</div>'.format(minis)
#.

# Rotina que monta o card do município clicado no mapa, no formato do card do QEdu.
# Sem município clicado, o card resume o recorte filtrado inteiro.
def componente_card_municipio(escolas, codigo, estatico=False):
    parte = escolas[escolas['codigo_municipio'] == codigo] if codigo else escolas

    # Nome e recorte do card.
    if codigo and parte.empty:
        return html_pane('<div class="card-municipio"><div class="card-nome">Sem escolas no filtro atual</div>'
                         '<div class="texto">Este município não tem escolas nos filtros escolhidos. '
                         'Use Limpar filtros para ver todas.</div></div>')
    #.
    if codigo:
        nome = parte['NO_MUNICIPIO'].iloc[0]
        recorte = 'Município clicado no mapa'
    else:
        nome = 'Maranhão'
        recorte = ('Todas as escolas. Na versão servida, clique num município do mapa.' if estatico
                   else 'Recorte filtrado. Clique num município do mapa.')
    #.

    # Número principal: média das quatro taxas nas escolas com perfil completo.
    completas = parte[parte['situacao_perfil'] == 'completo']
    media = completas[COLUNAS_TAXA].mean(axis=1).mean() if not completas.empty else np.nan
    numero = '{}%'.format(formatar_decimal(media)) if pd.notna(media) else 'sem dado'
    conferir = int(parte['conferir'].sum())
    aviso = ('<div class="texto" style="margin-top:10px;"><span class="selo-conferir">{} para conferência</span></div>'.format(
        formatar_inteiro(conferir)) if conferir else '')
    # FIX: Issue: as notas de fonte repetidas em cada bloco poluíam a tela; a fonte fica só no rodapé.
    # conteudo = ('<div class="card-municipio"><div class="card-cabeca"><div class="card-nome">{}</div></div>'
    #             '<div class="card-recorte">{}</div>'
    #             '<div class="numero-grande">{}</div>'
    #             '<div class="nota">média das quatro taxas, {} escolas ({} com perfil completo)</div>'
    #             '{}{}{}<div class="fonte-cartao">Fonte: INEP, Censo Escolar {}</div></div>').format(
    #     nome, recorte, numero, formatar_inteiro(len(parte)), formatar_inteiro(len(completas)),
    #     html_barra_grupos(parte), html_minis(parte), aviso, ANO_CENSO)
    conteudo = ('<div class="card-municipio"><div class="card-cabeca"><div class="card-nome">{}</div></div>'
                '<div class="card-recorte">{}</div>'
                '<div class="numero-grande">{}</div>'
                '<div class="nota">média das quatro taxas, {} escolas ({} com perfil completo)</div>'
                '{}{}{}</div>').format(
        nome, recorte, numero, formatar_inteiro(len(parte)), formatar_inteiro(len(completas)),
        html_barra_grupos(parte), html_minis(parte), aviso)
    # FIX.
    return html_pane(conteudo)
#.

# Rotina que descreve o recorte filtrado: o nome do município quando há um só, ou um rótulo geral.
def nome_recorte(escolas, todas):
    municipios = escolas['NO_MUNICIPIO'].dropna().unique()
    if len(municipios) == 1:
        return municipios[0]
    #.
    if len(escolas) == len(todas):
        return 'Maranhão'
    #.
    return 'Recorte filtrado'
#.

# Rotina que compara a taxa média de cada ano do recorte com a do estado, no estilo do comparativo do QEdu.
# Os valores ficam escritos em cada ponto, para leitura sem passar o mouse.
def figura_comparativo(escolas, todas):
    nome = nome_recorte(escolas, todas)
    titulo = 'Taxa média de distorção por ano: {} e Maranhão'.format(nome)
    if escolas.empty:
        return figura_vazia(titulo, 'Nenhuma escola no filtro atual.')
    #.
    figura = go.Figure()

    # Linha do estado, sempre com todas as escolas.
    medias_estado = todas[COLUNAS_TAXA].mean().values
    figura.add_trace(go.Scatter(
        x=ANOS, y=medias_estado, mode='lines+markers+text', name='Maranhão',
        line=dict(color=COR_ESTADO, width=3), marker=dict(size=10, color=COR_ESTADO, line=dict(color='#ffffff', width=2)),
        text=[formatar_decimal(v) for v in medias_estado], textposition='bottom center',
        hovertemplate='<b>Maranhão</b><br>%{x}: %{y:.1f}%<extra></extra>'))

    # Linha do recorte, quando ele é diferente do estado.
    if nome != 'Maranhão':
        medias_recorte = escolas[COLUNAS_TAXA].mean().values
        figura.add_trace(go.Scatter(
            x=ANOS, y=medias_recorte, mode='lines+markers+text', name=nome,
            line=dict(color=COR_TITULO, width=3), marker=dict(size=10, color=COR_TITULO, line=dict(color='#ffffff', width=2)),
            text=[formatar_decimal(v) for v in medias_recorte], textposition='top center',
            hovertemplate='<b>{}</b><br>%{{x}}: %{{y:.1f}}%<extra></extra>'.format(nome)))
    #.
    figura = aplicar_layout(figura, '{}<br><sup>Média simples das escolas com a taxa publicada em cada ano</sup>'.format(titulo),
                            'Taxa de distorção (%)', altura=360)
    figura.update_traces(textfont=dict(size=TAMANHO_FONTE - 3, color=COR_TEXTO))
    figura.update_yaxes(rangemode='tozero', ticksuffix='%')
    return figura
#.

# Rotina que monta o topo da aba Município: trilha de navegação, nome e cartões de resumo.
def componente_topo_municipio(escolas, todas):
    nome = nome_recorte(escolas, todas)
    if nome == 'Maranhão':
        trilha = '<div class="trilha"><span class="trilha-item trilha-atual">Maranhão</span></div>'
        # FIX: Issue: o topo da aba Município trazia uma dica longa antes dos números.
        # dica = ('<div class="nota" style="margin-top:6px;">Escolha um município no mapa e use Explorar município, '
        #         'ou escolha no filtro de município, para comparar com o estado.</div>')
        dica = '<div class="nota" style="margin-top:6px;">Escolha um município no mapa ou no filtro do topo.</div>'
        # FIX.
    else:
        trilha = ('<div class="trilha"><span class="trilha-item">Maranhão</span>'
                  '<span class="trilha-item trilha-atual">{}</span></div>').format(nome)
        dica = ''
    #.
    completas = escolas[escolas['situacao_perfil'] == 'completo']
    media = completas[COLUNAS_TAXA].mean(axis=1).mean() if not completas.empty else np.nan
    cartoes = ''.join([
        html_cartao('Escolas', formatar_inteiro(len(escolas)), '{} com perfil completo'.format(formatar_inteiro(len(completas)))),
        html_cartao('Média das quatro taxas', '{}%'.format(formatar_decimal(media)) if pd.notna(media) else 'sem dado',
                    'Maranhão: {}%'.format(formatar_decimal(todas[todas['situacao_perfil'] == 'completo'][COLUNAS_TAXA].mean(axis=1).mean()))),
        html_cartao('Para conferência', formatar_inteiro(escolas['conferir'].sum()),
                    '{}% do recorte'.format(formatar_decimal(porcentagem(escolas['conferir'].sum(), len(escolas))))),
    ])
    conteudo = ('{}<div class="titulo-painel" style="margin-top:10px;">{}</div>{}'
                '<div class="cartoes" style="margin-top:12px;">{}</div>'
                '<div class="titulo-secao" style="margin-top:14px;">Escolas por grupo</div>{}').format(
        trilha, nome, dica, cartoes, html_barra_grupos(escolas))
    return html_pane(conteudo)
#.

# Rotina que monta o cartão lateral fixo, no lugar dos parágrafos longos: como a escola cai no grupo.
def componente_como_ler(grupos):
    textos = textos_grupos(grupos)
    # FIX: Issue: os grupos apareciam como Grupo 1 a Grupo 4, sem dizer o que cada um agrupa.
    # linhas = ''.join('<div class="cartao-texto" title="{}">{}<b>{}</b>: {}</div>'.format(
    #     texto_simples(textos[rotulo]), html_marca(cor), rotulo, TEXTOS_CURTOS[rotulo]) for rotulo, cor in CORES_GRUPO.items())
    linhas = ''.join('<div class="cartao-texto">{}</div>'.format(html_grupo_com_ajuda(rotulo, cor, textos[rotulo]))
                     for rotulo, cor in CORES_GRUPO.items())
    # FIX.
    # FIX: Issue: o cartão Como a escola cai no grupo tinha parágrafos demais à vista.
    # conteudo = ('<div class="card-municipio"><div class="card-nome">Como a escola cai no grupo?</div>'
    #             '<div class="texto" style="margin-top:8px;">Comparamos as quatro taxas da escola, do 6º ao 9º ano, com o '
    #             'perfil médio de cada grupo. A escola entra no grupo de perfil mais parecido.</div>{}'
    #             '<div class="texto" style="margin-top:8px;">Silhueta negativa indica escola de fronteira, que poderia '
    #             'estar no grupo vizinho. Clique na interrogação de cada grupo para ler o que ele agrupa.</div>'
    #             '<div class="texto" style="margin-top:8px;">Taxas de 0% ou 100% costumam vir de turmas muito pequenas; '
    #             'confira a coluna Alunos ao lado de cada taxa antes de tirar conclusões.</div>'
    #             '<div class="fonte-cartao">Fonte: fase 4, K-Means com k = 4</div></div>').format(linhas)
    # return html_pane(conteudo)
    # O cartão fica com a frase principal e os grupos; os outros parágrafos vão para as explicações.
    conteudo = ('<div class="card-municipio"><div class="card-nome">Como a escola cai no grupo?</div>'
                '<div class="texto" style="margin-top:8px;">A escola entra no grupo cujo perfil médio, do 6º ao 9º ano, '
                'mais se parece com as quatro taxas dela.</div>{}</div>').format(linhas)
    detalhes = explicacao('Silhueta negativa indica escola de fronteira, que poderia estar no grupo vizinho. Clique na '
                          'interrogação de cada grupo para ler o que ele agrupa. Taxas de 0% ou 100% costumam vir de '
                          'turmas muito pequenas; confira a coluna Alunos ao lado de cada taxa antes de tirar conclusões.')
    return pn.Column(html_pane(conteudo), detalhes, sizing_mode='stretch_width')
    # FIX.
#.

# Rotina que liga um componente aos filtros do topo.
# Na versão estática, o componente é montado uma vez com todas as escolas.
def componente(rotina, escolas, filtros, estatico):
    if estatico:
        return rotina(escolas)
    #.

    # Refaz o componente com as escolas filtradas a cada mudança de filtro.
    def calcular(**valores):
        return rotina(filtrar(escolas, **valores))
    #.
    return pn.bind(calcular, **filtros)
#.

# Rotina que cria uma tabela Tabulator que acompanha os filtros do topo.
# A tabela é criada uma vez e só troca os dados, para manter os filtros do cabeçalho.
def tabela_ligada(escolas, preparar, filtros, estatico, **opcoes):
    tabela = pn.widgets.Tabulator(preparar(escolas), stylesheets=[CSS_COMPONENTE], **opcoes)
    if not estatico:
        # Troca os dados da tabela a cada mudança de filtro e limpa a escola selecionada.
        def atualizar(**valores):
            tabela.selection = []
            tabela.value = preparar(filtrar(escolas, **valores))
        #.
        pn.bind(atualizar, watch=True, **filtros)
    #.
    return tabela
#.

# FIX: Issue: células sem valor apareciam como NaN na tabela, sem dizer por que o dado falta.
# Texto mostrado no lugar de um valor ausente, em cinza e itálico, para não se confundir com um número.
# Só a exibição muda: nos dados e no CSV, a célula continua vazia e a coluna continua numérica.
ESTILO_VAZIO = '<span style="color:#9CA3AF;font-style:italic;">{}</span>'
TEXTO_PERFIL_INCOMPLETO = 'perfil incompleto'
# FIX.

# Rotina que cria o formatador de uma taxa: célula com cor mais escura para taxa maior.
# FIX: Issue: células sem valor apareciam como NaN na tabela, sem dizer por que o dado falta.
# Taxa não publicada aparece como ausente, o mesmo texto da ficha da escola.
# def formatador_taxa():
def formatador_taxa(vazio='ausente'):
    faixas = ''.join("value < {} ? '{}' : ".format(limite, cor) for limite, cor in FAIXAS_TAXA)
    modelo = ('<div style="background:<%= (value == null || isNaN(value)) ? \'transparent\' : ' + faixas + "'#1b64be'" + ' %>;'
              ' color:<%= value >= 45 ? \'#ffffff\' : \'#111827\' %>; border-radius:6px; text-align:center; padding:0 4px;">'
              # "<%= (value == null || isNaN(value)) ? '' : value.toFixed(1).replace('.', ',') %></div>")
              "<%= (value == null || isNaN(value)) ? '{}' : value.toFixed(1).replace('.', ',') %></div>").format(
        ESTILO_VAZIO.format(vazio))
    return HTMLTemplateFormatter(template=modelo)
# FIX.
#.

# Rotina que cria o formatador de um decimal com vírgula e casas fixas.
# FIX: Issue: células sem valor apareciam como NaN na tabela, sem dizer por que o dado falta.
# O texto de vazio diz por que falta o valor, como sem 9º ano ou perfil incompleto.
# def formatador_decimal(casas):
#     modelo = "<%= (value == null || isNaN(value)) ? '' : value.toFixed({}).replace('.', ',') %>".format(casas)
def formatador_decimal(casas, vazio=''):
    modelo = "<%= (value == null || isNaN(value)) ? '{}' : value.toFixed({}).replace('.', ',') %>".format(
        ESTILO_VAZIO.format(vazio) if vazio else '', casas)
    return HTMLTemplateFormatter(template=modelo)
# FIX.
#.

# Rotina que cria o formatador da silhueta: valor negativo destacado como escola de fronteira.
# FIX: Issue: células sem valor apareciam como NaN na tabela, sem dizer por que o dado falta.
# Escola de perfil incompleto não tem silhueta e aparece como sem grupo.
# def formatador_silhueta():
def formatador_silhueta(vazio='sem grupo'):
    modelo = ('<span style="<%= value < 0 ? \'background:#fde2c8;color:#7a3405;font-weight:700;\' : \'\' %>'
              'padding:0 6px; border-radius:999px;">'
              # "<%= (value == null || isNaN(value)) ? '' : value.toFixed(3).replace('.', ',') %></span>")
              "<%= (value == null || isNaN(value)) ? '{}' : value.toFixed(3).replace('.', ',') %></span>").format(
        ESTILO_VAZIO.format(vazio))
    return HTMLTemplateFormatter(template=modelo)
# FIX.
#.

# FIX: Issue: as taxas apareciam sem a matrícula, e as taxas extremas pareciam reais em turmas muito pequenas.
# Rotina que cria o formatador da matrícula: até LIMITE_POUCOS_ALUNOS alunos, o número ganha fundo cinza
# e a dica avisa que um só aluno muda muito a taxa do ano.
def formatador_alunos():
    modelo = ('<span title="<%= value <= {0} ? \'Poucos alunos: um aluno muda muito a taxa do ano.\' : \'\' %>" '
              'style="<%= value <= {0} ? \'background:#F3F4F6;color:#6B7280;font-style:italic;\' : \'\' %>'
              'padding:0 6px; border-radius:999px;"><%= value %></span>').format(LIMITE_POUCOS_ALUNOS)
    return HTMLTemplateFormatter(template=modelo)
#.
# FIX.

# Rotina que cria o formatador de um selo de texto, como fronteira ou conferir.
def formatador_selo(texto, fundo, cor):
    modelo = ('<%= value == \'{0}\' ? \'<span style="background:{1};color:{2};border-radius:999px;'
              'padding:0 8px;font-weight:700;">{0}</span>\' : value %>').format(texto, fundo, cor)
    return HTMLTemplateFormatter(template=modelo)
#.

# Rotina que seleciona as colunas da tabela de escolas.
def dados_tabela_escolas(escolas):
    return escolas[list(TITULOS_TABELA)].reset_index(drop=True)
#.

# Rotina que seleciona as colunas da lista de perfis incompletos.
def dados_tabela_incompletos(escolas):
    incompletas = escolas[escolas['situacao_perfil'] == 'incompleto']
    return incompletas[list(TITULOS_INCOMPLETOS)].reset_index(drop=True)
#.

# Rotina que monta os filtros do cabeçalho de uma tabela.
# Texto livre para nomes, lista de valores para categorias e limite para números.
def filtros_cabecalho(colunas_texto, colunas_lista, colunas_numero):
    filtros = {}
    for coluna in colunas_texto:
        filtros[coluna] = {'type': 'input', 'func': 'like', 'placeholder': 'Buscar'}
    #.
    for coluna in colunas_lista:
        filtros[coluna] = {'type': 'list', 'func': 'in', 'valuesLookup': True, 'sort': 'asc', 'multiselect': True}
    #.
    for coluna, funcao, dica in colunas_numero:
        filtros[coluna] = {'type': 'number', 'func': funcao, 'placeholder': dica}
    #.
    return filtros
#.

# Rotina que reúne as opções da tabela de escolas.
def opcoes_tabela_escolas():
    formatadores = {coluna: formatador_taxa() for coluna in COLUNAS_TAXA}
    formatadores.update({
        # FIX: Issue: células sem valor apareciam como NaN na tabela, sem dizer por que o dado falta.
        # 'maior_aumento_pp': formatador_decimal(1),
        # 'previsao_9ano': formatador_decimal(1),
        # 'residuo_9ano_pp': formatador_decimal(1),
        'maior_aumento_pp': formatador_decimal(1, TEXTO_PERFIL_INCOMPLETO),
        'previsao_9ano': formatador_decimal(1, 'sem 9º ano'),
        'residuo_9ano_pp': formatador_decimal(1, 'sem 9º ano'),
        # FIX.
        'silhueta_escola': formatador_silhueta(),
        'fronteira': formatador_selo('fronteira', '#fde2c8', '#7a3405'),
        'conferir_rotulo': formatador_selo('sim', '#FEF3C7', '#92400E'),
    })
    # FIX: Issue: as taxas apareciam sem a matrícula, e as taxas extremas pareciam reais em turmas muito pequenas.
    # cabecalho = filtros_cabecalho(
    #     ['CO_ENTIDADE', 'NO_ENTIDADE', 'NO_MUNICIPIO', 'motivo_conferencia'],
    #     ['NO_DEPENDENCIA', 'NO_CATEGORIA', 'grupo_rotulo', 'ano_maior_taxa', 'passagem_maior_aumento',
    #      'fronteira', 'conferir_rotulo', 'observacao'],
    #     [(coluna, '>=', 'a partir de') for coluna in COLUNAS_TAXA] + [('silhueta_escola', '<=', 'até')])
    # return dict(titles=TITULOS_TABELA, formatters=formatadores, header_filters=cabecalho,
    #             pagination='local', page_size=25, show_index=False, disabled=True,
    #             layout='fit_data_stretch', frozen_columns=['NO_ENTIDADE'], theme='simple',
    #             text_align={coluna: 'center' for coluna in COLUNAS_TAXA + ['silhueta_escola', 'maior_aumento_pp']},
    #             sizing_mode='stretch_width')
    # Matrícula com fundo cinza nas turmas pequenas e taxa agregada na mesma escala de cor das taxas.
    formatadores.update({coluna: formatador_alunos() for coluna in COLUNAS_MATRICULA})
    formatadores[COLUNA_TAXA_AGREGADA] = formatador_taxa()

    # Filtros do cabeçalho, agora também para a matrícula e a taxa agregada.
    colunas_minimo = COLUNAS_TAXA + COLUNAS_MATRICULA + [COLUNA_TAXA_AGREGADA, COLUNA_MATRICULA_TOTAL]
    cabecalho = filtros_cabecalho(
        ['CO_ENTIDADE', 'NO_ENTIDADE', 'NO_MUNICIPIO', 'motivo_conferencia'],
        ['NO_DEPENDENCIA', 'NO_CATEGORIA', 'grupo_rotulo', 'ano_maior_taxa', 'passagem_maior_aumento',
         'fronteira', 'conferir_rotulo', 'observacao'],
        [(coluna, '>=', 'a partir de') for coluna in colunas_minimo] + [('silhueta_escola', '<=', 'até')])

    # Taxa e matrícula de cada ano agrupadas sob o nome do ano.
    centralizadas = COLUNAS_TAXA + COLUNAS_MATRICULA + [COLUNA_TAXA_AGREGADA, COLUNA_MATRICULA_TOTAL,
                                                        'silhueta_escola', 'maior_aumento_pp']
    return dict(titles=TITULOS_TABELA, formatters=formatadores, header_filters=cabecalho, groups=GRUPOS_COLUNAS,
                pagination='local', page_size=25, show_index=False, disabled=True,
                layout='fit_data_stretch', frozen_columns=['NO_ENTIDADE'], theme='simple',
                text_align={coluna: 'center' for coluna in centralizadas},
                sizing_mode='stretch_width')
    # FIX.
#.

# Rotina que reúne as opções da lista de perfis incompletos.
def opcoes_tabela_incompletos():
    formatadores = {coluna: formatador_taxa() for coluna in COLUNAS_TAXA}
    cabecalho = filtros_cabecalho(['CO_ENTIDADE', 'NO_ENTIDADE', 'NO_MUNICIPIO'],
                                  ['NO_DEPENDENCIA', 'NO_CATEGORIA', 'padrao_ausencia', 'padrao_descricao'], [])
    # FIX: Issue: as taxas apareciam sem a matrícula, e as taxas extremas pareciam reais em turmas muito pequenas.
    # return dict(titles=TITULOS_INCOMPLETOS, formatters=formatadores, header_filters=cabecalho,
    #             pagination='local', page_size=15, show_index=False, disabled=True,
    #             layout='fit_data_stretch', theme='simple', sizing_mode='stretch_width')
    # A matrícula mostra se o ano ausente tem alunos; a taxa e os alunos de cada ano ficam agrupados.
    formatadores.update({coluna: formatador_alunos() for coluna in COLUNAS_MATRICULA})
    return dict(titles=TITULOS_INCOMPLETOS, formatters=formatadores, header_filters=cabecalho, groups=GRUPOS_COLUNAS,
                pagination='local', page_size=15, show_index=False, disabled=True,
                text_align={coluna: 'center' for coluna in COLUNAS_TAXA + COLUNAS_MATRICULA},
                layout='fit_data_stretch', theme='simple', sizing_mode='stretch_width')
    # FIX.
#.

# Rotina que cria o botão de download em CSV de uma tabela.
# O download roda no navegador e traz as linhas que passaram pelos filtros do cabeçalho.
# FIX: Issue: o download ocupava uma linha inteira com o campo largo.
# def menu_download(tabela, nome_arquivo):
#     nome, botao = tabela.download_menu(
#         text_kwargs={'name': 'Nome do arquivo', 'value': nome_arquivo, 'width': 300, 'sizing_mode': 'fixed',
#                      'stylesheets': [CSS_FILTRO]},
#         button_kwargs={'name': 'Baixar CSV', 'button_type': 'primary', 'width': 160, 'sizing_mode': 'fixed',
#                        'margin': (30, 10, 10, 10), 'stylesheets': [CSS_COMPONENTE]})
# Campo mais estreito e o conjunto alinhado à direita; extras, como a caixa de colunas, entram à esquerda.
def menu_download(tabela, nome_arquivo, *extras):
    nome, botao = tabela.download_menu(
        text_kwargs={'name': 'Nome do arquivo', 'value': nome_arquivo, 'width': 240, 'sizing_mode': 'fixed',
                     'stylesheets': [CSS_FILTRO]},
        button_kwargs={'name': 'Baixar CSV', 'button_type': 'primary', 'width': 140, 'sizing_mode': 'fixed',
                       'margin': (30, 10, 10, 10), 'stylesheets': [CSS_COMPONENTE]})
# FIX.
    # FIX: Issue: o Panel ignorava os nomes passados e mostrava Filename e Download, em inglês.
    nome.name = 'Nome do arquivo'
    botao.name = 'Baixar CSV'
    # FIX.
    # FIX: Issue: o download ocupava uma linha inteira com o campo largo.
    # return pn.Row(nome, botao, sizing_mode='stretch_width')
    return pn.Row(*extras, pn.HSpacer(), nome, botao, sizing_mode='stretch_width')
    # FIX.
#.

# Rotina que escreve quantas escolas a tabela mostra.
def resumo_escolas(escolas):
    fronteira = int((escolas['silhueta_escola'] < 0).sum())
    conferir = int(escolas['conferir'].sum())
    # FIX: Issue: as taxas apareciam sem a matrícula, e as taxas extremas pareciam reais em turmas muito pequenas.
    # return html_pane(('<div class="texto"><b>{}</b> escolas nos filtros do topo; '
    #                   '<span class="selo-fronteira">{} de fronteira</span> e '
    #                   '<span class="selo-conferir">{} para conferência</span>. '
    #                   'Use os filtros do cabeçalho para refinar a lista.</div>').format(
    #     formatar_inteiro(len(escolas)), formatar_inteiro(fronteira), formatar_inteiro(conferir)))
    # FIX: Issue: a frase sobre as taxas extremas alongava o resumo acima das tabelas.
    # # Frase sobre as escolas com o 9º ano em 0% ou 100% e a mediana de alunos delas.
    # extremas, mediana = resumir_extremos(escolas)
    # texto_extremas = ''
    # if extremas:
    #     texto_extremas = (' {} têm o 9º ano em 0% ou 100%, com mediana de {} alunos no 9º ano: '
    #                       'nessas turmas pequenas, um aluno muda muito a taxa.').format(
    #         formatar_inteiro(extremas), formatar_mediana(mediana))
    # #.
    # return html_pane(('<div class="texto"><b>{}</b> escolas nos filtros do topo; '
    #                   '<span class="selo-fronteira">{} de fronteira</span> e '
    #                   '<span class="selo-conferir">{} para conferência</span>.{} '
    #                   'Use os filtros do cabeçalho para refinar a lista.</div>').format(
    #     formatar_inteiro(len(escolas)), formatar_inteiro(fronteira), formatar_inteiro(conferir), texto_extremas))
    # O resumo fica só com os três números; a frase das taxas extremas vai para as explicações.
    return html_pane(('<div class="texto"><b>{}</b> escolas nos filtros do topo; '
                      '<span class="selo-fronteira">{} de fronteira</span> e '
                      '<span class="selo-conferir">{} para conferência</span>.</div>').format(
        formatar_inteiro(len(escolas)), formatar_inteiro(fronteira), formatar_inteiro(conferir)))
    # FIX.
    # FIX.
#.

# FIX: Issue: a frase sobre as taxas extremas alongava o resumo acima das tabelas.
# Rotina que escreve a frase das escolas com o 9º ano em 0% ou 100%, para as explicações.
# Usa todas as escolas do estado, porque as explicações não mudam com os filtros.
def texto_extremos(escolas):
    extremas, mediana = resumir_extremos(escolas)
    if not extremas:
        return ''
    #.
    return ('No estado, {} escolas têm o 9º ano em 0% ou 100%, com mediana de {} alunos no 9º ano: '
            'nessas turmas pequenas, um aluno muda muito a taxa. ').format(formatar_inteiro(extremas), formatar_mediana(mediana))
#.
# FIX.

# Rotina que devolve a linha da escola clicada na tabela, ou None sem seleção.
# A seleção do Tabulator traz a posição da linha nos dados atuais da tabela.
def escola_selecionada(tabela, escolas, selecao):
    if not selecao or selecao[0] >= len(tabela.value):
        return None
    #.
    codigo = tabela.value.iloc[selecao[0]]['CO_ENTIDADE']
    linhas = escolas[escolas['CO_ENTIDADE'] == codigo]
    return None if linhas.empty else linhas.iloc[0]
#.

# Rotina que liga um componente aos filtros do topo e à escola clicada na tabela.
# A Rotina recebe as escolas filtradas e a escola selecionada (ou None).
def componente_selecao(rotina, escolas, filtros, tabela, estatico):
    if estatico:
        return rotina(escolas, None)
    #.

    # Refaz o componente a cada mudança de filtro ou de linha selecionada.
    def calcular(selecao, **valores):
        return rotina(filtrar(escolas, **valores), escola_selecionada(tabela, escolas, selecao))
    #.
    return pn.bind(calcular, selecao=tabela.param.selection, **filtros)
#.

# Rotina que devolve a cor de fundo de uma taxa, na mesma escala da tabela.
def cor_taxa(valor):
    for limite, cor in FAIXAS_TAXA:
        if valor < limite:
            return cor
    #.
    return FAIXAS_TAXA[-1][1]
#.

# Rotina que monta um indicador da ficha: rótulo pequeno em cima e valor em destaque embaixo.
# A dica, quando houver, aparece ao passar o mouse.
# FIX: Issue: as taxas apareciam sem a matrícula, e as taxas extremas pareciam reais em turmas muito pequenas.
# O rodapé, quando houver, aparece abaixo do valor, como o número de alunos do ano.
# def html_indicador(rotulo, valor, fundo='#EFF6FF', cor=COR_TITULO, dica=''):
def html_indicador(rotulo, valor, fundo='#EFF6FF', cor=COR_TITULO, dica='', rodape=''):
    atributo = ' title="{}"'.format(texto_simples(dica)) if dica else ''
    # return ('<div class="indicador" style="background:{};color:{};"{}>'
    #         '<div class="indicador-rotulo">{}</div><div class="indicador-valor">{}</div></div>').format(
    #     fundo, cor, atributo, rotulo, valor)
    linha_rodape = '<div class="indicador-rodape">{}</div>'.format(rodape) if rodape else ''
    return ('<div class="indicador" style="background:{};color:{};"{}>'
            '<div class="indicador-rotulo">{}</div><div class="indicador-valor">{}</div>{}</div>').format(
        fundo, cor, atributo, rotulo, valor, linha_rodape)
# FIX.
#.

# FIX: Issue: na aba Grupos e escolas, as taxas e os alunos ficavam fora da tela e era preciso rolar a tabela para o lado.
# Rotina que monta os indicadores das quatro séries: a taxa com a cor da tabela e os alunos do ano logo abaixo.
# Turmas pequenas ganham a dica de que um aluno muda muito a taxa.
def html_series(escola):
    indicadores = ''
    for ano, coluna, coluna_matricula in zip(ANOS_CURTOS, COLUNAS_TAXA, COLUNAS_MATRICULA):
        valor = escola[coluna]
        alunos = int(escola[coluna_matricula])
        rodape = '{} {}'.format(formatar_inteiro(alunos), 'aluno' if alunos == 1 else 'alunos')
        dica = ('Só {} no ano: um aluno a mais ou a menos muda muito a taxa.'.format(rodape)
                if 0 < alunos <= LIMITE_POUCOS_ALUNOS else '')
        if pd.isna(valor):
            indicadores += html_indicador('{} ano'.format(ano), 'ausente', dica=dica, rodape=rodape)
        else:
            indicadores += html_indicador('{} ano'.format(ano), '{}%'.format(formatar_decimal(valor)), cor_taxa(valor),
                                          '#ffffff' if valor >= 45 else COR_TEXTO, dica, rodape)
    #.
    return indicadores
#.

# FIX: Issue: os cartões das séries não traziam o ícone dos alunos da prévia escolhida (modelo A).
# Ícone de pessoas, desenhado em SVG dentro do próprio HTML, para aparecer também no HTML estático sem internet.
# Traço na cor do texto ao redor, do ícone users do Tabler (licença MIT).
ICONE_ALUNOS = ('<svg class="icone-alunos" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
                'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
                '<path d="M9 7m-4 0a4 4 0 1 0 8 0a4 4 0 1 0 -8 0"/><path d="M3 21v-2a4 4 0 0 1 4 -4h4a4 4 0 0 1 4 4v2"/>'
                '<path d="M16 3.13a4 4 0 0 1 0 7.75"/><path d="M21 21v-2a4 4 0 0 0 -3 -3.85"/></svg>')
# FIX.

# Rotina que monta o bloco das séries da escola selecionada, exibido logo abaixo da tabela.
# Traz a taxa e os alunos do 6º ao 9º ano e o total de alunos dos anos finais.
def componente_series(escola):
    if escola is None:
        return html_pane('<div class="ficha"><div class="ficha-linha">Clique numa escola da tabela para ver a taxa e os '
                         'alunos de cada série.</div></div>')
    #.
    # FIX: Issue: os cartões das séries eram pequenos, e a taxa e os alunos de cada ano pouco se destacavam.
    # total = html_indicador('Anos finais', formatar_inteiro(escola[COLUNA_MATRICULA_TOTAL]), '#ffffff', COR_TITULO,
    #                        rodape='alunos no total')
    # conteudo = ('<div class="ficha"><div class="ficha-linha"><b>Séries de {}</b></div>'
    #             '<div class="indicadores">{}{}</div></div>').format(escola['NO_ENTIDADE'], html_series(escola), total)
    # Um cartão grande por série: o ano em cima, a taxa em número grande, a barra com o tamanho da taxa e os alunos.
    cartoes = ''
    for ano, coluna, coluna_matricula in zip(ANOS, COLUNAS_TAXA, COLUNAS_MATRICULA):
        valor = escola[coluna]
        alunos = int(escola[coluna_matricula])
        # FIX: Issue: os cartões das séries não traziam o ícone dos alunos da prévia escolhida (modelo A).
        # texto_alunos = '{} {}'.format(formatar_inteiro(alunos), 'aluno' if alunos == 1 else 'alunos')
        # O ícone fica preso ao número; a palavra desce para a linha de baixo quando o cartão é estreito.
        texto_alunos = '<span class="alunos-numero">{}{}</span> {}'.format(
            ICONE_ALUNOS, formatar_inteiro(alunos), 'aluno' if alunos == 1 else 'alunos')
        # FIX.

        # Taxa não publicada fica como ausente, sem barra.
        if pd.isna(valor):
            taxa = '<div class="serie-taxa serie-ausente">ausente</div>'
            barra = '<div class="serie-barra"></div>'
        else:
            taxa = '<div class="serie-taxa">{}%</div>'.format(formatar_decimal(valor))
            barra = '<div class="serie-barra"><div style="width:{:.1f}%;"></div></div>'.format(min(float(valor), 100))

        # Turma pequena: os alunos ficam em cinza e itálico, com a dica ao passar o mouse.
        if 0 < alunos <= LIMITE_POUCOS_ALUNOS:
            linha_alunos = ('<div class="serie-alunos serie-poucos" title="Poucos alunos: um aluno a mais ou a menos '
                            'muda muito a taxa.">{}</div>').format(texto_alunos)
        else:
            linha_alunos = '<div class="serie-alunos">{}</div>'.format(texto_alunos)
        cartoes += '<div class="serie">{}{}{}{}</div>'.format(
            '<div class="serie-ano">{}</div>'.format(ano), taxa, barra, linha_alunos)
    #.

    # FIX: Issue: o cartão Anos finais mostrava só o total de alunos, sem a taxa agregada do INEP para comparar com as séries.
    # # Último cartão com o total de alunos dos anos finais.
    # cartoes += ('<div class="serie serie-total"><div class="serie-ano">Anos finais</div>'
    #             '<div class="serie-taxa">{}</div><div class="serie-barra serie-sem-barra"></div>'
    #             '<div class="serie-alunos">alunos no total</div></div>').format(
    #     formatar_inteiro(escola[COLUNA_MATRICULA_TOTAL]))
    # Último cartão: a taxa agregada do INEP, com a mesma barra das séries, e o total de alunos com o ícone.
    agregada = escola[COLUNA_TAXA_AGREGADA]
    if pd.isna(agregada):
        taxa_total = '<div class="serie-taxa serie-ausente">ausente</div>'
        barra_total = '<div class="serie-barra"></div>'
    else:
        taxa_total = ('<div class="serie-taxa" title="Taxa agregada publicada pelo INEP para o 6º ao 9º ano juntos. '
                      'Equivale à média das quatro taxas pesada pelos alunos de cada ano.">{}%</div>').format(
            formatar_decimal(agregada))
        barra_total = '<div class="serie-barra"><div style="width:{:.1f}%;"></div></div>'.format(min(float(agregada), 100))
    total = int(escola[COLUNA_MATRICULA_TOTAL])
    cartoes += ('<div class="serie serie-total"><div class="serie-ano">Anos finais</div>{}{}'
                '<div class="serie-alunos"><span class="alunos-numero">{}{}</span> {} no total</div></div>').format(
        taxa_total, barra_total, ICONE_ALUNOS, formatar_inteiro(total), 'aluno' if total == 1 else 'alunos')
    # FIX.
    conteudo = ('<div class="ficha-linha"><b>Séries de {}</b></div>'
                '<div class="series">{}</div>').format(escola['NO_ENTIDADE'], cartoes)
    # FIX.
    return html_pane(conteudo)
#.
# FIX.

# Rotina que monta a ficha da escola selecionada em formato de indicadores.
# Nome e grupo em cima; taxas, silhueta e conferência em blocos; os detalhes ficam nas dicas.
# FIX: Issue: na aba Grupos e escolas, as taxas e os alunos ficavam fora da tela e era preciso rolar a tabela para o lado.
# def componente_ficha(escola, estatico=False):
# Com com_series=False, as taxas saem da ficha, porque aparecem no bloco das séries abaixo da tabela.
def componente_ficha(escola, estatico=False, com_series=True):
# FIX.
    if escola is None:
        dica = ('Na versão estática o clique não atualiza a ficha nem os gráficos.'
                if estatico else 'Clique em uma linha da tabela para ver a escola aqui e nos gráficos.')
        return html_pane('<div class="ficha"><div class="ficha-nome">Nenhuma escola selecionada</div>'
                         '<div class="ficha-linha">{}</div></div>'.format(dica))
    #.

    # Taxas do 6º ao 9º ano, com a mesma escala de cor da tabela.
    indicadores = ''
    # FIX: Issue: as taxas apareciam sem a matrícula, e as taxas extremas pareciam reais em turmas muito pequenas.
    # for ano, coluna in zip(ANOS_CURTOS, COLUNAS_TAXA):
    #     valor = escola[coluna]
    #     if pd.isna(valor):
    #         indicadores += html_indicador(ano, 'ausente')
    #     else:
    #         indicadores += html_indicador(ano, '{}%'.format(formatar_decimal(valor)), cor_taxa(valor),
    #                                       '#ffffff' if valor >= 45 else COR_TEXTO)
    # #.
    # Cada taxa leva o número de alunos do ano logo abaixo; turmas pequenas ganham a dica.
    # FIX: Issue: na aba Grupos e escolas, as taxas e os alunos ficavam fora da tela e era preciso rolar a tabela para o lado.
    # for ano, coluna, coluna_matricula in zip(ANOS_CURTOS, COLUNAS_TAXA, COLUNAS_MATRICULA):
    #     valor = escola[coluna]
    #     alunos = int(escola[coluna_matricula])
    #     rodape = '{} {}'.format(formatar_inteiro(alunos), 'aluno' if alunos == 1 else 'alunos')
    #     dica = ('Só {} no ano: um aluno a mais ou a menos muda muito a taxa.'.format(rodape)
    #             if 0 < alunos <= LIMITE_POUCOS_ALUNOS else '')
    #     if pd.isna(valor):
    #         indicadores += html_indicador(ano, 'ausente', dica=dica, rodape=rodape)
    #     else:
    #         indicadores += html_indicador(ano, '{}%'.format(formatar_decimal(valor)), cor_taxa(valor),
    #                                       '#ffffff' if valor >= 45 else COR_TEXTO, dica, rodape)
    # #.
    # Os indicadores das séries vêm da Rotina html_series, a mesma do bloco abaixo da tabela.
    if com_series:
        indicadores += html_series(escola)
    #.
    # FIX.
    # FIX.

    # Silhueta, com destaque para escola de fronteira, ou o padrão do perfil incompleto.
    if escola['situacao_perfil'] == 'incompleto':
        indicadores += html_indicador('Perfil', 'incompleto', dica='Padrão {}: {}.'.format(
            escola['padrao_ausencia'], escola['padrao_descricao']))
    elif escola['silhueta_escola'] < 0:
        indicadores += html_indicador('Silhueta', formatar_decimal(escola['silhueta_escola'], 3), '#fde2c8', '#7a3405',
                                      'Escola de fronteira: poderia estar no grupo vizinho.')
    else:
        indicadores += html_indicador('Silhueta', formatar_decimal(escola['silhueta_escola'], 3),
                                      dica='Quanto maior, mais a escola se parece com o próprio grupo.')
    #.

    # Marcação de conferência, com o motivo na dica.
    if escola['conferir']:
        indicadores += html_indicador('Conferir', 'sim', '#FEF3C7', '#92400E',
                                      'Motivo: {}. Revise os dados antes de agir.'.format(escola['motivo_conferencia'].rstrip('.')))
    #.

    # Detalhes que aparecem ao passar o mouse sobre o nome da escola.
    detalhes = ['Código INEP {}.'.format(escola['CO_ENTIDADE'])]
    if escola['situacao_perfil'] == 'completo':
        if escola['maior_aumento_pp'] > 0:
            detalhes.append('Maior taxa no {}; maior aumento de {} (+{} p.p.).'.format(
                escola['ano_maior_taxa'], escola['passagem_maior_aumento'], formatar_decimal(escola['maior_aumento_pp'])))
        else:
            detalhes.append('Maior taxa no {}; a taxa não sobe entre anos seguidos.'.format(escola['ano_maior_taxa']))
    #.
    if pd.notna(escola['residuo_9ano_pp']):
        # FIX: Issue: as taxas apareciam sem a matrícula, e as taxas extremas pareciam reais em turmas muito pequenas.
        # detalhes.append('9º ano real {}%; previsto pelo modelo {}%; resíduo {} p.p. (sinal auxiliar, não é prioridade).'.format(
        #     formatar_decimal(escola['FUN_09_CAT_0']), formatar_decimal(escola['previsao_9ano']),
        #     formatar_decimal(escola['residuo_9ano_pp'])))
        alunos_9 = int(escola['QT_MAT_FUND_AF_9'])
        detalhes.append(('9º ano real {}% com {} {}; previsto pelo modelo {}%; resíduo {} p.p. '
                         '(só sinal auxiliar, não é ordem de prioridade).').format(
            formatar_decimal(escola['FUN_09_CAT_0']), formatar_inteiro(alunos_9), 'aluno' if alunos_9 == 1 else 'alunos',
            formatar_decimal(escola['previsao_9ano']), formatar_decimal(escola['residuo_9ano_pp'])))
        # FIX.
    #.
    if escola['observacao']:
        detalhes.append(escola['observacao'] + '.')
    #.

    # FIX: Issue: a silhueta ficava longe do grupo, e o grupo 3, pouco compacto, parecia tão firme quanto os outros.
    # A silhueta entra no selo do grupo, junto do nome.
    rotulo_grupo = escola['grupo_rotulo']
    if escola['situacao_perfil'] == 'completo':
        rotulo_grupo = '{}, silhueta {}'.format(rotulo_grupo, formatar_decimal(escola['silhueta_escola'], 3))
    #.
    # FIX.

    # Nome, selo do grupo, local e indicadores.
    cor_grupo = CORES_GRUPO.get(escola['grupo_rotulo'], COR_NEUTRA)
    conteudo = ('<div class="ficha"><div class="ficha-topo">'
                '<span class="ficha-nome" title="{}">{}</span>'
                '<span class="selo-grupo" style="background:{}22;border:1px solid {};">{}{}</span></div>'
                '<div class="ficha-linha">{}, rede {}, {}</div>'
                '<div class="indicadores">{}</div></div>').format(
        texto_simples(' '.join(detalhes)), escola['NO_ENTIDADE'], cor_grupo, cor_grupo, html_marca(cor_grupo),
        # FIX: Issue: a silhueta ficava longe do grupo, e o grupo 3, pouco compacto, parecia tão firme quanto os outros.
        # escola['grupo_rotulo'], escola['NO_MUNICIPIO'], escola['NO_DEPENDENCIA'].lower(), escola['NO_CATEGORIA'].lower(),
        rotulo_grupo, escola['NO_MUNICIPIO'], escola['NO_DEPENDENCIA'].lower(), escola['NO_CATEGORIA'].lower(),
        # FIX.
        indicadores)
    return html_pane(conteudo)
#.

# Rotina que reúne as opções da tabela da aba Grupos e escolas e da aba Município.
# Uma linha por clique; o clique seleciona a escola para os gráficos.
def opcoes_tabela_analise(tamanho_pagina=12):
    formatadores = {coluna: formatador_taxa() for coluna in COLUNAS_TAXA}
    formatadores.update({
        'silhueta_escola': formatador_silhueta(),
        'conferir_rotulo': formatador_selo('sim', '#FEF3C7', '#92400E'),
    })
    # FIX: Issue: as taxas apareciam sem a matrícula, e as taxas extremas pareciam reais em turmas muito pequenas.
    # cabecalho = filtros_cabecalho(
    #     ['NO_ENTIDADE', 'NO_MUNICIPIO'],
    #     ['NO_DEPENDENCIA', 'NO_CATEGORIA', 'grupo_rotulo', 'conferir_rotulo'],
    #     [(coluna, '>=', 'a partir de') for coluna in COLUNAS_TAXA] + [('silhueta_escola', '<=', 'até')])
    # return dict(titles=TITULOS_ANALISE, formatters=formatadores, header_filters=cabecalho,
    #             hidden_columns=['CO_ENTIDADE'], selectable=1,
    #             pagination='local', page_size=tamanho_pagina, show_index=False, disabled=True,
    #             layout='fit_data_stretch', frozen_columns=['NO_ENTIDADE'], theme='simple',
    #             text_align={coluna: 'center' for coluna in COLUNAS_TAXA + ['silhueta_escola']},
    #             sizing_mode='stretch_width')
    # Matrícula ao lado de cada taxa, com filtro de mínimo no cabeçalho.
    formatadores.update({coluna: formatador_alunos() for coluna in COLUNAS_MATRICULA})
    cabecalho = filtros_cabecalho(
        ['NO_ENTIDADE', 'NO_MUNICIPIO'],
        ['NO_DEPENDENCIA', 'NO_CATEGORIA', 'grupo_rotulo', 'conferir_rotulo'],
        [(coluna, '>=', 'a partir de') for coluna in COLUNAS_TAXA + COLUNAS_MATRICULA] + [('silhueta_escola', '<=', 'até')])
    return dict(titles=TITULOS_ANALISE, formatters=formatadores, header_filters=cabecalho, groups=GRUPOS_COLUNAS,
                hidden_columns=['CO_ENTIDADE'], selectable=1,
                pagination='local', page_size=tamanho_pagina, show_index=False, disabled=True,
                layout='fit_data_stretch', frozen_columns=['NO_ENTIDADE'], theme='simple',
                text_align={coluna: 'center' for coluna in COLUNAS_TAXA + COLUNAS_MATRICULA + ['silhueta_escola']},
                sizing_mode='stretch_width')
    # FIX.
#.

# Rotina que seleciona as colunas da tabela da aba Grupos e escolas.
def dados_tabela_analise(escolas):
    return escolas[list(TITULOS_ANALISE)].reset_index(drop=True)
#.

# FIX: Issue: na aba Grupos e escolas, as taxas e os alunos ficavam fora da tela e era preciso rolar a tabela para o lado.
# Rotina que seleciona as colunas da tabela enxuta, sem as taxas e os alunos das séries.
def dados_tabela_analise_enxuta(escolas):
    return escolas[list(TITULOS_ANALISE_ENXUTA)].reset_index(drop=True)
#.

# Rotina que reúne as opções da tabela enxuta, a partir das opções da tabela completa.
# Saem os grupos de colunas por ano e os formatadores, filtros e alinhamentos das colunas das séries.
def opcoes_tabela_analise_enxuta(tamanho_pagina=12):
    opcoes = opcoes_tabela_analise(tamanho_pagina)
    opcoes['titles'] = TITULOS_ANALISE_ENXUTA
    opcoes.pop('groups', None)
    for chave in ['formatters', 'header_filters', 'text_align']:
        opcoes[chave] = {coluna: valor for coluna, valor in opcoes[chave].items() if coluna not in COLUNAS_SERIES}
    #.

    # As colunas repartem a largura da coluna da esquerda, sem a barra de rolagem horizontal.
    opcoes['layout'] = 'fit_columns'
    return opcoes
#.
# FIX.

# Rotina que monta a aba Mapa, a tela inicial.
# À esquerda, o mapa dos municípios com a legenda; à direita, o card do município clicado,
# o botão Explorar município e o perfil médio dos grupos no recorte.
# O clique no mapa guarda o código do município num campo oculto, que move o card e o contorno.
def aba_mapa(escolas, bases, filtros, estatico, explorar_municipio):
    malha = bases.get('malha')
    # FIX: Issue: os ajustes e as notas do mapa ocupavam espaço permanente acima e abaixo do mapa.
    # titulo = html_pane('<span class="pilula-indicador">Média das quatro taxas por município</span>'
    #                    '<div class="subtitulo-painel">Taxa de distorção idade-série do 6º ao 9º ano. '
    #                    'Clique num município para ver o resumo dele.</div>')
    titulo = html_pane('<span class="pilula-indicador">Média das quatro taxas por município</span>'
                       '<div class="subtitulo-painel">Clique num município para ver o resumo dele.</div>')
    # FIX.

    # Sem malha, o mapa dá lugar a um aviso e o restante do painel segue igual.
    if malha is None:
        aviso = pn.pane.Alert('A malha dos municípios não foi encontrada em {} e não pôde ser baixada do IBGE. '
                              'Conecte o computador à internet e rode o painel de novo.'.format(PASTA_SAIDAS),
                              alert_type='warning', stylesheets=[CSS_COMPONENTE])
        return pn.Column(titulo, aviso, sizing_mode='stretch_width')
    #.

    # Campo oculto com o código do município clicado e o painel do mapa.
    municipio_ativo = pn.widgets.TextInput(value='', visible=False)
    # FIX: Issue: o mapa era pequeno e fixo; municípios menores ficavam difíceis de ver e de clicar.
    # mapa = pn.pane.Plotly(figura_mapa(escolas, malha), sizing_mode='stretch_width',
    #                       config={'displaylogo': False, 'responsive': True, 'scrollZoom': False})
    # Zoom pela roda do mouse e barra de ferramentas sempre visível, com aproximar, afastar e voltar ao início.
    mapa = pn.pane.Plotly(figura_mapa(escolas, malha), sizing_mode='stretch_width',
                          config={'displaylogo': False, 'responsive': True, 'scrollZoom': True,
                                  'displayModeBar': True, 'modeBarButtonsToRemove': ['toImage', 'select2d', 'lasso2d']})

    # Controle do tamanho do mapa, em pixels de altura.
    tamanho_mapa = pn.widgets.IntSlider(name='Tamanho do mapa (altura em pixels)', start=ALTURA_MAPA_MINIMA,
                                        end=ALTURA_MAPA_MAXIMA, step=50, value=ALTURA_MAPA, stylesheets=[CSS_COMPONENTE])
    dica_zoom = html_pane('<div class="nota">Use a roda do mouse ou os botões no canto do mapa para aproximar; '
                          'arraste para mover. A casinha volta ao estado inteiro.</div>')
    # FIX.
    perfis = componente(lambda parte: pane_plotly(figura_perfis(parte, altura=300)), escolas, filtros, estatico)

    # FIX: Issue: os ajustes e as notas do mapa ocupavam espaço permanente acima e abaixo do mapa.
    # Nota sobre a cor dos municípios, mostrada só com a caixa Mostrar explicações.
    nota_mapa = explicacao(NOTA_MAPA)
    # FIX.

    # Na versão estática, o card resume o estado e o mapa fica só com a dica ao passar o mouse.
    if estatico:
        card = componente_card_municipio(escolas, '', estatico=True)
        direita = pn.Column(card, perfis, sizing_mode='stretch_width', min_width=420)
        # FIX: Issue: o mapa era pequeno e fixo; municípios menores ficavam difíceis de ver e de clicar.
        # esquerda = pn.Column(mapa, html_pane(html_legenda_mapa()), sizing_mode='stretch_width', min_width=520)
        # Na versão estática o zoom funciona no navegador; o controle de tamanho precisa da versão servida.
        # FIX: Issue: os ajustes e as notas do mapa ocupavam espaço permanente acima e abaixo do mapa.
        # esquerda = pn.Column(dica_zoom, mapa, html_pane(html_legenda_mapa()), sizing_mode='stretch_width', min_width=520)
        esquerda = pn.Column(mapa, html_pane(html_legenda_mapa()), nota_mapa, bloco_recolhido('Ajustes do mapa', dica_zoom),
                             sizing_mode='stretch_width', min_width=520)
        # FIX.
        # FIX.
        return pn.Column(titulo, pn.Row(esquerda, direita, sizing_mode='stretch_width'), sizing_mode='stretch_width')
    #.

    # Guarda o código do município clicado.
    def ao_clicar(evento):
        pontos = (evento.new or {}).get('points', [])
        if pontos and pontos[0].get('location'):
            municipio_ativo.value = str(pontos[0]['location'])
        #.
    #.
    mapa.param.watch(ao_clicar, 'click_data')

    # FIX: Issue: o mapa era pequeno e fixo; municípios menores ficavam difíceis de ver e de clicar.
    # # Redesenha o mapa a cada mudança de filtro ou de município clicado.
    # def atualizar_mapa(codigo, **valores):
    #     mapa.object = figura_mapa(filtrar(escolas, **valores), malha, codigo)
    # #.
    # pn.bind(atualizar_mapa, codigo=municipio_ativo.param.value, watch=True, **filtros)
    # Redesenha o mapa a cada mudança de filtro, de município clicado ou de tamanho.
    def atualizar_mapa(codigo, altura, **valores):
        mapa.object = figura_mapa(filtrar(escolas, **valores), malha, codigo, altura)
    #.
    pn.bind(atualizar_mapa, codigo=municipio_ativo.param.value, altura=tamanho_mapa.param.value_throttled,
            watch=True, **filtros)
    # FIX.

    # Card do município clicado, refeito a cada clique ou filtro.
    def card(codigo, **valores):
        return componente_card_municipio(filtrar(escolas, **valores), codigo)
    #.

    # FIX: Issue: o gráfico dos grupos não mudava com o clique no município do mapa.
    # Perfil dos grupos com o município clicado sobreposto, refeito a cada clique ou filtro.
    def perfis_municipio(codigo, **valores):
        parte = filtrar(escolas, **valores)
        municipio = parte[parte['codigo_municipio'] == codigo] if codigo else None
        return pane_plotly(figura_perfis(parte, altura=300, municipio=municipio))
    #.
    # FIX.

    # Botões do card: abrir o detalhamento do município e voltar ao estado.
    nomes = escolas.drop_duplicates('codigo_municipio').set_index('codigo_municipio')['NO_MUNICIPIO'].to_dict()
    botao_explorar = pn.widgets.Button(name='Explorar município', button_type='primary', stylesheets=[CSS_COMPONENTE])
    botao_estado = pn.widgets.Button(name='Ver o estado', button_type='light', stylesheets=[CSS_COMPONENTE])

    # Aplica o filtro do município clicado e abre a aba Município.
    def ao_explorar(evento):
        explorar_municipio(nomes.get(municipio_ativo.value))
    #.
    botao_explorar.on_click(ao_explorar)

    # Limpa o município clicado e o card volta a resumir o recorte.
    def ao_ver_estado(evento):
        municipio_ativo.value = ''
    #.
    botao_estado.on_click(ao_ver_estado)

    # Montagem: mapa e legenda à esquerda; card, botões e perfis à direita.
    # FIX: Issue: o mapa era pequeno e fixo; municípios menores ficavam difíceis de ver e de clicar.
    # esquerda = pn.Column(mapa, html_pane(html_legenda_mapa()), sizing_mode='stretch_width', min_width=520)
    # FIX: Issue: os ajustes e as notas do mapa ocupavam espaço permanente acima e abaixo do mapa.
    # esquerda = pn.Column(tamanho_mapa, dica_zoom, mapa, html_pane(html_legenda_mapa()),
    #                      sizing_mode='stretch_width', min_width=520)
    # O controle de tamanho e a dica de zoom ficam no bloco recolhido Ajustes do mapa, abaixo da legenda.
    esquerda = pn.Column(mapa, html_pane(html_legenda_mapa()), nota_mapa,
                         bloco_recolhido('Ajustes do mapa', tamanho_mapa, dica_zoom),
                         sizing_mode='stretch_width', min_width=520)
    # FIX.
    # FIX.
    direita = pn.Column(pn.bind(card, codigo=municipio_ativo.param.value, **filtros),
                        pn.Row(botao_explorar, botao_estado, sizing_mode='stretch_width'),
                        # FIX: Issue: o gráfico dos grupos não mudava com o clique no município do mapa.
                        # perfis, sizing_mode='stretch_width', min_width=420)
                        pn.bind(perfis_municipio, codigo=municipio_ativo.param.value, **filtros),
                        sizing_mode='stretch_width', min_width=420)
                        # FIX.
    return pn.Column(titulo, pn.Row(esquerda, direita, sizing_mode='stretch_width'), municipio_ativo,
                     sizing_mode='stretch_width')
#.

# Rotina que monta a aba Município, o detalhamento no estilo da página de município do QEdu.
# Trilha de navegação e cartões no topo; comparativo com o estado e tabela à esquerda;
# cartão fixo Como a escola cai no grupo à direita.
def aba_municipio(escolas, bases, filtros, estatico):
    # Topo e comparativo com o estado, refeitos a cada filtro.
    def topo(parte):
        return componente_topo_municipio(parte, escolas)
    #.

    # Comparativo do recorte com o Maranhão.
    def comparativo(parte):
        return pane_plotly(figura_comparativo(parte, escolas))
    #.
    # FIX: Issue: a tabela ficava presa na coluna da esquerda, com espaço vazio à direita e colunas cortadas.
    # tabela = tabela_ligada(escolas, dados_tabela_analise, filtros, estatico, **opcoes_tabela_analise(10))
    # esquerda = pn.Column(componente(comparativo, escolas, filtros, estatico),
    #                      html_pane('<div class="titulo-secao">Escolas do recorte</div>'),
    #                      menu_download(tabela, 'escolas_municipio.csv'), tabela,
    #                      sizing_mode='stretch_width', min_width=620)
    # direita = pn.Column(componente_como_ler(bases['grupos']), sizing_mode='stretch_width', min_width=360)
    # return pn.Column(componente(topo, escolas, filtros, estatico),
    #                  pn.Row(esquerda, direita, sizing_mode='stretch_width'), sizing_mode='stretch_width')
    # Tabela com as colunas repartindo toda a largura da página.
    opcoes = opcoes_tabela_analise(10)
    opcoes['layout'] = 'fit_columns'
    tabela = tabela_ligada(escolas, dados_tabela_analise, filtros, estatico, **opcoes)

    # Comparativo e cartão Como a escola cai no grupo lado a lado; a tabela ocupa a largura inteira embaixo.
    esquerda = pn.Column(componente(comparativo, escolas, filtros, estatico), sizing_mode='stretch_width', min_width=620)
    direita = pn.Column(componente_como_ler(bases['grupos']), sizing_mode='stretch_width', min_width=360)
    # FIX: Issue: faltava espaço entre as seções, e os blocos pareciam colados uns nos outros.
    # return pn.Column(componente(topo, escolas, filtros, estatico),
    #                  pn.Row(esquerda, direita, sizing_mode='stretch_width'),
    #                  html_pane('<div class="titulo-secao">Escolas do recorte</div>'),
    #                  menu_download(tabela, 'escolas_municipio.csv'), tabela, sizing_mode='stretch_width')
    return pn.Column(componente(topo, escolas, filtros, estatico), espaco(),
                     pn.Row(esquerda, direita, sizing_mode='stretch_width'), espaco(),
                     html_pane('<div class="titulo-secao">Escolas do recorte</div>'),
                     menu_download(tabela, 'escolas_municipio.csv'), tabela, sizing_mode='stretch_width')
    # FIX.
    # FIX.
#.

# Rotina que monta a aba Grupos e escolas, com tudo visível na mesma tela.
# Em cima, os cartões dos grupos; no meio, a tabela à esquerda e a ficha com o perfil à direita;
# embaixo, as barras do ano de maior taxa e da passagem com maior aumento.
def aba_analise(escolas, bases, filtros, estatico):
    # FIX: Issue: na aba Grupos e escolas, as taxas e os alunos ficavam fora da tela e era preciso rolar a tabela para o lado.
    # tabela = tabela_ligada(escolas, dados_tabela_analise, filtros, estatico, **opcoes_tabela_analise())
    # Na versão servida, a tabela fica enxuta e as séries aparecem abaixo dela ao clicar numa escola.
    # Na estática o clique não funciona, então a tabela mantém as taxas e os alunos.
    if estatico:
        tabela = tabela_ligada(escolas, dados_tabela_analise, filtros, estatico, **opcoes_tabela_analise())
    else:
        tabela = tabela_ligada(escolas, dados_tabela_analise_enxuta, filtros, estatico, **opcoes_tabela_analise_enxuta())
    #.
    # FIX.

    # Cartões dos grupos, com o grupo da escola selecionada destacado.
    def cartoes_grupos(parte, escola):
        return componente_cartoes_grupos(parte, bases['grupos'], None if escola is None else escola['grupo_rotulo'])
    #.

    # Ficha da escola selecionada.
    def ficha(parte, escola):
        # FIX: Issue: na aba Grupos e escolas, as taxas e os alunos ficavam fora da tela e era preciso rolar a tabela para o lado.
        # return componente_ficha(escola, estatico)
        # Na versão servida, as taxas ficam no bloco das séries, e a ficha não as repete.
        return componente_ficha(escola, estatico, com_series=estatico)
        # FIX.
    #.

    # FIX: Issue: na aba Grupos e escolas, as taxas e os alunos ficavam fora da tela e era preciso rolar a tabela para o lado.
    # Taxas e alunos de cada série da escola selecionada, abaixo da tabela.
    def series(parte, escola):
        return componente_series(escola)
    #.
    # FIX.

    # Perfil médio dos grupos com a escola sobreposta.
    def linhas_perfis(parte, escola):
        return pane_plotly(figura_perfis(parte, escola, altura=360))
    #.

    # Ano de maior taxa com a barra da escola contornada.
    def barras_ano(parte, escola):
        return pane_plotly(figura_distribuicao(parte, 'ano_maior_taxa', ANOS, 'Ano com a maior taxa, dentro de cada grupo',
                                               'Ano de maior taxa', escola, altura=320))
    #.

    # Passagem com maior aumento com a barra da escola contornada.
    def barras_passagem(parte, escola):
        return pane_plotly(figura_distribuicao(parte, 'passagem_maior_aumento', PASSAGENS,
                                               'Passagem com o maior aumento, dentro de cada grupo',
                                               'Passagem entre anos', escola, altura=320))
    #.

    # Coluna da esquerda: resumo, download, tabela e explicação de como ler.
    legenda = explicacao('Clique numa linha para ver a escola na ficha, nos cartões e nos gráficos. Cor da célula: quanto '
                         'mais escura, maior a taxa. Silhueta negativa indica escola de fronteira, que poderia estar no '
                         'grupo vizinho. Passe o mouse sobre os cartões e a ficha para ver os detalhes. '
                         # FIX: Issue: as taxas apareciam sem a matrícula, e as taxas extremas pareciam reais em turmas muito pequenas.
                         # FIX: Issue: a explicação citava a coluna Alunos, que na versão servida saiu da tabela e foi para os cartões das séries.
                         # 'Ao lado de cada taxa, a coluna Alunos traz a matrícula do ano; em cinza, turmas com até '
                         # '{} alunos, em que um aluno muda muito a taxa. '.format(LIMITE_POUCOS_ALUNOS) +
                         + ('Ao lado de cada taxa, a coluna Alunos traz a matrícula do ano; ' if estatico else
                          'Ao clicar numa escola, os cartões abaixo da tabela trazem a taxa e os alunos de cada série; ') +
                         'turmas com até {} alunos, em que um aluno muda muito a taxa, ganham a dica. '.format(LIMITE_POUCOS_ALUNOS) +
                         # FIX.
                         # FIX.
                         # FIX: Issue: a frase sobre as taxas extremas alongava o resumo acima das tabelas.
                         texto_extremos(escolas) +
                         # FIX.
                         'A tabela completa, '
                         'com todas as colunas, está na aba Escolas (detalhe).')
    # FIX: Issue: na aba Grupos e escolas, as taxas e os alunos ficavam fora da tela e era preciso rolar a tabela para o lado.
    # esquerda = pn.Column(componente(resumo_escolas, escolas, filtros, estatico),
    #                      menu_download(tabela, 'escolas_filtradas.csv'), tabela, legenda,
    #                      sizing_mode='stretch_width', min_width=620)
    # O bloco das séries entra logo abaixo da tabela, só na versão servida.
    itens_esquerda = [componente(resumo_escolas, escolas, filtros, estatico),
                      menu_download(tabela, 'escolas_filtradas.csv'), tabela]
    if not estatico:
        itens_esquerda.append(componente_selecao(series, escolas, filtros, tabela, estatico))
    #.
    esquerda = pn.Column(*itens_esquerda, legenda, sizing_mode='stretch_width', min_width=620)
    # FIX.

    # Coluna da direita: ficha da escola e perfil médio dos grupos.
    direita = pn.Column(componente_selecao(ficha, escolas, filtros, tabela, estatico),
                        componente_selecao(linhas_perfis, escolas, filtros, tabela, estatico),
                        sizing_mode='stretch_width', min_width=480)
    introducao = explicacao(
        'Os cartões mostram os quatro grupos formados pelo perfil das taxas do 6º ao 9º ano. As linhas do gráfico são a '
        'taxa média de cada grupo; a escola selecionada entra tracejada. As barras mostram, dentro de cada grupo, em que '
        'ano a taxa é maior e entre quais anos ela mais cresce. Todos os componentes seguem os filtros do topo.')
    # FIX: Issue: faltava espaço entre as seções, e os blocos pareciam colados uns nos outros.
    # return pn.Column(
    #     introducao,
    #     componente_selecao(cartoes_grupos, escolas, filtros, tabela, estatico),
    #     pn.Row(esquerda, direita, sizing_mode='stretch_width'),
    #     pn.Row(componente_selecao(barras_ano, escolas, filtros, tabela, estatico),
    #            componente_selecao(barras_passagem, escolas, filtros, tabela, estatico), sizing_mode='stretch_width'),
    #     sizing_mode='stretch_width')
    return pn.Column(
        introducao,
        componente_selecao(cartoes_grupos, escolas, filtros, tabela, estatico),
        espaco(),
        pn.Row(esquerda, direita, sizing_mode='stretch_width'),
        espaco(),
        pn.Row(componente_selecao(barras_ano, escolas, filtros, tabela, estatico),
               componente_selecao(barras_passagem, escolas, filtros, tabela, estatico), sizing_mode='stretch_width'),
        sizing_mode='stretch_width')
    # FIX.
#.

# Rotina que monta a aba Escolas, com a tabela de leitura direta.
def aba_escolas(escolas, filtros, estatico):
    # FIX: Issue: a tabela de detalhe abria com todas as colunas, inclusive as menos usadas.
    # tabela = tabela_ligada(escolas, dados_tabela_escolas, filtros, estatico, **opcoes_tabela_escolas())
    # Na versão servida, as colunas menos usadas começam escondidas; na estática, todas aparecem.
    opcoes = opcoes_tabela_escolas()
    if not estatico:
        opcoes['hidden_columns'] = list(COLUNAS_OCULTAS_DETALHE)
    #.
    tabela = tabela_ligada(escolas, dados_tabela_escolas, filtros, estatico, **opcoes)
    # FIX.
    legenda = explicacao(
        'Cor da célula: quanto mais escura, maior a taxa de distorção do ano. '
        'Silhueta negativa indica escola de fronteira, que poderia estar no grupo vizinho. '
        # FIX: Issue: as taxas apareciam sem a matrícula, e as taxas extremas pareciam reais em turmas muito pequenas.
        'Ao lado de cada taxa, a coluna Alunos traz a matrícula do ano; em cinza, turmas com até {} alunos, '
        'em que um aluno muda muito a taxa. '.format(LIMITE_POUCOS_ALUNOS) +
        # FIX.
        # FIX: Issue: a frase sobre as taxas extremas alongava o resumo acima das tabelas.
        texto_extremos(escolas) +
        # FIX.
        'Conferir marca escolas cuja média das quatro taxas fica a mais de 2 p.p. da taxa agregada, ou com o 9º ano zerado; '
        'revise os dados antes de agir. O resíduo do 9º ano é só um sinal auxiliar, nunca uma ordem de prioridade. '
        'O CSV baixado traz as linhas que passaram pelos filtros do cabeçalho.')
    # FIX: Issue: a tabela de detalhe abria com todas as colunas, inclusive as menos usadas.
    # return pn.Column(componente(resumo_escolas, escolas, filtros, estatico),
    #                  menu_download(tabela, 'escolas_filtradas.csv'), tabela, legenda, sizing_mode='stretch_width')
    if estatico:
        return pn.Column(componente(resumo_escolas, escolas, filtros, estatico),
                         menu_download(tabela, 'escolas_filtradas.csv'), tabela, legenda, sizing_mode='stretch_width')
    #.

    # Caixa que mostra ou esconde Observação e Aumento (p.p.).
    todas_colunas = pn.widgets.Checkbox(name='Mostrar todas as colunas', value=False, width=260, sizing_mode='fixed',
                                        margin=(36, 10, 10, 10), stylesheets=[CSS_COMPONENTE])

    # Atualiza as colunas escondidas da tabela a cada clique na caixa.
    def ao_mostrar_colunas(evento):
        tabela.hidden_columns = [] if evento.new else list(COLUNAS_OCULTAS_DETALHE)
    #.
    todas_colunas.param.watch(ao_mostrar_colunas, 'value')
    return pn.Column(componente(resumo_escolas, escolas, filtros, estatico),
                     menu_download(tabela, 'escolas_filtradas.csv', todas_colunas), tabela, legenda,
                     sizing_mode='stretch_width')
    # FIX.
#.

# Rotina que escreve a linha de resumo dos perfis incompletos no recorte filtrado.
def titulo_incompletos(escolas):
    incompletas = int((escolas['situacao_perfil'] == 'incompleto').sum())
    return html_pane('<div class="titulo-secao">Fora do agrupamento: {} escolas ({}% do recorte filtrado)</div>'.format(
        formatar_inteiro(incompletas), formatar_decimal(porcentagem(incompletas, len(escolas)))))
#.

# Rotina que monta o quadro dos padrões de ausência, com a proporção sobre as incompletas e sobre o recorte.
def quadro_padroes(escolas):
    incompletas = escolas[escolas['situacao_perfil'] == 'incompleto']
    if incompletas.empty:
        return html_pane('<div class="nota">Nenhuma escola com perfil incompleto no filtro atual.</div>')
    #.
    contagem = incompletas.groupby(['padrao_ausencia', 'padrao_descricao']).size().sort_values(ascending=False)
    linhas = [(padrao, descricao, formatar_inteiro(quantidade),
               '{}%'.format(formatar_decimal(porcentagem(quantidade, len(incompletas)))),
               '{}%'.format(formatar_decimal(porcentagem(quantidade, len(escolas)))))
              for (padrao, descricao), quantidade in contagem.items()]
    return html_pane(html_tabela(linhas, ['Padrão', 'O que falta', 'Escolas', '% das incompletas', '% do recorte'],
                                 ['left', 'left', 'right', 'right', 'right']))
#.

# Rotina que cria um bloco recolhido, aberto com um clique no título.
def bloco_recolhido(titulo, *objetos):
    return pn.Card(*objetos, title=titulo, collapsed=True, sizing_mode='stretch_width', stylesheets=[CSS_COMPONENTE])
#.

# Rotina que monta a aba Perfis incompletos: resumo, gráfico em destaque, quadro recolhido e lista.
def aba_incompletos(escolas, filtros, estatico):
    # Gráfico dos padrões de ausência.
    def barras_padroes(parte):
        return pane_plotly(figura_padroes(parte[parte['situacao_perfil'] == 'incompleto']))
    #.
    tabela = tabela_ligada(escolas, dados_tabela_incompletos, filtros, estatico, **opcoes_tabela_incompletos())
    texto = explicacao(
        'Estas escolas não têm as quatro taxas publicadas, em geral porque não ofertam todos os anos do 6º ao 9º. '
        'Ficam fora do agrupamento e não recebem valores estimados (sem imputação). O padrão tem quatro dígitos, '
        'do 6º ao 9º ano: 1 indica taxa publicada e 0 indica taxa ausente. Exemplo: 0111 é uma escola sem a taxa do 6º ano.')
    # FIX: Issue: faltava espaço entre as seções, e os blocos pareciam colados uns nos outros.
    # return pn.Column(
    #     componente(titulo_incompletos, escolas, filtros, estatico),
    #     texto,
    #     componente(barras_padroes, escolas, filtros, estatico),
    #     bloco_recolhido('Quadro dos padrões de ausência', componente(quadro_padroes, escolas, filtros, estatico)),
    #     html_pane('<div class="titulo-secao">Lista das escolas com perfil incompleto</div>'),
    #     menu_download(tabela, 'escolas_perfil_incompleto.csv'), tabela, sizing_mode='stretch_width')
    return pn.Column(
        componente(titulo_incompletos, escolas, filtros, estatico),
        texto,
        componente(barras_padroes, escolas, filtros, estatico),
        bloco_recolhido('Quadro dos padrões de ausência', componente(quadro_padroes, escolas, filtros, estatico)),
        espaco(),
        html_pane('<div class="titulo-secao">Lista das escolas com perfil incompleto</div>'),
        menu_download(tabela, 'escolas_perfil_incompleto.csv'), tabela, sizing_mode='stretch_width')
    # FIX.
#.

# Rotina que monta a aba Características da escola.
# Os resultados vêm do modelo ajustado com todo o estado e não mudam com os filtros.
def aba_caracteristicas(bases):
    regressao = bases['regressao']
    avaliacao = bases['avaliacao'].set_index('criterio')['resultado']
    linear = regressao[(regressao['teste'] == 'repetida') & (regressao['modelo'] == 'linear')].iloc[0]
    trivial = regressao[(regressao['teste'] == 'repetida') & (regressao['modelo'] == 'trivial')].iloc[0]
    antes_depois = bases['antes_depois'].set_index('recorte')

    # Mensagem principal, sempre visível: o R² baixo e o que falta medir.
    aviso = pn.pane.Alert(
        ('**As características da escola explicam cerca de {}% da taxa do 9º ano** (R² de {}). '
         'Use o resíduo só como sinal auxiliar, nunca como ordem de prioridade. '
         'Faltam dados de turma, professores e contexto dos alunos (ATU, IRD, AFD e INSE).').format(
            formatar_decimal(100 * linear['r2']), formatar_decimal(linear['r2'], 3)),
        alert_type='warning', sizing_mode='stretch_width', stylesheets=[CSS_COMPONENTE])

    # Sentido de cada associação, em palavras.
    linhas_sentido = []
    for _, linha in bases['coeficientes'].sort_values('coef_medio_pp').iterrows():
        sentido = 'escolas com mais {} tendem a ter menos distorção' if linha['coef_medio_pp'] < 0 else \
            'escolas com mais {} tendem a ter mais distorção'
        linhas_sentido.append((NOMES_ATRIBUTOS.get(linha['atributo'], linha['atributo']),
                               '{} p.p.'.format(formatar_decimal(linha['coef_medio_pp'], 2)),
                               sentido.format(TERMOS_ATRIBUTOS.get(linha['atributo'], linha['atributo'])),
                               '{}%'.format(formatar_decimal(linha['mesmo_sinal_%'], 0))))
    #.
    quadro_sentido = html_tabela(linhas_sentido, ['Característica', 'Coeficiente', 'Sentido', 'Mesmo sinal nas dobras'],
                                 ['left', 'right', 'left', 'right'])

    # Confronto com o modelo trivial e mudança de recorte.
    texto_confronto = (
        '<div class="texto">Na validação repetida, o erro médio da regressão é de {} p.p., contra {} p.p. do modelo trivial. '
        'Com dobras separadas por município, a vantagem {}. Incluir rede e localização eleva o R² para {}. '
        'No recorte de São Luís ({} escolas), a regressão perdia para o trivial (R² de {}); com todo o Maranhão '
        '({} escolas) passa a vencer, mas com R² de {}.</div>').format(
        formatar_decimal(linear['rmse'], 2), formatar_decimal(trivial['rmse'], 2),
        'se mantém' if avaliacao['Vantagem mantida com dobras por município'] == 'sim' else 'não se mantém',
        formatar_decimal(regressao[regressao['modelo'] == 'linear + rede + localização']['r2'].iloc[0], 3),
        formatar_inteiro(antes_depois.loc['São Luís', 'escolas']), formatar_decimal(antes_depois.loc['São Luís', 'r2_linear'], 3),
        formatar_inteiro(antes_depois.loc['Maranhão', 'escolas']), formatar_decimal(antes_depois.loc['Maranhão', 'r2_linear'], 3))
    linhas_regressao = [(linha['teste'], linha['modelo'], formatar_decimal(linha['rmse'], 2), formatar_decimal(linha['mae'], 2),
                         formatar_decimal(linha['r2'], 3)) for _, linha in regressao.iterrows()]
    quadro_regressao = html_tabela(linhas_regressao, ['Validação', 'Modelo', 'RMSE (p.p.)', 'MAE (p.p.)', 'R²'],
                                   ['left', 'left', 'right', 'right', 'right'])

    # Variáveis que faltaram e onde buscá-las.
    quadro_ausentes = html_tabela(VARIAVEIS_AUSENTES, ['Sigla', 'Indicador', 'O que mede', 'Onde buscar'])
    texto_ausentes = ('<div class="texto">O baixo poder explicativo é esperado: a regressão usou só características físicas '
                      'da escola. Faltaram indicadores ligados à turma, aos professores e ao contexto dos alunos, '
                      'que o INEP publica por escola e podem entrar numa próxima rodada.</div>')

    # Explicações de como ler os dois gráficos.
    explicacao_coeficientes = explicacao(
        'Cada barra mostra quanto a taxa do 9º ano muda, em p.p., para cada desvio padrão a mais na característica, '
        'com as demais fixas. Barra negativa: escolas com mais daquela característica tendem a ter menos distorção. '
        'A linha cinza é a variação do coeficiente entre as dobras da validação. Associação não é causa.')
    explicacao_erro = explicacao(
        'O modelo trivial prevê a média do estado para todas as escolas. Cada barra mostra o erro médio da previsão '
        'da taxa do 9º ano em escolas que o modelo não viu; quanto menor, melhor. A regressão erra um pouco menos '
        'que o trivial, o que confirma uma associação real, mas pequena.')

    # Tela principal com a mensagem e os dois gráficos; quadros e textos longos no bloco recolhido.
    detalhes = bloco_recolhido(
        'Detalhes técnicos',
        html_pane('<div class="titulo-secao">Sentido de cada associação</div>' + quadro_sentido),
        html_pane('<div class="titulo-secao">Confronto com o modelo trivial</div>' + texto_confronto + quadro_regressao),
        html_pane('<div class="titulo-secao">Variáveis que faltaram e onde buscá-las</div>' + texto_ausentes + quadro_ausentes))
    # FIX: Issue: faltava espaço entre as seções, e os blocos pareciam colados uns nos outros.
    # return pn.Column(
    #     aviso,
    #     pane_plotly(figura_coeficientes(bases['coeficientes'])),
    #     explicacao_coeficientes,
    #     pane_plotly(figura_regressao(regressao)),
    #     explicacao_erro,
    #     detalhes,
    #     sizing_mode='stretch_width')
    return pn.Column(
        aviso,
        pane_plotly(figura_coeficientes(bases['coeficientes'])),
        explicacao_coeficientes,
        espaco(),
        pane_plotly(figura_regressao(regressao)),
        explicacao_erro,
        espaco(),
        detalhes,
        sizing_mode='stretch_width')
    # FIX.
#.

# Rotina que monta a aba Sobre, com o método em linguagem simples, as fontes e a versão da base.
def aba_sobre(bases, escolas):
    escolha_k = bases['escolha_k']
    avaliacao = bases['avaliacao'].set_index('criterio')['resultado']
    consistencia_recalculada = calcular_consistencia(escolas)
    metodo = (
        '<div class="titulo-secao">Como o painel foi feito</div>'
        '<div class="texto">O painel segue o CRISP-DM. Para cada escola pública do Maranhão com anos finais, '
        'o INEP publica a taxa de distorção idade-série do 6º ao 9º ano: a parcela de alunos com dois anos ou mais '
        'de atraso em relação à idade esperada. As escolas com as quatro taxas foram separadas em {k} grupos pelo '
        'formato do perfil (K-Means), escolhendo o número de grupos pela silhueta ({silhueta}) e conferindo a '
        'estabilidade em 20 sementes (ARI médio de {ari}). A silhueta de cada escola mede o quanto ela se parece com o '
        'próprio grupo; valores negativos indicam escolas de fronteira. As escolas sem as quatro taxas ficam à parte, '
        'sem valores estimados. Uma regressão linear testou se características da escola explicam a taxa do 9º ano. '
        'No mapa, cada município recebe a média das quatro taxas das suas escolas com perfil completo.</div>'
    ).format(k=4, silhueta=formatar_decimal(escolha_k.set_index('k').loc[4, 'silhueta'], 3),
             ari=formatar_decimal(float(avaliacao.filter(like='ARI').iloc[0]), 3))
    consistencia = (
        '<div class="titulo-secao">Nota sobre a consistência dos dados</div>'
        '<div class="texto">No estado, só {fase4}% das escolas com perfil completo têm a média das quatro taxas a até '
        '{limite} p.p. da taxa agregada dos anos finais publicada pelo INEP. Por isso as escolas fora desse limite, '
        'ou com a taxa do 9º ano zerada, estão marcadas para conferência. O valor de {fase4}% é o registrado na fase 4; '
        # FIX: Issue: a consistência era recalculada sem arredondar a diferença e dava 77,3% em vez de 77,4%.
        # 'o recálculo com as taxas do arquivo, arredondadas para uma casa decimal, dá {recalculo}%.</div>'
    # ).format(fase4=formatar_decimal(CONSISTENCIA_FASE4), limite=LIMITE_CONSISTENCIA_PP,
    #          recalculo=formatar_decimal(consistencia_recalculada))
        'o recálculo com o arquivo atual, com a diferença arredondada para 2 casas antes da comparação com '
        '{limite} p.p., dá {recalculo}% e marca {conferir} escolas. Parte das taxas extremas vem de turmas pequenas: '
        'nas {extremas} escolas com o 9º ano em 0% ou 100%, a mediana é de {mediana} alunos no 9º ano. '
        'Por isso o painel mostra a matrícula de cada ano ao lado da taxa.</div>'
    ).format(fase4=formatar_decimal(CONSISTENCIA_FASE4), limite=LIMITE_CONSISTENCIA_PP,
             recalculo=formatar_decimal(consistencia_recalculada), conferir=formatar_inteiro(escolas['conferir'].sum()),
             extremas=formatar_inteiro(resumir_extremos(escolas)[0]), mediana=formatar_mediana(resumir_extremos(escolas)[1]))
    # FIX.
    fontes = (
        '<div class="titulo-secao">Fontes</div>'
        '<div class="texto">INEP, Indicadores Educacionais: Taxas de Distorção Idade-Série por escola, {ano}. '
        'INEP, Censo Escolar da Educação Básica {ano}: Tabela de Escola (características das escolas). '
        'IBGE, API de malhas territoriais: limites municipais do Maranhão. '
        'O visual se inspira no portal QEdu.</div>'
    ).format(ano=ANO_CENSO)
    linhas_k = [(int(linha['k']), formatar_decimal(linha['inercia'], 1), formatar_decimal(linha['silhueta'], 3),
                 formatar_inteiro(linha['menor_grupo'])) for _, linha in escolha_k.iterrows()]
    quadro_k = html_tabela(linhas_k, ['Grupos (k)', 'Inércia', 'Silhueta', 'Menor grupo'], ['right'] * 4)
    linhas_hash = [(linha['arquivo'], '<code>{}</code>'.format(linha['md5_calculado']),
                    'confere' if linha['confere'] else '<span class="alerta-versao">não confere</span>')
                   for _, linha in bases['hashes'].iterrows()]
    quadro_hash = html_tabela(linhas_hash, ['Arquivo da fase 4', 'MD5', 'Conferência com hashes_fase4.json'])
    versao = ('<div class="titulo-secao">Data e versão</div>'
              '<div class="texto">Dados de {ano}. Painel gerado em {data}. Versão da base: <code>{versao}</code>.</div>').format(
        ano=ANO_CENSO, data=datetime.date.today().strftime('%d/%m/%Y'), versao=bases['versao'])
    # FIX: Issue: a silhueta ficava longe do grupo, e o grupo 3, pouco compacto, parecia tão firme quanto os outros.
    # Quadro da silhueta média e das escolas de fronteira em cada grupo.
    linhas_silhueta = []
    for rotulo, cor in CORES_GRUPO.items():
        parte = escolas[escolas['grupo_rotulo'] == rotulo]
        fronteira = int((parte['silhueta_escola'] < 0).sum())
        situacao = 'pouco compacto' if parte['silhueta_escola'].mean() < SILHUETA_POUCO_COMPACTO else 'compacto'
        linhas_silhueta.append((html_marca(cor) + rotulo, formatar_inteiro(len(parte)),
                                formatar_decimal(parte['silhueta_escola'].mean(), 3), formatar_inteiro(fronteira),
                                '{}%'.format(formatar_decimal(porcentagem(fronteira, len(parte)))), situacao))
    #.
    silhuetas = ('<div class="titulo-secao">Silhueta por grupo</div>'
                 '<div class="texto">A silhueta média abaixo de {} indica grupo pouco compacto: o perfil médio do grupo '
                 'deve ser lido como tendência, e a silhueta de cada escola, na tabela e na ficha, diz o quanto ela se '
                 'parece com o grupo.</div>').format(formatar_decimal(SILHUETA_POUCO_COMPACTO, 2)) + html_tabela(
        linhas_silhueta, ['Grupo', 'Escolas', 'Silhueta média', 'De fronteira', '% de fronteira', 'Leitura'],
        ['left', 'right', 'right', 'right', 'right', 'left'])
    # FIX.
    # FIX: Issue: a aba Sobre mostrava todos os quadros abertos de uma vez.
    # return pn.Column(
    #     html_pane(metodo + silhuetas + consistencia + fontes),
    #     pn.Row(html_pane('<div class="titulo-secao">Escolha do número de grupos</div>' + quadro_k),
    #            html_pane(versao + quadro_hash)),
    #     sizing_mode='stretch_width')
    # Método, fontes e versão ficam à vista; os quadros vão para blocos recolhidos, com o assunto no título.
    # FIX: Issue: a aba Sobre não dizia para que serve o painel, em que disciplina foi feito, nem como se estima o número de alunos com distorção.
    # return pn.Column(
    #     html_pane(metodo),
    #     espaco(),
    # Descritivo do painel e da disciplina, no topo da aba.
    descritivo = (
        '<div class="titulo-secao">Sobre este painel</div>'
        '<div class="texto">Este painel mostra a distorção idade-série nos anos finais do ensino fundamental das escolas '
        'públicas do Maranhão, com uma linha por escola e o grupo de perfil a que cada uma pertence. Foi pensado para '
        'a equipe da secretaria localizar as escolas e os anos em que o atraso escolar se concentra e planejar ações '
        'de correção de fluxo, sem precisar executar código.</div>'
        # FIX: Issue: o descritivo não trazia o professor da disciplina nem o autor do painel.
        # '<div class="texto" style="margin-top:8px;">O painel foi desenvolvido na disciplina Tópicos Avançados em '
        # 'Computação Aplicada 1 (TECA1), Ciência de Dados, como trabalho para obtenção de créditos do Doutorado em '
        # 'Ciência da Computação do Programa de Pós-Graduação em Ciência da Computação (PPGCC) da Universidade Federal '
        # 'do Maranhão (UFMA).</div>')
        '<div class="texto" style="margin-top:8px;">O painel contempla a disciplina {disciplina}, ministrada pelo '
        '{professor}, e foi desenvolvido para obtenção de créditos do Doutorado em Ciência da Computação do Programa de '
        'Pós-Graduação em Ciência da Computação (PPGCC) da Universidade Federal do Maranhão (UFMA).</div>'
        '<div class="texto" style="margin-top:8px;"><b>Autor:</b> {autor}</div>').format(
        disciplina=DISCIPLINA, professor=PROFESSOR, autor=AUTOR)
        # FIX.

    # Nota sobre a estimativa de alunos com distorção mostrada nos cartões dos grupos.
    estimativa = (
        '<div class="titulo-secao">Alunos com distorção por grupo (valor aproximado)</div>'
        '<div class="texto">O INEP publica a taxa de distorção, mas não o número de alunos. Nos cartões dos grupos, '
        'esse número é estimado escola a escola: a taxa agregada dos anos finais vezes os alunos dos anos finais, '
        'somados no grupo e arredondados para a dezena. No estado, são cerca de {} alunos com distorção, {}% dos {} '
        'alunos dos anos finais. A taxa diz onde a situação de cada escola é mais grave; a estimativa diz onde está o '
        'maior volume de alunos a atender.</div>').format(
        formatar_estimativa(estimar_alunos_distorcao(escolas)),
        formatar_decimal(porcentagem(estimar_alunos_distorcao(escolas), escolas[COLUNA_MATRICULA_TOTAL].sum())),
        formatar_inteiro(escolas[COLUNA_MATRICULA_TOTAL].sum()))
    return pn.Column(
        html_pane(descritivo),
        espaco(),
        html_pane(metodo),
        espaco(),
        html_pane(estimativa),
        espaco(),
    # FIX.
        bloco_recolhido('Silhueta por grupo', html_pane(silhuetas)),
        bloco_recolhido('Nota sobre a consistência dos dados ({}%)'.format(formatar_decimal(CONSISTENCIA_FASE4)),
                        html_pane(consistencia)),
        bloco_recolhido('Escolha do número de grupos', html_pane(quadro_k)),
        bloco_recolhido('Conferência dos arquivos da fase 4 (MD5)', html_pane(quadro_hash)),
        espaco(),
        html_pane(fontes + versao),
        sizing_mode='stretch_width')
    # FIX.
#.

# Rotina que monta o rodapé com a versão da base.
def componente_rodape(bases):
    situacao_hash = 'conferida com hashes_fase4.json' if bases['versao_confere'] else \
        '<span class="alerta-versao">NÃO confere com hashes_fase4.json</span>'
    # FIX: Issue: as notas de fonte repetidas em cada bloco poluíam a tela; a fonte fica só no rodapé.
    # conteudo = ('<div class="rodape">Base painel_fase4.csv, versão <code>{}</code> (MD5 {}), {}. '
    #             'Fonte: INEP, Censo Escolar {}. Gerado em {}. TECA1, Ciência de Dados, PPGCC/UFMA.</div>').format(
    #     VERSAO_PAINEL, bases['versao'][:8], bases['versao'], situacao_hash, ANO_CENSO, datetime.date.today().strftime('%d/%m/%Y'))
    conteudo = ('<div class="rodape">Base painel_fase4.csv, versão <code>{}</code> (MD5 {}), {}. '
                'Fontes: INEP, Censo Escolar {}; malha municipal do IBGE; grupos da fase 4 (K-Means, k = 4). '
                'Gerado em {}. TECA1, Ciência de Dados, PPGCC/UFMA.</div>').format(
        bases['versao'][:8], bases['versao'], situacao_hash, ANO_CENSO, datetime.date.today().strftime('%d/%m/%Y'))
    # FIX.
    # FIX: Issue: o painel não identificava o autor, a disciplina e o professor.
    # O autor entra no fim do rodapé, depois da disciplina.
    conteudo = conteudo.replace('PPGCC/UFMA.</div>', 'PPGCC/UFMA. Autor: {}.</div>'.format(AUTOR))
    # FIX.
    return html_pane(conteudo)
#.

# Rotina que cria os filtros do topo, em pílulas como os seletores do QEdu.
# Os nomes das chaves são os parâmetros da Rotina filtrar; o valor vazio vale como todas as opções.
def criar_filtros(escolas):
    redes = {'Todas as redes': ''}
    redes.update({rede: rede for rede in sorted(escolas['NO_DEPENDENCIA'].unique())})
    locais = {'Urbana e rural': ''}
    locais.update({local: local for local in sorted(escolas['NO_CATEGORIA'].unique())})
    grupos = {'Todos os grupos': ''}
    # FIX: Issue: os grupos apareciam como Grupo 1 a Grupo 4, sem dizer o que cada um agrupa.
    # grupos.update({'{}, {}'.format(rotulo, TEXTOS_CURTOS[rotulo].lower()): rotulo for rotulo in CORES_GRUPO})
    grupos.update({rotulo: rotulo for rotulo in CORES_GRUPO})
    # FIX.
    grupos['Sem grupo (perfil incompleto)'] = SEM_GRUPO
    situacoes = {'Completo e incompleto': '', 'Perfil completo': 'completo', 'Perfil incompleto': 'incompleto'}
    # FIX: Issue: os filtros ocupavam duas linhas no topo.
    # filtros = {
    #     'municipios': pn.widgets.MultiChoice(name='Município', options=sorted(escolas['NO_MUNICIPIO'].dropna().unique()),
    #                                          placeholder='Todos os municípios', width=340),
    #     'rede': pn.widgets.Select(name='Rede', options=redes, value='', width=200),
    #     'local': pn.widgets.Select(name='Localização', options=locais, value='', width=200),
    #     'grupo': pn.widgets.Select(name='Grupo', options=grupos, value='', width=440),
    #     'situacao': pn.widgets.Select(name='Situação do perfil', options=situacoes, value='', width=260),
    #     'so_conferir': pn.widgets.Checkbox(name='Só escolas para conferência', value=False, width=300, margin=(36, 10, 10, 10)),
    # }
    # Larguras menores, para os filtros caberem numa linha só em telas de cerca de 1.500 px.
    filtros = {
        'municipios': pn.widgets.MultiChoice(name='Município', options=sorted(escolas['NO_MUNICIPIO'].dropna().unique()),
                                             placeholder='Todos os municípios', width=250),
        'rede': pn.widgets.Select(name='Rede', options=redes, value='', width=160),
        'local': pn.widgets.Select(name='Localização', options=locais, value='', width=160),
        'grupo': pn.widgets.Select(name='Grupo', options=grupos, value='', width=330),
        'situacao': pn.widgets.Select(name='Situação do perfil', options=situacoes, value='', width=210),
        'so_conferir': pn.widgets.Checkbox(name='Só para conferência', value=False, width=220, margin=(4, 10)),
    }
    # FIX.

    # Aplica o estilo de pílula e a largura fixa em cada filtro.
    for widget in filtros.values():
        widget.stylesheets = [CSS_FILTRO]
        widget.sizing_mode = 'fixed'
    #.
    return filtros
#.

# Rotina que monta a barra de filtros da versão servida, no topo da página.
def barra_filtros(filtros, mostrar_explicacoes):
    padroes = {chave: widget.value for chave, widget in filtros.items()}
    # FIX: Issue: os filtros ocupavam duas linhas no topo.
    # limpar = pn.widgets.Button(name='Limpar filtros', button_type='light', width=160, sizing_mode='fixed',
    #                            margin=(30, 10, 10, 10), stylesheets=[CSS_COMPONENTE])
    limpar = pn.widgets.Button(name='Limpar filtros', button_type='light', width=140, sizing_mode='fixed',
                               margin=(30, 10, 10, 10), stylesheets=[CSS_COMPONENTE])
    # FIX.

    # Devolve cada filtro ao valor inicial.
    def limpar_filtros(evento):
        for chave, widget in filtros.items():
            widget.value = padroes[chave]
        #.
    #.
    limpar.on_click(limpar_filtros)
    # FIX: Issue: os filtros ocupavam duas linhas no topo.
    # itens = [filtros[chave] for chave in ['municipios', 'rede', 'local', 'grupo', 'situacao', 'so_conferir']]
    # return pn.FlexBox(*itens, limpar, mostrar_explicacoes, flex_wrap='wrap', align_items='flex-start',
    #                   sizing_mode='stretch_width')
    # As duas caixas ficam empilhadas numa coluna só, ao lado dos seletores.
    mostrar_explicacoes.margin = (4, 10)
    caixas = pn.Column(filtros['so_conferir'], mostrar_explicacoes, margin=(22, 0, 0, 0), sizing_mode='fixed', width=240)
    itens = [filtros[chave] for chave in ['municipios', 'rede', 'local', 'grupo', 'situacao']]
    return pn.FlexBox(*itens, caixas, limpar, flex_wrap='wrap', align_items='flex-start',
                      sizing_mode='stretch_width')
    # FIX.
#.

# Rotina que monta a barra do topo da versão estática, sem filtros ligados.
def barra_estatica(mostrar_explicacoes):
    # FIX: Issue: o aviso da versão estática citava o nome do arquivo com a versão.
    # aviso = html_pane('<div class="nota">Versão estática com todas as escolas do Maranhão. Os gráficos são interativos e as '
    #                   'tabelas têm filtros no cabeçalho, paginação e download em CSV. Os filtros do topo, o clique no '
    #                   'mapa e o clique na escola só funcionam na versão servida: '
    #                   '<code>panel serve painel_app.py --show</code>.</div>')
    aviso = html_pane('<div class="nota">Versão estática com todas as escolas do Maranhão. Os gráficos são interativos e as '
                      'tabelas têm filtros no cabeçalho, paginação e download em CSV. Os filtros do topo, o clique no '
                      'mapa e o clique na escola só funcionam na versão servida: '
                      '<code>panel serve painel_app.py --show</code>.</div>')
    # FIX.
    return pn.Row(aviso, mostrar_explicacoes, sizing_mode='stretch_width')
#.

# Rotina que monta o conteúdo principal do painel: cabeçalho, filtros, cartões, abas e rodapé.
def montar_conteudo(bases, estatico=False):
    escolas = preparar_escolas(bases['escolas'])
    filtros = None if estatico else criar_filtros(escolas)

    # Esvazia a lista de explicações e cria a caixa que as mostra, desmarcada por padrão.
    EXPLICACOES.clear()
    mostrar_explicacoes = pn.widgets.Checkbox(name='Mostrar explicações', value=False, width=240, sizing_mode='fixed',
                                              margin=(36, 10, 10, 10), stylesheets=[CSS_COMPONENTE])
    barra = barra_estatica(mostrar_explicacoes) if estatico else barra_filtros(filtros, mostrar_explicacoes)

    # O botão Explorar município precisa das abas, criadas depois; o dicionário guarda a referência.
    referencia = {}

    # Aplica o filtro do município e abre a aba Município.
    def explorar_municipio(nome):
        if nome and filtros is not None:
            filtros['municipios'].value = [nome]
        #.
        if 'abas' in referencia:
            referencia['abas'].active = 1
        #.
    #.

    # Mapa e Município abrem o painel, no fluxo do QEdu; as demais abas seguem em ordem.
    abas = pn.Tabs(
        ('Mapa', aba_mapa(escolas, bases, filtros, estatico, explorar_municipio)),
        ('Município', aba_municipio(escolas, bases, filtros, estatico)),
        ('Grupos e escolas', aba_analise(escolas, bases, filtros, estatico)),
        ('Escolas (detalhe)', aba_escolas(escolas, filtros, estatico)),
        ('Perfis incompletos', aba_incompletos(escolas, filtros, estatico)),
        ('Características da escola', aba_caracteristicas(bases)),
        ('Sobre', aba_sobre(bases, escolas)),
        dynamic=False, sizing_mode='stretch_width', stylesheets=[CSS_ABAS])
    referencia['abas'] = abas

    # Liga cada explicação à caixa. O vínculo roda no navegador e funciona também na versão estática.
    for bloco in EXPLICACOES:
        mostrar_explicacoes.jslink(bloco, value='visible')
    #.
    # FIX: Issue: faltava espaço entre as seções, e os blocos pareciam colados uns nos outros.
    # return [componente_cabecalho(), barra,
    #         componente(componente_cartoes, escolas, filtros, estatico),
    #         abas, componente_rodape(bases)]
    return [componente_cabecalho(), barra, espaco(10),
            componente(componente_cartoes, escolas, filtros, estatico), espaco(),
            abas, espaco(), componente_rodape(bases)]
    # FIX.
#.

# Rotina que monta o painel completo no modelo FastListTemplate, com cabeçalho branco e fonte Nunito.
# Os filtros ficam no topo do conteúdo, por isso o modelo não tem barra lateral.
def montar_painel(bases, estatico=False):
    principal = montar_conteudo(bases, estatico)
    # FIX: Issue: não havia como voltar ao início pelo cabeçalho; falta o ícone de casa ao lado do título.
    # return pn.template.FastListTemplate(
    #     title='Distorção idade-série nos anos finais', main=principal,
    #     header_background='#ffffff', header_color=COR_TITULO, accent_base_color=COR_ACAO,
    #     font=FAMILIA_FONTE, font_url=URL_FONTE,
    #     theme_toggle=False, main_max_width='100%')
    # O ícone de casa do Font Awesome entra antes do título, pela folha CSS_CABECALHO; o título leva ao endereço
    # do painel. O endereço ? recarrega a mesma página sem parâmetros: os filtros voltam ao início e a aba Mapa abre.
    return pn.template.FastListTemplate(
        # FIX: Issue: o título se repetia no cabeçalho do modelo e no cabeçalho da página.
        # title='Distorção idade-série nos anos finais', main=principal,
        # O título da barra passa a dizer o recorte, já que o cabeçalho da página não o repete mais.
        title='Distorção idade-série no Maranhão', main=principal,
        # FIX.
        site_url='?', raw_css=[CSS_CABECALHO],
        header_background='#ffffff', header_color=COR_TITULO, accent_base_color=COR_ACAO,
        font=FAMILIA_FONTE, font_url=URL_FONTE,
        # FIX: Issue: o círculo de carregamento padrão do cabeçalho destoava do visual do painel.
        # theme_toggle=False, main_max_width='100%')
        theme_toggle=False, main_max_width='100%', **opcoes_indicador_template(principal, estatico))
        # FIX.
    # FIX.
#.

# FIX: Issue: não havia como voltar ao início pelo cabeçalho; falta o ícone de casa ao lado do título.
# Folha do Font Awesome 6, carregada do cdnjs; dela vem o ícone de casa (código f015) antes do título.
URL_FONTE_ICONES = 'https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.2/css/all.min.css'
pn.config.css_files.append(URL_FONTE_ICONES)

# O ícone fica colado ao D do título, a 6 px, com o mesmo azul-marinho; o cursor indica que é clicável.
CSS_CABECALHO = """
a.title::before { font-family: 'Font Awesome 6 Free'; font-weight: 900; content: '\\f015';
                  margin-right: 6px; color: #1E3A8A; }
a.title { cursor: pointer; }
"""
# FIX.

# FIX: Issue: o círculo de carregamento padrão do cabeçalho destoava do visual do painel.
# Animações dos indicadores de carregamento, com as cores do painel.
CSS_INDICADOR = """
@keyframes ind-giro { to { transform: rotate(360deg); } }
@keyframes ind-ponto { 0%, 80%, 100% { opacity: .25; transform: scale(.8); } 40% { opacity: 1; transform: scale(1); } }
@keyframes ind-corre { 0% { left: -35%; } 100% { left: 100%; } }
.ind-caixa { display: flex; align-items: center; height: 100%; }
.ind-arco { display: inline-block; width: 20px; height: 20px; border-radius: 50%; border: 2.5px solid #E5E7EB;
            border-top-color: #1E3A8A; animation: ind-giro .8s linear infinite; box-sizing: border-box; }
.ind-arco-pequeno { width: 13px; height: 13px; border-width: 2px; border-color: #BFDBFE; border-top-color: #1E3A8A;
                    margin-right: 8px; }
.ind-pontos { display: inline-flex; gap: 5px; align-items: center; }
.ind-pontos span { width: 8px; height: 8px; border-radius: 50%; background: #2563EB; animation: ind-ponto 1.2s infinite; }
.ind-pontos span:nth-child(2) { animation-delay: .15s; }
.ind-pontos span:nth-child(3) { animation-delay: .3s; }
.ind-barra { position: relative; height: 3px; background: #EFF6FF; overflow: hidden; }
.ind-barra span { position: absolute; top: 0; width: 35%; height: 3px; background: #2563EB;
                  animation: ind-corre 1.3s ease-in-out infinite; }
.ind-pilula { display: inline-flex; align-items: center; border: 1px solid #D1D5DB; border-radius: 999px; padding: 4px 14px;
              background: #EFF6FF; color: #1E3A8A; font-family: Nunito, 'Segoe UI', sans-serif; font-size: 15px;
              font-weight: 700; white-space: nowrap; }
"""

# Desenho e largura em pixels de cada indicador próprio; a barra ocupa a largura da página.
MODELOS_INDICADOR = {
    'pilula': ('<div class="ind-caixa"><span class="ind-pilula"><span class="ind-arco ind-arco-pequeno"></span>'
               'Atualizando o painel</span></div>', 230),
    'arco': ('<div class="ind-caixa"><span class="ind-arco"></span></div>', 40),
    'pontos': ('<div class="ind-caixa"><span class="ind-pontos"><span></span><span></span><span></span></span></div>', 60),
    'barra': ('<div class="ind-barra"><span></span></div>', None),
}

# FIX: Issue: a troca do indicador no arquivo não chegava ao painel servido, e não havia como conferir qual estava valendo.
# A opção também pode vir da linha de comando, sem editar o arquivo:
# panel serve painel_app.py --show --args --indicador=pontos
for argumento in sys.argv[1:]:
    if argumento.startswith('--indicador='):
        INDICADOR_CARREGAMENTO = argumento.split('=', 1)[1]
#.

# Aceita a opção escrita como se fala, com acento, espaço ou maiúscula, como Três pontos ou Pílula.
APELIDOS_INDICADOR = {'três pontos': 'pontos', 'tres pontos': 'pontos', 'pílula': 'pilula', 'padrão': 'padrao'}
INDICADOR_CARREGAMENTO = str(INDICADOR_CARREGAMENTO).strip().lower()
INDICADOR_CARREGAMENTO = APELIDOS_INDICADOR.get(INDICADOR_CARREGAMENTO, INDICADOR_CARREGAMENTO)
# FIX.

# Sinaliza uma opção digitada errada; nesse caso o painel fica com o círculo original do Panel.
if INDICADOR_CARREGAMENTO not in OPCOES_INDICADOR:
    print('Opção de indicador desconhecida: {}. Use uma destas: {}. O painel usa o círculo original.'.format(
        INDICADOR_CARREGAMENTO, ', '.join(OPCOES_INDICADOR)))
    INDICADOR_CARREGAMENTO = 'padrao'
#.

# FIX: Issue: a troca do indicador no arquivo não chegava ao painel servido, e não havia como conferir qual estava valendo.
# Mostra no terminal qual indicador está valendo e de qual arquivo ele foi lido.
print('Indicador de carregamento em uso: {} (esmaecer componentes: {}). Arquivo: {}'.format(
    INDICADOR_CARREGAMENTO, 'sim' if ESMAECER_COMPONENTES else 'não',
    os.path.abspath(globals().get('__file__', 'notebook'))))
# FIX.

# Esmaecimento dos componentes refeitos, com o arco azul-marinho por cima.
pn.config.loading_indicator = ESMAECER_COMPONENTES
pn.config.loading_spinner = 'arc'
pn.config.loading_color = COR_TITULO

# Rotina que cria o indicador próprio escolhido em INDICADOR_CARREGAMENTO, escondido até o painel ficar ocupado.
# Devolve None nas opções padrao e nenhum, que não têm desenho próprio.
def criar_indicador():
    if INDICADOR_CARREGAMENTO not in MODELOS_INDICADOR:
        return None
    #.
    desenho, largura = MODELOS_INDICADOR[INDICADOR_CARREGAMENTO]
    if largura is None:
        return pn.pane.HTML(desenho, stylesheets=[CSS_INDICADOR], visible=False, sizing_mode='stretch_width',
                            height=3, margin=0)
    #.
    # FIX: Issue: os três pontos apareciam ao lado do título, e não no canto direito superior, onde ficava o círculo original.
    # return pn.pane.HTML(desenho, stylesheets=[CSS_INDICADOR], visible=False, sizing_mode='fixed',
    #                     width=largura, height=40, margin=(0, 10))
    # No canto, o desenho fica preso à tela, por cima do cabeçalho, sem depender da ordem dos itens do modelo.
    folhas = [CSS_INDICADOR]
    if INDICADOR_CARREGAMENTO in INDICADORES_NO_CANTO:
        folhas.append(':host {{ position: fixed !important; top: {}px; right: {}px; z-index: 1001; }}'.format(
            CANTO_TOPO_PX, CANTO_DIREITA_PX))
    #.
    return pn.pane.HTML(desenho, stylesheets=folhas, visible=False, sizing_mode='fixed',
                        width=largura, height=40, margin=(0, 10))
    # FIX.
#.

# Rotina que mostra o indicador enquanto o painel está ocupado e o esconde ao terminar.
# FIX: Issue: o indicador próprio não aparecia, porque a visibilidade só chegava ao navegador depois da atualização.
# # O vínculo é desfeito quando a sessão do navegador termina.
# def ligar_indicador(indicador):
#     # Acompanha o estado de ocupado do Panel.
#     def ao_mudar(evento):
#         indicador.visible = bool(evento.new)
#     #.
#     vinculo = pn.state.param.watch(ao_mudar, 'busy')
#
#     # Desfaz o vínculo ao fechar a sessão.
#     def ao_encerrar(contexto):
#         pn.state.param.unwatch(vinculo)
#     #.
#     pn.state.on_session_destroyed(ao_encerrar)
# #.
# Usa o mesmo recurso do círculo original: o Panel liga uma chave oculta ao estado de ocupado,
# e a chave mostra e esconde o desenho direto no navegador, sem esperar o fim da atualização.
# Devolve a chave, que precisa entrar na página para o vínculo funcionar.
def ligar_indicador(indicador):
    # Chave oculta ligada ao estado de ocupado.
    chave = pn.widgets.Toggle(value=False, visible=False)
    pn.state.sync_busy(chave)

    # Vínculo feito no navegador entre a chave e a visibilidade do desenho.
    chave.jslink(indicador, value='visible')
    return chave
#.
# FIX.

# Rotina que devolve as opções do modelo para o indicador escolhido.
# O círculo original sai em todas as opções, menos padrao; a barra entra no topo da página e os demais, no cabeçalho.
# Na versão estática nada é recalculado, por isso o indicador próprio não entra.
def opcoes_indicador_template(principal, estatico):
    opcoes = {}
    if INDICADOR_CARREGAMENTO != 'padrao':
        opcoes['busy_indicator'] = None
    #.
    indicador = None if estatico else criar_indicador()
    # FIX: Issue: o indicador próprio não aparecia, porque a visibilidade só chegava ao navegador depois da atualização.
    # if indicador is not None:
    #     ligar_indicador(indicador)
    #     if INDICADOR_CARREGAMENTO == 'barra':
    #         principal.insert(0, indicador)
    #     else:
    #         opcoes['header'] = [indicador]
    # #.
    # A chave oculta fica no cabeçalho junto do desenho; na barra, o desenho vai para o topo da página.
    if indicador is not None:
        chave = ligar_indicador(indicador)
        if INDICADOR_CARREGAMENTO == 'barra':
            principal.insert(0, indicador)
            opcoes['header'] = [chave]
        else:
            opcoes['header'] = [indicador, chave]
    #.
    # FIX.
    return opcoes
#.
# FIX.

# Lê as bases da fase 4, confere os hashes e lê a malha dos municípios.
bases = ler_bases(PASTA_FASE4)
bases['malha'] = ler_malha(PASTA_SAIDAS)

# Com python painel_app.py --estatico, grava a versão estática em saidas_fase5.
# Com panel serve, publica a versão servida com os filtros ligados.
if __name__ == '__main__' and '--estatico' in sys.argv:
    os.makedirs(PASTA_SAIDAS, exist_ok=True)
    caminho_html = os.path.join(PASTA_SAIDAS, ARQUIVO_HTML)
    montar_painel(bases, estatico=True).save(caminho_html, title='Distorção idade-série no Maranhão')
    print('Versão estática gravada em {}'.format(caminho_html))
else:
    montar_painel(bases, estatico=False).servable()
#.
