# Graph Report - repo  (2026-11-28)

## Corpus Check
- 83 files · ~74,988 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 10 file(s) not represented in the graph (top: .css 5, .bat 2, (none) 1)

## Summary
- 1365 nodes · 3651 edges · 64 communities (56 shown, 8 thin omitted)
- Extraction: 93% EXTRACTED · 7% INFERRED · 0% AMBIGUOUS · INFERRED: 271 edges (avg confidence: 0.92)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- plotly_graph_objects
- app.py
- a11y.js
- graficos.py
- config.py
- Settings
- Dataset
- blocos.py
- metas
- estrutura.py
- data.py
- fluxo.py
- loaders.py
- Estado
- components.py
- pytest
- DataFrame
- ampliado.js
- treatment.py
- pages/novos.py
- test_carga.py
- desktop.py
- visoes.py
- pages/gestao.py
- test_keepalive.py
- context.py
- pandas
- carga.py
- servidor.py
- construir_jornada
- activities.py
- instalar_keepalive
- normalizar_plano
- main.py
- metrics/gestao.py
- AppContext
- Dashboard do Fluxo de Radioterapia (GHC / SUS)
- telas/dados.py
- ajuda.py
- jornada.py
- CLAUDE.md — Dashboard do Fluxo de Radioterapia (GHC / SUS)
- PreCarga
- telas.js
- test_fontes_novas.py
- ler_plano
- test_servidor.py
- dicas.js
- _registrar_estado
- menu.js
- Painel clássico (rota /)
- tooltip-guard.js
- test_dados.py
- eficiencia_planejamento_mensal
- carga.js
- visoes.js
- atividades_do_ciclo
- ocupacao_diaria
- rotulo_mes_faixa
- rt-dash

## God Nodes (most connected - your core abstractions)
1. `Dataset` - 103 edges
2. `Settings` - 47 edges
3. `AppContext` - 41 edges
4. `Estado` - 41 edges
5. `vazio()` - 41 edges
6. `br()` - 36 edges
7. `atualizar()` - 28 edges
8. `fmt_num()` - 27 edges
9. `criar_app_telas()` - 27 edges
10. `construir_dataset()` - 27 edges

## Surprising Connections (you probably didn't know these)
- `Arquitetura (camadas, dependência num só sentido)` --references--> `Dataset`  [INFERRED]
  CLAUDE.md → src/rt_dash/data.py
- `Painel clássico (rota /)` --references--> `montar_blocos()`  [INFERRED]
  CLAUDE.md → src/rt_dash/app/blocos.py
- `Desempenho` --references--> `PreCarga`  [INFERRED]
  CLAUDE.md → src/rt_dash/app/carga.py
- `Painel clássico (rota /)` --references--> `menu_lateral()`  [INFERRED]
  CLAUDE.md → src/rt_dash/app/components.py
- `Desempenho` --references--> `grafico()`  [INFERRED]
  CLAUDE.md → src/rt_dash/app/components.py

## Import Cycles
- 2-file cycle: `src/rt_dash/app/telas/__init__.py -> src/rt_dash/app/telas/app.py -> src/rt_dash/app/telas/__init__.py`
- 3-file cycle: `src/rt_dash/app/telas/__init__.py -> src/rt_dash/app/telas/app.py -> src/rt_dash/app/telas/perguntas.py -> src/rt_dash/app/telas/__init__.py`

## Communities (64 total, 8 thin omitted)

### Community 0 - "plotly_graph_objects"
Cohesion: 0.05
Nodes (60): _ciclos(), _funnel(), _layout(), registrar(), atualizar_graficos(), _scatter_facetas(), _seguro(), atualizar() (+52 more)

### Community 1 - "app.py"
Cohesion: 0.05
Nodes (28): esperar_para_aplicar(), _cartao(), criar_app_telas(), dados(), desenhar(), obter(), interagir(), mes_do() (+20 more)

### Community 2 - "a11y.js"
Cohesion: 0.09
Nodes (57): abasAcessiveis(), acompanharVariante(), agendarLigar(), ajustarAltura(), aoDesenhar(), aplicarContraste(), arr(), atualizarContador() (+49 more)

### Community 3 - "graficos.py"
Cohesion: 0.13
Nodes (27): barras_h(), barras_tempo(), _base(), caixas_grupo(), como_figura(), comparacao_h(), desvios_mensais(), diario_com_faixa() (+19 more)

### Community 4 - "config.py"
Cohesion: 0.06
Nodes (20): Acelerador, _caminhos(), FaixaEspecial, load_settings(), meta(), _meta(), MetaFaixa, MetaLimite (+12 more)

