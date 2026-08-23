import streamlit as st
import chess
import chess.engine
import chess.pgn
import chess.svg
import io
import requests
import matplotlib.pyplot as plt
from datetime import datetime
import os
import shutil

st.set_page_config(page_title="ChessMate", page_icon="♟️", layout="wide")

# ==============================================================================
# CONFIGURAÇÕES
# ==============================================================================
# Caminho do executavel do Stockfish: variavel de ambiente STOCKFISH_PATH,
# ou a engine disponivel no PATH do sistema.
STOCKFISH_PATH = os.environ.get("STOCKFISH_PATH") or shutil.which("stockfish")

# ==============================================================================
# FUNÇÕES DE SUPORTE
# ==============================================================================

def pegar_ultimo_pgn(nome_usuario):
    agora = datetime.now()
    url = f"https://api.chess.com/pub/player/{nome_usuario}/games/{agora.year}/{agora.month:02d}"
    headers = {"User-Agent": "ChessMate (+https://github.com/Ludelll/ChessMate)"}
    
    resposta = requests.get(url, headers=headers)
    if resposta.status_code == 200:
        jogos = resposta.json().get("games", [])
        if jogos:
            return jogos[-1]["pgn"]
    return None

def obter_score_numerico(score_obj, cor):
    pov = score_obj.pov(cor)
    if pov.is_mate():
        return 10000 if pov.mate() > 0 else -10000, True
    return pov.score(), False

def obter_score_grafico(score_obj):
    """Obtém a pontuação sempre da perspectiva das BRANCAS (padrão de gráficos de xadrez)."""
    pov = score_obj.white()
    if pov.is_mate():
        val = 1000 if pov.mate() > 0 else -1000
    else:
        val = pov.score()
    # Limitamos a curva do gráfico a +/- 10 peões para que um mate não achate o resto do gráfico
    val = max(min(val, 1000), -1000)
    return val / 100.0

def gerar_svg_tabuleiro(tabuleiro, lance_jogado, melhor_lance, cor_usuario):
    setas = []
    if lance_jogado:
        setas.append(chess.svg.Arrow(lance_jogado.from_square, lance_jogado.to_square, color="#e74c3c"))
    if melhor_lance:
        setas.append(chess.svg.Arrow(melhor_lance.from_square, melhor_lance.to_square, color="#2ecc71"))

    orientacao = chess.WHITE if cor_usuario == chess.WHITE else chess.BLACK
    return chess.svg.board(board=tabuleiro, arrows=setas, orientation=orientacao, size=350)

# ==============================================================================
# INTERFACE DO USUÁRIO
# ==============================================================================

st.title("♟️ ChessMate — Seu Técnico Pessoal")
st.write("Analise visualmente seus erros e a progressão da sua partida.")

with st.sidebar:
    st.header("Configurações")
    usuario = st.text_input("Usuário do Chess.com:", value="LudelX")
    btn_analisar = st.button("🚀 Analisar Última Partida", type="primary")

