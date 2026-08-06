import streamlit as st
import chess
import chess.engine
import chess.pgn
import chess.svg
import io
import requests
from datetime import datetime

# Configuração da página do Streamlit
st.set_page_config(page_title="ChessMate", page_icon="♟️", layout="wide")

# ==============================================================================
# CONFIGURAÇÕES FIXAS
# ==============================================================================
STOCKFISH_PATH = r"C:\Users\Inteli\Downloads\stockfish-windows-x86-64-avx2\stockfish\stockfish-windows-x86-64-avx2.exe"

# ==============================================================================
# FUNÇÕES DE SUPORTE
# ==============================================================================

def pegar_ultimo_pgn(nome_usuario):
    agora = datetime.now()
    url = f"https://api.chess.com/pub/player/{nome_usuario}/games/{agora.year}/{agora.month:02d}"
    headers = {"User-Agent": "ChessMateBot - contato: seuemail@email.com"}
    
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

def gerar_svg_tabuleiro(tabuleiro, lance_jogado, melhor_lance, cor_usuario):
    """Gera o SVG do tabuleiro desenhando as setas de erro (Vermelho) e acerto (Verde)"""
    setas = []
    
    # Seta vermelha para o erro que o usuário cometeu
    if lance_jogado:
        setas.append(chess.svg.Arrow(lance_jogado.from_square, lance_jogado.to_square, color="#e74c3c"))
        
    # Seta verde para o lance ideal
    if melhor_lance:
        setas.append(chess.svg.Arrow(melhor_lance.from_square, melhor_lance.to_square, color="#2ecc71"))

    # Inverte o tabuleiro se o usuário jogou de Pretas
    orientacao = chess.WHITE if cor_usuario == chess.WHITE else chess.BLACK

    svg = chess.svg.board(
        board=tabuleiro,
        arrows=setas,
        orientation=orientacao,
        size=380
    )
    return svg

# ==============================================================================
# INTERFACE DO USUÁRIO (STREAMLIT)
# ==============================================================================

st.title("♟️ ChessMate — Seu Técnico Pessoal de Xadrez")
st.write("Analise visualmente seus erros e receba dicas de como melhorar.")

# Barra Lateral (Sidebar)
with st.sidebar:
    st.header("Configurações")
    usuario = st.text_input("Usuário do Chess.com:", value="LudelX")
    btn_analisar = st.button("🚀 Analisar Última Partida", type="primary")

if btn_analisar:
    with st.spinner("Buscando partida no Chess.com e analisando com o Stockfish..."):
        pgn_str = pegar_ultimo_pgn(usuario)
        
        if not pgn_str:
            st.error("Não foi possível encontrar partidas recentes para este usuário.")
        else:
            jogo = chess.pgn.read_game(io.StringIO(pgn_str))
            tabuleiro = jogo.board()
            
            brancas = jogo.headers.get('White', 'Brancas')
            pretas = jogo.headers.get('Black', 'Pretas')
            
            cor_usuario = chess.WHITE if brancas.lower() == usuario.lower() else chess.BLACK
            nome_cor = "Brancas ⚪" if cor_usuario == chess.WHITE else "Pretas 🔴"
            
            st.success(f"Partida encontrada: **{brancas}** vs **{pretas}** (Você jogou de {nome_cor})")
            st.divider()

            try:
                engine = chess.engine.SimpleEngine.popen_uci(STOCKFISH_PATH)
            except Exception as e:
                st.error(f"Erro ao carregar o Stockfish: {e}")
                st.stop()

            info_anterior = engine.analyse(tabuleiro, chess.engine.Limit(time=0.1))
            erros_encontrados = 0

            for i, lance in enumerate(jogo.mainline_moves()):
                cor_jogador = tabuleiro.turn
                numero_lance = (i // 2) + 1
                tabuleiro_antes = tabuleiro.copy()
                
                melhor_lance_obj = info_anterior.get("pv", [None])[0]
                melhor_lance_san = tabuleiro_antes.san(melhor_lance_obj) if melhor_lance_obj else "N/A"
                lance_jogado_san = tabuleiro_antes.san(lance)
                
                eval_antes, _ = obter_score_numerico(info_anterior["score"], cor_jogador)
                
                tabuleiro.push(lance)
                
                if tabuleiro.is_checkmate():
                    break
                    
                info_atual = engine.analyse(tabuleiro, chess.engine.Limit(time=0.1))
                eval_depois, eh_mate_depois = obter_score_numerico(info_atual["score"], cor_jogador)
                
                queda = eval_antes - eval_depois
                
                # Exibe o erro se for do usuário e queda >= 1.8 peões
                if queda >= 180 and cor_jogador == cor_usuario:
                    erros_encontrados += 1
                    
                    # Cria um Card de erro com duas colunas (Esquerda: Tabuleiro, Direita: Explicação)
                    col_tabuleiro, col_info = st.columns([1, 1.5])
                    
                    with col_tabuleiro:
                        # Renderiza o SVG com as setas no tabuleiro ANTES do lance
                        svg_code = gerar_svg_tabuleiro(tabuleiro_antes, lance, melhor_lance_obj, cor_usuario)
                        st.image(svg_code, use_container_width=False)

                    with col_info:
                        st.subheader(f"⚠️ Erro Grave no Lance {numero_lance}")
                        st.markdown(f"❌ **Você jogou:** `{lance_jogado_san}` *(Seta Vermelha)*")
                        st.markdown(f"✅ **O ideal era:** `{melhor_lance_san}` *(Seta Verde)*")
                        
                        if eh_mate_depois and eval_depois < 0:
                            st.error("💡 **Motivo:** Esse lance permitiu uma sequência de Xeque-Mate forçado!")
                        else:
                            st.warning(f"💡 **Perda de vantagem:** ~{queda / 100:.1f} peões")
                            
                        # Dicas extras
                        if melhor_lance_obj and tabuleiro_antes.is_capture(melhor_lance_obj):
                            st.info(f"🎯 **Dica:** O lance `{melhor_lance_san}` ganharia material.")
                            
                        casa_destino = lance.to_square
                        if tabuleiro.attackers(not cor_jogador, casa_destino) and not tabuleiro.attackers(cor_jogador, casa_destino):
                            st.info(f"🧩 **Dica:** A peça movida ficou sem defesa na casa `{chess.square_name(casa_destino)}`.")

                    st.divider()

                info_anterior = info_atual

            engine.quit()

            if erros_encontrados == 0:
                st.balloons()
                st.success("🎉 Incrível! Nenhum erro grave (blunder) foi detectado nesta partida.")