### Community 5 - "Settings"
Cohesion: 0.11
Nodes (32): _comparar(), registrar(), atualizar(), _linhas_meta(), _metas(), registrar(), apresentar(), atualizar() (+24 more)

### Community 6 - "Dataset"
Cohesion: 0.13
Nodes (29): Dataset, atrasos_por_atividade(), ciclos_para_escolha(), ciclos_por_fluxo(), ciclos_por_sitio(), dias_tc_ao_inicio(), duracao_por_fluxo(), duracao_por_sitio() (+21 more)

### Community 7 - "blocos.py"
Cohesion: 0.10
Nodes (23): _cadeia(), _cartao_sobre(), _cartoes(), _destino(), _fato(), _fichas(), grade(), _grafico() (+15 more)

### Community 8 - "metas"
Cohesion: 0.05
Nodes (40): acelerador, abertura, faixas_especiais, fechamento, vaga_minutos, app, debug, host (+32 more)

### Community 9 - "estrutura.py"
Cohesion: 0.10
Nodes (25): _ciclo(), Leitura, _leitura_braqui(), leitura_indicador(), _leitura_jornada(), _leitura_metas(), _leitura_retomografia(), meses_dentro() (+17 more)

### Community 10 - "data.py"
Cohesion: 0.08
Nodes (20): _arquivos_cache(), construir_dataset(), test_carta_controle_limites(), test_fluxo_valor_pareto_e_composicao(), test_indice_base_100(), test_wip_e_entradas_saidas(), test_app_monta(), test_estatisticas_e_tabela_de_pacientes() (+12 more)

### Community 11 - "fluxo.py"
Cohesion: 0.08
Nodes (15): atraso_por_sitio(), carta_controle(), ciclos_com_sitio(), composicao_fluxo(), dentro_da_meta_mensal(), entradas_saidas_semana(), espera_por_turno_e_sitio(), _fechamento() (+7 more)

### Community 12 - "loaders.py"
Cohesion: 0.13
Nodes (16): Fontes de dados (exportações do sistema Aria), carregar_dataset(), carregar_categorias(), carregar_consultas(), carregar_tarefas(), combinar_consultas(), combinar_tarefas(), _completar_categorias() (+8 more)

### Community 13 - "Estado"
Cohesion: 0.15
Nodes (24): Estado, conteudo(), _duracoes(), escolhida_padrao(), Etapa, _figura(), _indicador(), responder() (+16 more)

### Community 14 - "components.py"
Cohesion: 0.09
Nodes (11): Acessibilidade (WCAG 2.2 AA / EN 301 549), modal_apresentacao(), botao_acessibilidade(), _controles_do_grafico(), _filtros(), grafico(), _icone(), kpi_meta() (+3 more)

### Community 15 - "pytest"
Cohesion: 0.11
Nodes (15): _c(), consultas(), settings(), _t(), tarefas(), jornada(), test_acumulado_conta_da_importacao(), test_atraso_e_prazo() (+7 more)

### Community 16 - "DataFrame"
Cohesion: 0.08
Nodes (15): _ciclos_longos(), abertos_no_fim_do_mes(), aplicacoes_braqui_mensal(), aplicacoes_por_paciente_braqui(), _braqui(), ciclos_mais_longos(), entradas_aprovacoes(), grade_metas() (+7 more)

### Community 17 - "ampliado.js"
Cohesion: 0.15
Nodes (27): abas(), abrirPainel(), ampliar(), anunciar(), aoMudar(), aplicarModo(), aplicarMovimento(), atualizar() (+19 more)

### Community 18 - "treatment.py"
Cohesion: 0.11
Nodes (11): classificar_agendamento(), cursos_de_tratamento(), estimar_inicios(), ligar_ciclos_ao_tratamento(), preparar_sessoes(), _sem_acento(), unificar_grafias(), sessoes() (+3 more)

### Community 19 - "pages/novos.py"
Cohesion: 0.17
Nodes (11): fmt_num(), fmt_pct(), minigrafico(), registrar(), atualizar(), registrar(), scorecard(), _seguro() (+3 more)

### Community 20 - "test_carga.py"
Cohesion: 0.14
Nodes (12): CargaSobDemanda, achatar(), decorar(), calcular(), envoltorio(), precarregar(), chave_de(), _app_de_teste() (+4 more)

### Community 21 - "desktop.py"
Cohesion: 0.15
Nodes (12): _abrir_quando_pronto(), esperar(), _avisar(), _ja_rodando(), main(), _porta_ocupada(), _preparar_log(), _sem_console() (+4 more)

### Community 22 - "visoes.py"
Cohesion: 0.14
Nodes (14): aba_ativa(), definir_aba(), Aba, aba_inicial(), blocos_da_aba(), cabecalhos(), filtros_da_aba(), _fixos() (+6 more)