if btn_analisar:
    pgn_str = pegar_ultimo_pgn(usuario)
    
    if not pgn_str:
        st.error("Não foi possível encontrar partidas recentes para este usuário.")
    else:
        # Lê a partida para calcular o total de lances e resetar para análise
        jogo_pre = chess.pgn.read_game(io.StringIO(pgn_str))
        total_lances = len(list(jogo_pre.mainline_moves()))
        jogo = chess.pgn.read_game(io.StringIO(pgn_str)) # Reseta o iterador
        tabuleiro = jogo.board()
        
        brancas, pretas = jogo.headers.get('White', 'Brancas'), jogo.headers.get('Black', 'Pretas')
        cor_usuario = chess.WHITE if brancas.lower() == usuario.lower() else chess.BLACK
        nome_cor = "Brancas ⚪" if cor_usuario == chess.WHITE else "Pretas 🔴"
        
        st.success(f"Partida: **{brancas}** vs **{pretas}** (Você jogou de {nome_cor})")

        if not STOCKFISH_PATH:
            st.error(
                "Stockfish não encontrado. Instale a engine e deixe-a no PATH, "
                "ou aponte a variável de ambiente STOCKFISH_PATH para o executável."
            )
            st.stop()

        try:
            engine = chess.engine.SimpleEngine.popen_uci(STOCKFISH_PATH)
        except Exception as e:
            st.error(f"Erro ao carregar o Stockfish em `{STOCKFISH_PATH}`: {e}")
            st.stop()

        # Armazenamento de dados para renderizar no final
        info_anterior = engine.analyse(tabuleiro, chess.engine.Limit(time=0.1))
        historico_grafico = [obter_score_grafico(info_anterior["score"])]
        lista_erros = []

        texto_progresso = st.empty()
        barra_progresso = st.progress(0)

        # Loop de Análise
        for i, lance in enumerate(jogo.mainline_moves()):
            texto_progresso.text(f"Analisando lance {i+1} de {total_lances}...")
            
            cor_jogador = tabuleiro.turn
            numero_lance = (i // 2) + 1
            tabuleiro_antes = tabuleiro.copy()
            
            melhor_lance_obj = info_anterior.get("pv", [None])[0]
            melhor_lance_san = tabuleiro_antes.san(melhor_lance_obj) if melhor_lance_obj else "N/A"
            lance_jogado_san = tabuleiro_antes.san(lance)
            
            eval_antes, _ = obter_score_numerico(info_anterior["score"], cor_jogador)
            
            tabuleiro.push(lance)
            
            # Adiciona pontuação ao gráfico mesmo se for mate
            if tabuleiro.is_checkmate():
                historico_grafico.append(obter_score_grafico(info_anterior["score"])) # Repete o último p/ fechar gráfico
                barra_progresso.progress(1.0)
                break
                
            info_atual = engine.analyse(tabuleiro, chess.engine.Limit(time=0.1))
            eval_depois, eh_mate_depois = obter_score_numerico(info_atual["score"], cor_jogador)
            
            historico_grafico.append(obter_score_grafico(info_atual["score"]))
            
            queda = eval_antes - eval_depois
            
            if queda >= 180 and cor_jogador == cor_usuario:
                lista_erros.append({
                    "lance_num": numero_lance,
                    "jogado": lance_jogado_san,
                    "ideal": melhor_lance_san,
                    "queda": queda,
                    "eh_mate": eh_mate_depois and eval_depois < 0,
                    "tabuleiro_svg": gerar_svg_tabuleiro(tabuleiro_antes, lance, melhor_lance_obj, cor_usuario)
                })
                
            info_anterior = info_atual
            barra_progresso.progress((i + 1) / total_lances)

        engine.quit()
        texto_progresso.empty() # Remove o texto de progresso
        barra_progresso.empty() # Remove a barra de progresso
        
        st.divider()

        # =========================================
        # 1. RENDERIZAÇÃO DO GRÁFICO
        # =========================================
        st.subheader("📈 Gráfico de Vantagem")
        fig, ax = plt.subplots(figsize=(10, 3))
        
        # Desenha a linha de evolução
        ax.plot(historico_grafico, color="black", linewidth=2)
        ax.axhline(0, color="gray", linestyle="--", linewidth=1)
        
        # Pinta a área (Brancas ganhando = Cinza claro, Pretas ganhando = Cinza escuro)
        ax.fill_between(range(len(historico_grafico)), 0, historico_grafico, where=[v >= 0 for v in historico_grafico], facecolor='#e0e0e0', interpolate=True)
        ax.fill_between(range(len(historico_grafico)), 0, historico_grafico, where=[v < 0 for v in historico_grafico], facecolor='#555555', interpolate=True)
        
        ax.set_ylabel("Vantagem (Peões)")
        ax.set_xlabel("Meios-lances da partida")
        ax.set_ylim(-10, 10) # Trava o eixo Y para não distorcer visualmente
        
        st.pyplot(fig)
        st.divider()

        # =========================================
        # 2. RENDERIZAÇÃO DOS ERROS
        # =========================================
        if len(lista_erros) == 0:
            st.balloons()
            st.success("🎉 Incrível! Nenhum erro grave (blunder) detectado na sua performance.")
        else:
            st.subheader(f"⚠️ Encontramos {len(lista_erros)} Blunder(s) em seus lances:")
            
            for erro in lista_erros:
                col1, col2 = st.columns([1, 1.5])
                with col1:
                    st.image(erro["tabuleiro_svg"], use_container_width=False)
                with col2:
                    st.markdown(f"### Lance {erro['lance_num']}")
                    st.markdown(f"❌ **Você jogou:** `{erro['jogado']}`")
                    st.markdown(f"✅ **O ideal era:** `{erro['ideal']}`")
                    
                    if erro["eh_mate"]:
                        st.error("💡 **Motivo:** Esse lance permitiu uma sequência de Xeque-Mate forçado!")
                    else:
                        st.warning(f"💡 **Perda de vantagem:** ~{erro['queda'] / 100:.1f} peões")
                st.write("") # Espaço extra