#!/usr/bin/env python3
"""Análise técnica de uma criptomoeda: baixa candles públicos, calcula indicadores,
desenha o gráfico (PNG) e imprime um JSON com os números. Somente leitura de dados públicos.
Uso: python3 analise.py bitcoin --saida pasta"""
import argparse, json, os, re, sys, time, unicodedata, urllib.parse, urllib.request
import logging, numpy as np, pandas as pd
logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

APELIDOS = {"bitcoin":"BTC","ethereum":"ETH","ether":"ETH","solana":"SOL","ripple":"XRP","xrp":"XRP","cardano":"ADA",
 "dogecoin":"DOGE","doge":"DOGE","litecoin":"LTC","chainlink":"LINK","avalanche":"AVAX","polkadot":"DOT","tron":"TRX",
 "binancecoin":"BNB","bnb":"BNB","shiba":"SHIB","shibainu":"SHIB","toncoin":"TON","ton":"TON","sui":"SUI","pepe":"PEPE",
 "stellar":"XLM","uniswap":"UNI","zcash":"ZEC","monero":"XMR","hyperliquid":"HYPE","near":"NEAR","aave":"AAVE",
 "bitcoincash":"BCH","btc":"BTC","eth":"ETH","sol":"SOL","ada":"ADA","link":"LINK","ltc":"LTC"}
ESTAVEIS = {"USDT","USDC","DAI","FDUSD","TUSD","USDE","PYUSD","USDS","BRZ","USD1"}

def baixar(url, tentativas=2):
    for i in range(tentativas):
        try:
            r = urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0","Accept":"application/json"})
            return json.load(urllib.request.urlopen(r, timeout=25))
        except Exception:
            if i == tentativas-1: raise
            time.sleep(1.5)

def resolver(texto):
    """nome ou sigla -> (sigla, nome, preço CoinGecko, posição)"""
    limpo = re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", texto.lower()).encode("ascii","ignore").decode())
    sigla, nome, preco, pos = APELIDOS.get(limpo), None, None, None
    try:
        moedas = baixar("https://api.coingecko.com/api/v3/search?query="+urllib.parse.quote(sigla or texto.strip("/ ")))["coins"]
        alvo = (sigla or limpo).lower()
        norm = lambda s: re.sub(r"[^a-z0-9]","",s.lower())
        exatas = [m for m in moedas if alvo in (norm(m["symbol"]), norm(m["name"]), norm(m["id"]))] or moedas
        exatas.sort(key=lambda m: m.get("market_cap_rank") or 10**9)
        if exatas:
            m = exatas[0]; sigla = sigla or m["symbol"].upper(); nome = m["name"]; pos = m.get("market_cap_rank")
            preco = baixar(f"https://api.coingecko.com/api/v3/simple/price?ids={m['id']}&vs_currencies=usd").get(m["id"],{}).get("usd")
    except Exception: pass
    return sigla or limpo.upper(), nome or texto.strip("/ ").title(), preco, pos

def quadro(linhas):
    f = pd.DataFrame(linhas, columns=list("tohlcv")).astype(float).drop_duplicates("t").sort_values("t")
    f.index = pd.to_datetime(f.t, unit="s"); return f

def binance(s, i):
    d = baixar(f"https://data-api.binance.vision/api/v3/klines?symbol={s}USDT&interval={i}&limit=1000", 1)
    return quadro([[x[0]/1000,*x[1:6]] for x in d])
def gate(s, i):
    d = baixar(f"https://api.gateio.ws/api/v4/spot/candlesticks?currency_pair={s}_USDT&interval={i.replace('1w','7d')}&limit=1000", 1)
    return quadro([[x[0],x[5],x[3],x[4],x[2],x[6]] for x in d])
def kucoin(s, i):
    n = {"1w":"1week","1d":"1day","4h":"4hour"}[i]
    d = baixar(f"https://api.kucoin.com/api/v1/market/candles?symbol={s}-USDT&type={n}", 1)["data"]
    return quadro([[x[0],x[1],x[3],x[4],x[2],x[5]] for x in d])
def kraken(s, i):
    n = {"1w":10080,"1d":1440,"4h":240}[i]
    r = baixar(f"https://api.kraken.com/0/public/OHLC?pair={s}USD&interval={n}", 1)["result"]
    return quadro([[x[0],x[1],x[2],x[3],x[4],x[6]] for x in next(v for k,v in r.items() if k!="last")])