### Community 23 - "pages/gestao.py"
Cohesion: 0.19
Nodes (11): ir(), status_badge(), _cartao_indicador(), _cartao_qualidade(), _destino_desvio(), _desvios(), _investigacao(), registrar() (+3 more)

### Community 24 - "test_keepalive.py"
Cohesion: 0.16
Nodes (8): MonitorKeepAlive, _monitor(), Relogio, test_encerra_apos_timeout_sem_sinal(), test_espera_o_navegador_abrir_e_depois_desiste(), test_fechar_a_ultima_aba_encerra_rapido_mas_permite_recarregar(), test_fechar_uma_aba_nao_derruba_as_outras(), test_sinais_regulares_mantem_o_servidor_vivo()

### Community 25 - "context.py"
Cohesion: 0.15
Nodes (4): registrar(), estatisticas_por_atividade(), evolucao_mensal(), limiar_p90()

### Community 26 - "pandas"
Cohesion: 0.20
Nodes (10): Coluna, _condicao(), filtrar(), ordenar(), pagina(), para_linhas(), resumo(), Resumo (+2 more)

### Community 27 - "carga.py"
Cohesion: 0.14
Nodes (4): CacheSaidas, _ids_por_bloco(), andar(), test_cache_lru_descarta_o_mais_antigo()

### Community 28 - "servidor.py"
Cohesion: 0.18
Nodes (9): esperar_reinicio(), instalar_controle(), permitido(), servidor_desligar(), servidor_reiniciar(), _novo_processo(), _porta_livre(), _sair() (+1 more)

### Community 29 - "construir_jornada"
Cohesion: 0.17
Nodes (8): predecessores(), construir_jornada(), _minutos(), resumir_ciclos(), _termino_do_predecessor(), _tipo_fluxo_por_ciclo(), test_duracao_indefinida_sem_hora_de_inicio(), test_recepcao_fechada_logo_apos_a_importacao_fica_no_mesmo_ciclo()

### Community 30 - "activities.py"
Cohesion: 0.17
Nodes (7): Modelo de domínio, anotar_tarefas(), atividade_generica(), etapa_da_categoria(), tipo_fluxo_da_atividade(), test_etapa_da_categoria(), test_nome_generico_e_tipo()

### Community 31 - "instalar_keepalive"
Cohesion: 0.17
Nodes (7): instalar_keepalive(), _aba(), keepalive_sinal(), keepalive_tchau(), _script_cliente(), test_precarga_ignora_erro_e_continua(), test_rotas_flask_e_script_na_pagina()

### Community 32 - "normalizar_plano"
Cohesion: 0.23
Nodes (9): plano_mostrar(), plano_mudar(), _registros_plano(), acoes_atrasadas(), causas_por_categoria(), normalizar_plano(), nova_acao(), remover_acoes() (+1 more)

### Community 33 - "main.py"
Cohesion: 0.20
Nodes (7): Desempenho, _config_a11y(), criar_app(), main(), _registrar_adiados(), registrar_template(), test_template_pre_mesclado_e_o_padrao()

### Community 34 - "metrics/gestao.py"
Cohesion: 0.16
Nodes (7): desvio_relativo(), IndicadorChave, pior_status(), _registro(), _sessoes_total(), situacao_indicadores(), valor_no_mes()

### Community 35 - "AppContext"
Cohesion: 0.21
Nodes (7): opcoes_menu(), linha_menu(), seletor_unidade(), AppContext, opcoes(), opcoes(), test_visoes_usam_so_blocos_existentes_e_cobrem_todos_os_graficos()

### Community 36 - "Dashboard do Fluxo de Radioterapia (GHC / SUS)"
Cohesion: 0.14
Nodes (13): Acessibilidade, Autoria, Dados, Dashboard do Fluxo de Radioterapia (GHC / SUS), Estrutura, Indicadores mensais, Instalação, Limitações e próximos passos (+5 more)

### Community 37 - "telas/dados.py"
Cohesion: 0.21
Nodes (6): _br(), _coldef(), conteudo(), Fonte, registrar(), linhas()

### Community 38 - "ajuda.py"
Cohesion: 0.19
Nodes (6): calculo(), configurar(), _fmt(), meta_e_tolerancia(), _conteudo_info(), limites_tolerancia()

### Community 39 - "jornada.py"
Cohesion: 0.24
Nodes (4): registrar(), lista(), faixa_referencia(), tabela_pacientes()

