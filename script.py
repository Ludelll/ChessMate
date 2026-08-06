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
    headers = {"User-Agent": "ChessCoachBot - contato: seuemail@email.com"}
    
    resposta = requests.get(url, headers=headers)
    if resposta.status_code == 200:
        jogos = resposta.json().get("games", [])
        if jogos:
            print("[*] Partida carregada com sucesso!\n")
            return jogos[-1]["pgn"]
    print("[!] Não foi possível carregar a partida.")
    return None

def obter_score_numerico(score_obj, cor):
    pov = score_obj.pov(cor)
    if pov.is_mate():
        return 10000 if pov.mate() > 0 else -10000, True
    return pov.score(), False

def analisar_partida(pgn_str, caminho_engine, nome_usuario):
    jogo = chess.pgn.read_game(io.StringIO(pgn_str))
    tabuleiro = jogo.board()
    
    brancas = jogo.headers.get('White', 'Brancas')
    pretas = jogo.headers.get('Black', 'Pretas')
    
    # Descobre com qual cor o usuário jogou
    if brancas.lower() == nome_usuario.lower():
        cor_do_usuario = chess.WHITE
        nome_cor_usuario = "Brancas"
    else:
        cor_do_usuario = chess.BLACK
        nome_cor_usuario = "Pretas"
    
    print("="*60)
    print(f" ♟️  COACH PESSOAL: Analisando seus lances de {nome_cor_usuario}")
    print(f" 🏆  PARTIDA: {brancas} vs {pretas}")
    print("="*60 + "\n")
    
    try:
        engine = chess.engine.SimpleEngine.popen_uci(caminho_engine)
    except Exception as e:
        print(f"[!] Erro ao abrir o Stockfish: {e}")
        return

    info_anterior = engine.analyse(tabuleiro, chess.engine.Limit(time=0.1))

    for i, lance in enumerate(jogo.mainline_moves()):
        cor_jogador = tabuleiro.turn
        numero_lance = (i // 2) + 1
        
        tabuleiro_antes = tabuleiro.copy()
        melhor_lance_obj = info_anterior.get("pv", [None])[0]
        melhor_lance_san = tabuleiro_antes.san(melhor_lance_obj) if melhor_lance_obj else "Desconhecido"
        lance_jogado_san = tabuleiro_antes.san(lance)
        
        eval_antes, eh_mate_antes = obter_score_numerico(info_anterior["score"], cor_jogador)
        
        # Executa o lance
        tabuleiro.push(lance)
        
        # Se o lance deu Xeque-Mate, o jogo acabou. Não é um blunder!
        if tabuleiro.is_checkmate():
            break
            
        info_atual = engine.analyse(tabuleiro, chess.engine.Limit(time=0.1))
        eval_depois, eh_mate_depois = obter_score_numerico(info_atual["score"], cor_jogador)
        
        queda = eval_antes - eval_depois
        
        # Só exibe se for um erro grave (>= 180) E se foi o turno do usuário!
        if queda >= 180 and cor_jogador == cor_do_usuario:
            print(f"⚠️ BLUNDER no Lance {numero_lance}")
            print(f"   ❌ Você jogou: {lance_jogado_san}")
            print(f"   ✅ O ideal era: {melhor_lance_san}")
            
            if eh_mate_depois and eval_depois < 0:
                print("   💡 Motivo: Permitiu uma sequência de Xeque-Mate forçado ao oponente!")
            else:
                print(f"   💡 Perda de vantagem: ~{queda / 100:.1f} peões")
                
            if melhor_lance_obj and tabuleiro_antes.is_capture(melhor_lance_obj):
                print(f"   🎯 Dica Tática: O lance {melhor_lance_san} ganharia material ou capturaria uma peça importante.")
            
            if tabuleiro.is_check():
                print("   ⚠️ Dica Tática: Seu lance deixou seu Rei vulnerável a Xeque!")
                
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
        # Passando o nome de usuário para a função filtrar os lances
        analisar_partida(meu_pgn, STOCKFISH_PATH, USUARIO_CHESSCOM)