def candles(sigla, ref):
    motivos, melhor = [], None
    for nome, fn in (("Binance",binance),("Gate",gate),("KuCoin",kucoin),("Kraken",kraken)):
        try:
            d = fn(sigla,"1d")
            if len(d) < 30: raise ValueError("menos de 30 dias de histórico")
            if (pd.Timestamp.now("UTC").tz_localize(None)-d.index[-1]).days > 3: raise ValueError("par sem negociação recente")
            if ref and abs(d.c.iloc[-1]/ref-1) > .08: raise ValueError("preço difere do CoinGecko: provável moeda homônima")
            if melhor is None or len(d) > 1.5*len(melhor[2]): melhor = (nome, fn, d)
            if len(d) >= 260: break        # suficiente para a média de 200 dias
        except Exception as e: motivos.append(f"{nome}: {e}")
    if melhor:
        nome, fn, d = melhor; return nome, {"1d":d, "1w":fn(sigla,"1w"), "4h":fn(sigla,"4h")}
    sys.exit(json.dumps({"erro":f"Não encontrei candles confiáveis de {sigla}", "detalhes":motivos}, ensure_ascii=False, indent=1))

def indicadores(f):
    w = lambda x,n: x.ewm(alpha=1/n, adjust=False).mean()
    c = f.c; d = c.diff()
    f["rsi"] = 100-100/(1+w(d.clip(lower=0).fillna(0),14)/w(-d.clip(upper=0).fillna(0),14))
    f["macd"] = c.ewm(span=12,adjust=False).mean()-c.ewm(span=26,adjust=False).mean()
    f["sinal"] = f.macd.ewm(span=9,adjust=False).mean(); f["mdh"] = f.macd-f.sinal
    for n in (20,50,200): f[f"m{n}"] = c.rolling(n).mean()
    dp = c.rolling(20).std(ddof=0); f["bs"], f["bi"] = f.m20+2*dp, f.m20-2*dp
    tr = pd.concat([f.h-f.l,(f.h-c.shift()).abs(),(f.l-c.shift()).abs()],axis=1).max(axis=1); f["atr"] = w(tr,14)
    up, dn = f.h.diff(), -f.l.diff()
    f["dip"] = 100*w(up.where((up>dn)&(up>0),0),14)/f.atr; f["dim"] = 100*w(dn.where((dn>up)&(dn>0),0),14)/f.atr
    f["adx"] = w((100*(f.dip-f.dim).abs()/(f.dip+f.dim)).fillna(0),14)
    f["vm20"] = f.v.rolling(20).mean(); return f

def tendencia(f):
    """-5 a +5: preço x m50, preço x m200, inclinação da m50, histograma do MACD, DI+ x DI-"""
    x, s = f.iloc[-1], []
    for n in ("m50","m200"):
        if pd.notna(x[n]): s.append(1 if x.c>x[n] else -1)
    if len(f)>60 and pd.notna(f.m50.iloc[-6]): s.append(1 if x.m50>f.m50.iloc[-6] else -1)
    s += [1 if x.mdh>0 else -1, 1 if x.dip>x.dim else -1]
    m = sum(s)/len(s)
    return ("ALTA" if m>=.5 else "BAIXA" if m<=-.5 else "MISTA"), f"{sum(s):+d} de {len(s)}"

def niveis(d, sem):
    """Topos e fundos (2 candles de cada lado) agrupados por 0,5 ATR. Nível rompido troca de papel."""
    p, atr = d.c.iloc[-1], d.atr.iloc[-1]
    def achar(f):
        aceitos, H, L = [], f.h.values, f.l.values
        for i in range(len(f)-2, 1, -1):   # do mais recente ao mais antigo
            j = slice(i-2, min(i+3,len(f)))
            for v, ok in ((H[i], H[i]==H[j].max()), (L[i], L[i]==L[j].min())):
                if not ok: continue
                perto = next((a for a in aceitos if abs(a["preco"]-v)<=.5*atr), None)
                if perto: perto["toques"] += 1
                else: aceitos.append({"preco":float(v),"toques":1,"data":f.index[i]})
        R = sorted((a for a in aceitos if a["preco"]>p+.15*atr), key=lambda a:a["preco"])[:3]
        S = sorted((a for a in aceitos if a["preco"]<p-.15*atr), key=lambda a:-a["preco"])[:3]
        return R, S
    R, S = achar(d.tail(180)); 
    if len(R)<3 or len(S)<3:
        for f in (d, sem):                 # amplia o histórico quando faltam níveis
            R2, S2 = achar(f); R = R if len(R)>=len(R2) else R2; S = S if len(S)>=len(S2) else S2
    return R, S