### Community 40 - "CLAUDE.md — Dashboard do Fluxo de Radioterapia (GHC / SUS)"
Cohesion: 0.17
Nodes (11): Arquitetura (camadas, dependência num só sentido), CLAUDE.md — Dashboard do Fluxo de Radioterapia (GHC / SUS), Convenções, Gráficos, Metas e tolerâncias, Objetivo central, Painel de indicadores (rota /telas/, tela principal), Paleta (+3 more)

### Community 41 - "PreCarga"
Cohesion: 0.27
Nodes (3): PreCarga, test_precarga_espera_a_tela_aberta_terminar(), test_precarga_nova_abandona_a_antiga()

### Community 42 - "telas.js"
Cohesion: 0.27
Nodes (8): aviso(), carregando(), depois(), esperarVolta(), fim(), mostrarTitulos(), redimensionar(), trocarTexto()

### Community 43 - "test_fontes_novas.py"
Cohesion: 0.31
Nodes (8): _concluidas(), _consultas(), _excel(), _sessao(), test_consultas_novas_com_complemento_sem_duplicar_internado(), test_estima_inicio_pela_primeira_sessao_do_curso(), test_le_formato_agrupado_sem_nomes_e_sem_pacientes_de_teste(), test_une_anos_e_completa_com_exportacao_detalhada()

### Community 44 - "ler_plano"
Cohesion: 0.29
Nodes (4): ler_plano(), salvar_plano(), plano_vazio(), test_plano_de_acao()

### Community 45 - "test_servidor.py"
Cohesion: 0.31
Nodes (4): _cliente(), test_comando_exige_cabecalho(), test_desligar_e_reiniciar_locais(), test_pedido_de_outro_computador_recusado()

### Community 46 - "dicas.js"
Cohesion: 0.39
Nodes (7): conteudo(), criar(), esconder(), esconderDepois(), mostrar(), paragrafo(), posicionar()

### Community 47 - "_registrar_estado"
Cohesion: 0.25
Nodes (3): _registrar_estado(), chips(), resumo_filtros()

### Community 48 - "menu.js"
Cohesion: 0.36
Nodes (5): aplicar(), iniciar(), ler(), redesenhar(), redesenharVisiveis()

### Community 49 - "Painel clássico (rota /)"
Cohesion: 0.29
Nodes (4): Painel clássico (rota /), selecionar(), desvios_do_mes(), qualidade_dados()

### Community 50 - "tooltip-guard.js"
Cohesion: 0.52
Nodes (6): ativo(), gatilhoDe(), naOrigem(), orfao(), verificar(), visivel()

### Community 51 - "test_dados.py"
Cohesion: 0.38
Nodes (4): _tabelas(), test_filtro_de_data_e_numero(), test_pagina_filtra_ordena_e_corta(), test_tabelas_tem_as_colunas_declaradas_e_nenhum_nome()

### Community 52 - "eficiencia_planejamento_mensal"
Cohesion: 0.33
Nodes (3): _ciclos_planejamento(), eficiencia_planejamento_mensal(), taxa_retomografia()

### Community 53 - "carga.js"
Cohesion: 0.70
Nodes (4): agendar(), agora(), fim(), passo()

### Community 55 - "visoes.js"
Cohesion: 0.83
Nodes (3): organizar(), redesenhar(), redesenharVisiveis()

### Community 56 - "atividades_do_ciclo"
Cohesion: 0.50
Nodes (3): atividades_atrasadas(), atividades_do_ciclo(), resumo_do_ciclo()

## Knowledge Gaps
- **1 isolated node(s):** `rt-dash`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 455 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **8 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Gráficos` connect `CLAUDE.md — Dashboard do Fluxo de Radioterapia (GHC / SUS)` to `plotly_graph_objects`, `estrutura.py`, `a11y.js`?**
  _High betweenness centrality (0.120) - this node is a cross-community bridge._
- **Are the 84 inferred relationships involving `Dataset` (e.g. with `Arquitetura (camadas, dependência num só sentido)` and `Modelo de dados`) actually correct?**
  _`Dataset` has 84 INFERRED edges - model-reasoned connections that need verification._
- **What connects `rt-dash` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `plotly_graph_objects` be split into smaller, more focused modules?**
  _Cohesion score 0.053934571175950484 - nodes in this community are weakly interconnected._
- **Why does `classificar()` connect `a11y.js` to `CLAUDE.md — Dashboard do Fluxo de Radioterapia (GHC / SUS)`?**
  _High betweenness centrality (0.117) - this node is a cross-community bridge._
- **Are the 34 inferred relationships involving `Settings` (e.g. with `AppContext` and `criar_app()`) actually correct?**
  _`Settings` has 34 INFERRED edges - model-reasoned connections that need verification._
- **Should `app.py` be split into smaller, more focused modules?**
  _Cohesion score 0.05376972530683811 - nodes in this community are weakly interconnected._