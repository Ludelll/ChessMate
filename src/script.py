import chess
import chess.engine
import chess.pgn
import io
import requests
from datetime import datetime

# ==============================================================================
# CONFIGURAÇÕES
# ==============================================================================
STOCKFISH_PATH = r"C:\Users\Inteli\Downloads\stockfish-windows-x86-64-avx2\stockfish\stockfish-windows-x86-64-avx2.exe"
USUARIO_CHESSCOM = "LudelX"

# ==============================================================================
# FUNÇÕES DE SUPORTE
# ==============================================================================

def pegar_ultimo_pgn_chesscom(nome_usuario):
    print(f"[*] Buscando a última partida de '{nome_usuario}' no Chess.com...")
    agora = datetime.now()
    url = f"https://api.chess.com/pub/player/{nome_usuario}/games/{agora.year}/{agora.month:02d}"
    headers = {"User-Agent": "ChessMate - contato: lucasdelmirio321@gmail.com"}
    
    resposta = requests.get(url, headers=headers)
    if resposta.status_code == 200:
        jogos = resposta.json().get("games", [])
        if jogos:
            print("[*] Partida carregada com sucesso!\n")
            return jogos[-1]["pgn"]
    print("[!] Não foi possível carregar a partida.")
    return None

def obter_score_numerico(score_obj, cor):
    """
    Retorna o valor em centipeões da perspectiva do jogador atual.
    Trata sequências de Mate para não quebrar a matemática.
    """
    pov = score_obj.pov(cor)
    if pov.is_mate():
        # Retorna um valor alto de mate dependendo de ser a favor ou contra
        return 10000 if pov.mate() > 0 else -10000, True
    return pov.score(), False

def analisar_partida(pgn_str, caminho_engine):
    jogo = chess.pgn.read_game(io.StringIO(pgn_str))
    tabuleiro = jogo.board()
    
    brancas = jogo.headers.get('White', 'Brancas')
    pretas = jogo.headers.get('Black', 'Pretas')
    
    print("="*60)
    print(f" ♟️  ANÁLISE DE PARTIDA: {brancas} vs {pretas}")
    print("="*60 + "\n")
    
    try:
        engine = chess.engine.SimpleEngine.popen_uci(caminho_engine)
    except Exception as e:
        print(f"[!] Erro ao abrir o Stockfish: {e}")
        return

    # Analisa a posição inicial
    info_anterior = engine.analyse(tabuleiro, chess.engine.Limit(time=0.1))

    for i, lance in enumerate(jogo.mainline_moves()):
        cor_jogador = tabuleiro.turn
        nome_jogador = "Brancas" if cor_jogador == chess.WHITE else "Pretas"
        numero_lance = (i // 2) + 1
        
        # Guarda o estado do tabuleiro antes do lance
        tabuleiro_antes = tabuleiro.copy()
        
        # Extrai o melhor lance recomendado pelo Stockfish e a notação humana (SAN)
        melhor_lance_obj = info_anterior.get("pv", [None])[0]
        melhor_lance_san = tabuleiro_antes.san(melhor_lance_obj) if melhor_lance_obj else "Desconhecido"
        lance_jogado_san = tabuleiro_antes.san(lance)
        
        # Avaliação ANTES do lance
        eval_antes, eh_mate_antes = obter_score_numerico(info_anterior["score"], cor_jogador)
        
        # Executa o lance
        tabuleiro.push(lance)
        
        # Avaliação DEPOIS do lance
        info_atual = engine.analyse(tabuleiro, chess.engine.Limit(time=0.1))
        eval_depois, eh_mate_depois = obter_score_numerico(info_atual["score"], cor_jogador)
        
        # Queda de avaliação (perspectiva de quem jogou)
        queda = eval_antes - eval_depois
        
        # Se perdeu mais de 1.8 peões (180 centipeões)
        if queda >= 180:
            print(f"⚠️ BLUNDER no Lance {numero_lance} ({nome_jogador})")
            print(f"   ❌ Você jogou: {lance_jogado_san}")
            print(f"   ✅ O ideal era: {melhor_lance_san}")
            
            # Explicações didáticas
            if eh_mate_depois and eval_depois < 0:
                print("   💡 Motivo: Permitiu uma sequência de Xeque-Mate forçado ao oponente!")
            else:
                print(f"   💡 Perda de vantagem: ~{queda / 100:.1f} peões")
                
            # Dicas táticas adicionais
            if melhor_lance_obj and tabuleiro_antes.is_capture(melhor_lance_obj):
                print(f"   🎯 Dica Tática: O lance {melhor_lance_san} ganharia material ou capturaria uma peça importante.")
            
            if tabuleiro.is_check():
                print("   ⚠️ Dica Tática: Seu lance deixou seu Rei vulnerável a Xeque!")
                
            # Checa se a peça jogada ficou pendurada
            casa_destino = lance.to_square
            if tabuleiro.attackers(not cor_jogador, casa_destino) and not tabuleiro.attackers(cor_jogador, casa_destino):
                print(f"   🧩 Dica Tática: A peça em {chess.square_name(casa_destino)} ficou pendurada (sem defesa).")

            print("-" * 60)
            
        info_anterior = info_atual

    engine.quit()
    print("\n[*] Análise Concluída com Sucesso!")

if __name__ == "__main__":
    meu_pgn = pegar_ultimo_pgn_chesscom(USUARIO_CHESSCOM)
    if meu_pgn:
        analisar_partida(meu_pgn, STOCKFISH_PATH)