def br(v, casas=None):
    if v is None or pd.isna(v): return "n/d"
    if casas is None:
        a = abs(v); casas = 0 if a>=1000 else 2 if a>=1 else min(12, 3-int(np.floor(np.log10(a)))) if a>0 else 2
    return f"{v:,.{casas}f}".replace(",","_").replace(".",",").replace("_",".")

FUNDO, PAINEL, GRADE, TXT, TXT2 = "#0B1424","#101C30","#22314A","#F2F6FC","#A3B1C6"
VERDE, VERM, M20, M50, M200 = "#22B07D", "#F0525F", "#1E9FD8", "#C78A14", "#9D75F0"
COR = {"ALTA":VERDE,"BAIXA":VERM,"MISTA":"#8796AD"}

def grafico(nome, sigla, corretora, q, R, S, tend, medo, arq):
    plt.rcParams["font.family"] = ["Inter","DejaVu Sans"]
    d = q["1d"]; g = d.tail(110); n = len(g); x = np.arange(n); p = g.c.iloc[-1]; ult = g.iloc[-1]
    var = (p/d.c.iloc[-2]-1)*100; up = (g.c>=g.o).values; cor = np.where(up,VERDE,VERM)
    fig = plt.figure(figsize=(14,15.5), dpi=120, facecolor=FUNDO)
    T = lambda a,b,s,**k: fig.text(a,b,s,**{**dict(color=TXT,va="center"),**k})
    T(.04,.968,f"{nome} ({sigla})",size=27,weight="bold")
    T(.04,.941,f"Gráfico diário · {corretora} · {pd.Timestamp.now('America/Sao_Paulo'):%d/%m/%Y %H:%M} (Brasília)",size=13,color=TXT2)
    T(.96,.968,f"US$ {br(p)}",size=27,weight="bold",ha="right")
    T(.96,.941,f"{'▲' if var>=0 else '▼'} {br(abs(var),2)}% no dia (UTC)",size=13,color=VERDE if var>=0 else VERM,ha="right",family="DejaVu Sans")
    itens = [("SEMANAL",tend["1w"][0],f"RSI {br(q['1w'].rsi.iloc[-1],1)}"),("DIÁRIO",tend["1d"][0],f"RSI {br(ult.rsi,1)}"),
             ("4 HORAS",tend["4h"][0],f"RSI {br(q['4h'].rsi.iloc[-1],1)}"),
             ("FORÇA (ADX)",br(ult.adx,0),"tendência forte" if ult.adx>=25 else "tendência fraca"),
             ("OSCILAÇÃO (ATR)",br(ult.atr/p*100,1)+"%","média por dia")]
    if medo: itens.append(("MEDO E GANÂNCIA",str(medo[0]),medo[1]))
    larg = (.92-.012*(len(itens)-1))/len(itens)
    for i,(a,b,c) in enumerate(itens):
        X = .04+i*(larg+.012)
        fig.add_artist(FancyBboxPatch((X,.862),larg,.056,boxstyle="round,pad=0,rounding_size=.006",fc=PAINEL,ec=GRADE,transform=fig.transFigure))
        T(X+.011,.907,a,size=10,color=TXT2); T(X+.011,.888,b,size=17,weight="bold",color=COR.get(b,TXT)); T(X+.011,.870,c,size=10.5,color=TXT2)
    def eixo(b,h,t):
        a = fig.add_axes([.04,b,.80,h],facecolor=PAINEL)
        for s in a.spines.values(): s.set_visible(False)
        a.grid(axis="y",color=GRADE,lw=.7); a.set_axisbelow(True); a.tick_params(colors=TXT2,length=0,labelsize=10.5)
        a.yaxis.tick_right(); a.set_xlim(-1,n+1); a.set_xticks([])
        a.text(.008,1.012,t,transform=a.transAxes,color=TXT,size=12,weight="bold",va="bottom"); return a
    a = eixo(.425,.405,"")
    a.vlines(x,g.l,g.h,color=cor,lw=1.1,zorder=3)
    esc = max(g.h.max()-g.l.min(),1e-12)
    a.bar(x,np.maximum((g.c-g.o).abs(),esc*.0015),bottom=g[["o","c"]].min(axis=1),width=.68,color=cor,zorder=4)
    a.fill_between(x,g.bi,g.bs,color=M20,alpha=.06,lw=0)
    leg = []
    for k,c,t in (("m20",M20,"Média 20"),("m50",M50,"Média 50"),("m200",M200,"Média 200")):
        if g[k].notna().any(): leg.append((a.plot(x,g[k],color=c,lw=2,zorder=5)[0],f"{t}: {br(ult[k])}"))
    leg.append((plt.Rectangle((0,0),1,1,fc=M20,alpha=.2),"Bandas de Bollinger"))
    fig.legend([l[0] for l in leg],[l[1] for l in leg],loc="center left",bbox_to_anchor=(.034,.844),ncol=4,frameon=False,labelcolor=TXT,fontsize=11.5,handlelength=1.6,columnspacing=1.8)
    lo, hi = g.l.min(), g.h.max(); perto = [z["preco"] for z in R+S if lo-esc*.35<z["preco"]<hi+esc*.35]
    lo, hi = min([lo]+perto), max([hi]+perto); m = (hi-lo)*.04; a.set_ylim(lo-m,hi+m); a.set_yticks([])
    marc = [(z["preco"],f"R{i+1}",VERM) for i,z in enumerate(R)]+[(z["preco"],f"S{i+1}",VERDE) for i,z in enumerate(S)]
    marc = [z for z in marc if lo-m<=z[0]<=hi+m]+[(p,"Atual",TXT)]
    datas = {f"R{i+1}":z["data"] for i,z in enumerate(R)}|{f"S{i+1}":z["data"] for i,z in enumerate(S)}
    marc.sort(); mi = (hi-lo+2*m)*.054; ys = [z[0] for z in marc]      # afasta etiquetas que colidem
    for _ in range(200):
        for i in range(len(ys)-1):
            f = mi-(ys[i+1]-ys[i])
            if f>0: ys[i]-=f/2; ys[i+1]+=f/2
        ys = [min(max(y,lo-m+mi/2),hi+m-mi/2) for y in ys]
    for (v,t,c),y in zip(marc,ys):
        ini = 0 if t=="Atual" or datas[t]<g.index[0] else g.index.get_loc(datas[t])
        a.plot([ini,n+1],[v,v],color=c,lw=1.1 if t=="Atual" else 1.7,ls=":" if t=="Atual" else "--",zorder=6)
        a.plot([n+1,n+2.6],[v,y],color=c,lw=1,clip_on=False)
        a.text(n+3,y,f"{t}  {br(v)}",color="#0B1424" if t=="Atual" else "#FFFFFF",size=12,weight="bold",va="center",clip_on=False,
               bbox=dict(boxstyle="round,pad=.32",fc=TXT if t=="Atual" else {VERM:"#B4303C",VERDE:"#147A55"}[c],ec="none"))
    b = eixo(.315,.075,"Volume (linha: média de 20 dias)")
    b.bar(x,g.v,width=.68,color=cor); b.plot(x,g.vm20,color=TXT2,lw=1.6)
    b.set_yticks([]); 
    r = eixo(.185,.095,f"RSI (14): {br(ult.rsi,1)}"); r.set_ylim(10,90); r.set_yticks([30,50,70])
    r.axhspan(70,90,color=VERM,alpha=.12,lw=0); r.axhspan(10,30,color=VERDE,alpha=.12,lw=0)
    r.text(.5,79,"Sobrecomprado",color=TXT2,size=10,va="center"); r.text(.5,20,"Sobrevendido",color=TXT2,size=10,va="center")
    r.plot(x,g.rsi,color=M20,lw=2); r.plot(n-1,ult.rsi,"o",color=M20,ms=9,mec=PAINEL,mew=2)
    k = eixo(.060,.090,"MACD (12, 26, 9)"); k.bar(x,g.mdh,width=.68,color=np.where(g.mdh>=0,VERDE,VERM),alpha=.75)
    k.plot(x,g.macd,color=M20,lw=2,label="MACD"); k.plot(x,g.sinal,color=M50,lw=2,label="Sinal"); k.set_yticks([0]); k.set_yticklabels(["0"])
    k.legend(loc="lower right",bbox_to_anchor=(1,.98),ncol=2,frameon=False,labelcolor=TXT,fontsize=11,borderaxespad=0)
    mes = ["jan","fev","mar","abr","mai","jun","jul","ago","set","out","nov","dez"]
    pos = list(range(4,n,15)); k.set_xticks(pos); k.set_xticklabels([f"{g.index[i].day} {mes[g.index[i].month-1]}" for i in pos])
    T(.04,.018,"Leitura técnica informativa. Não é recomendação de compra ou venda.",size=10.5,color=TXT2)
    T(.96,.018,"R = resistência   S = suporte",size=10.5,color=TXT2,ha="right")
    fig.savefig(arq,facecolor=FUNDO); plt.close(fig)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("moeda",nargs="+"); ap.add_argument("--saida",default="."); o = ap.parse_args()
    sigla, nome, ref, pos = resolver(" ".join(o.moeda))
    if sigla in ESTAVEIS: sys.exit(json.dumps({"erro":f"{sigla} é uma stablecoin, análise de tendência não se aplica"},ensure_ascii=False))
    corretora, q = candles(sigla, ref)
    for f in q.values(): indicadores(f)
    d = q["1d"]; R, S = niveis(d,q["1w"]); tend = {k:tendencia(v) for k,v in q.items()}; p = d.c.iloc[-1]
    medo = fund = None
    try:
        z = baixar("https://api.alternative.me/fng/")["data"][0]; v = int(z["value"])
        medo = (v, "medo extremo" if v<25 else "medo" if v<46 else "neutro" if v<55 else "ganância" if v<76 else "ganância extrema")
    except Exception: pass
    try: fund = float(baixar(f"https://api.gateio.ws/api/v4/futures/usdt/contracts/{sigla}_USDT")["funding_rate"])*100
    except Exception: pass
    os.makedirs(o.saida,exist_ok=True); arq = os.path.abspath(os.path.join(o.saida,f"analise_{sigla.lower()}_{pd.Timestamp.now('America/Sao_Paulo'):%Y-%m-%d_%Hh%M}.png"))
    grafico(nome,sigla,corretora,q,R,S,tend,medo,arq)
    fech = d.iloc[:-1]; m30 = fech.tail(30); alta, baixa = m30.v[m30.c>m30.o].mean(), m30.v[m30.c<m30.o].mean()
    var = lambda k: br((p/d.c.iloc[-1-k]-1)*100,1)+"%" if len(d)>k else "n/d"
    def tf(k):
        x = q[k].iloc[-1]; dist = lambda m: br((x.c/x[m]-1)*100,1)+"%" if pd.notna(x[m]) else "n/d"
        ant = q[k].mdh.iloc[-4]
        return {"tendencia":tend[k][0],"placar":tend[k][1],"rsi":br(x.rsi,1),"macd":br(x.macd),"sinal_macd":br(x.sinal),
          "histograma_macd":("positivo" if x.mdh>0 else "negativo")+(" e subindo" if x.mdh>ant else " e caindo"),
          "media20":br(x.m20),"media50":br(x.m50),"media200":br(x.m200),"preco_vs_media50":dist("m50"),"preco_vs_media200":dist("m200"),
          "adx":br(x.adx,0),"di_compra":br(x.dip,0),"di_venda":br(x.dim,0),"bollinger":[br(x.bi),br(x.bs)]}
    lista = lambda L,t: [{"nivel":f"{t}{i+1}","preco":br(z["preco"]),"distancia":br((z["preco"]/p-1)*100,1)+"%","toques":z["toques"],"data":f"{z['data']:%d/%m/%Y}"} for i,z in enumerate(L)]
    print(json.dumps({"grafico":arq,"moeda":nome,"sigla":sigla,"posicao_mercado":pos,"fonte":corretora,
      "horario_brasilia":f"{pd.Timestamp.now('America/Sao_Paulo'):%d/%m/%Y %H:%M}","preco_usd":br(p),
      "variacao":{"7d":var(7),"30d":var(30),"90d":var(90)},"dias_de_historico":len(d),
      "semanal":tf("1w"),"diario":tf("1d"),"4h":tf("4h"),"resistencias":lista(R,"R"),"suportes":lista(S,"S"),
      "atr_diario":br(d.atr.iloc[-1]),"atr_pct":br(d.atr.iloc[-1]/p*100,1)+"%",
      "volume":{"ultimo_dia_fechado":br(fech.v.iloc[-1],0),"media20":br(fech.vm20.iloc[-1],0),"media_dias_alta_30d":br(alta,0),"media_dias_queda_30d":br(baixa,0)},
      "medo_e_ganancia":medo,"funding_pct":br(fund,4) if fund is not None else None},ensure_ascii=False,indent=1))
if __name__ == "__main__": main()
