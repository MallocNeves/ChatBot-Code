#!/usr/bin/env python3
# chatbot_pizzaria_v2_pagamento.py  (ATUALIZADO: divisão de pagamento em 2/3 formas - opção A)

import tkinter as tk
from tkinter import scrolledtext, messagebox
from datetime import datetime, time
import os
import unicodedata

PASTA_PEDIDOS = "pedidos"
PASTA_RELATORIOS = "relatorios"
for p in (PASTA_PEDIDOS, PASTA_RELATORIOS):
    if not os.path.exists(p):
        os.mkdir(p)

PRECOS = {
    "calabresa": 40.0,
    "portuguesa": 45.0,
    "frango": 42.0,
    "quatro queijos": 48.0,
    "marguerita": 44.0
}

REFRIGERANTES = ["Coca-Cola", "Guaraná", "Fanta", "Água"]

PRECO_REFRI = 8.0
BORDA_OPCOES = ["catupiry", "cheddar", "cream cheese", "chocolate"]
PRECO_BORDA = 15.0
MAX_PIZZAS = 3
ATENDENTE_TEL = "+5581986107303"

# Estado global do fluxo
etapa = 0
subetapa = ""
pedido = {}
pizza_temp = {}
bebida_temp = {}

modo_teste_forcado = False  # <-- Para liberar atendimento digitando "teste"

# Variáveis do subfluxo de pagamento fracionado (opção 6 - Outras)
pagamento_step = 0          # controla passos internos: 0 = inativo
pagamento_split_count = 0   # 2 ou 3
pagamentos_temp = []        # lista temporária de pagamentos a montar
pagamento_current_choice = ""  # nome da forma escolhida no passo atual


def dentro_horario():
    agora = datetime.now().time()
    return time(18, 0) <= agora <= time(23, 0)


def normalize_text(s: str) -> str:
    if not isinstance(s, str):
        return ""
    s = ''.join(ch for ch in unicodedata.normalize('NFKD', s.lower().strip()) if not unicodedata.combining(ch))
    return s


def append_chat(texto: str):
    chat.insert(tk.END, texto + ("\n" if not texto.endswith("\n") else ""))
    chat.see(tk.END)


def transferir_para_atendente_simulado():
    msg = ("Nosso atendimento virtual permite até 3 pizzas por pedido. "
           "Como atingiu o limite máximo, estarei transferindo seu pedido para um atendente humano.")
    append_chat("Bot: " + msg + "\n")
    try:
        messagebox.showinfo("Transferência", msg + "\n\nAguarde enquanto conectamos você ao atendente.")
    except:
        pass
    reset_conversacao()


def reset_conversacao():
    global etapa, subetapa, pedido, pizza_temp, bebida_temp, modo_teste_forcado
    global pagamento_step, pagamento_split_count, pagamentos_temp, pagamento_current_choice

    pedido = {
        "pizzas": [],
        "borda": None,
        "bebidas": [],
        "tipo_entrega": None,
        "endereco": None,
        "forma_pagamento": None,  # usado para opções 1..5
        "pagamentos": [],         # lista estruturada quando usar opção 6 (Outras)
        "taxa_entrega": 0.0,
        "total": 0.0
    }
    pizza_temp = {}
    bebida_temp = {}
    etapa = 0
    subetapa = ""
    # modo_teste_forcado não é resetado automaticamente aqui (permanece para sessão de testes)

    # reset subfluxo pagamento
    pagamento_step = 0
    pagamento_split_count = 0
    pagamentos_temp = []
    pagamento_current_choice = ""


def cancelar_pedido():
    reset_conversacao()
    return ("❌ Pedido cancelado.\n"
            "O que deseja?\n"
            "1️⃣ Fazer Pedido\n2️⃣ Ver Cardápio\n3️⃣ Sair")


def enviar_texto():
    msg_raw = entrada.get()
    msg = msg_raw.strip()
    if not msg:
        return
    append_chat(f"Você: {msg}")
    entrada.delete(0, tk.END)

    try:
        resposta = processar_mensagem(msg)
        if resposta:
            append_chat(f"Bot: {resposta}\n")
    except Exception as e:
        append_chat(f"Bot: Erro interno: {e}\n")
        reset_conversacao()


def _formas_pagamento_map():
    return {
        "1": "Em espécie (dinheiro)",
        "2": "Crédito",
        "3": "Débito",
        "4": "Pix na hora",
        "5": "Pix pelo sistema",
    }


def _menu_formas_pagamento_sem_outras():
    return ("Escolha a forma de pagamento:\n0 - Cancelar\n"
            "1 - Em espécie (dinheiro)\n2 - Crédito\n3 - Débito\n"
            "4 - Pix na hora\n5 - Pix pelo sistema\n6 - Outras")


def _menu_formas_simples():
    texto = ""
    for k, v in _formas_pagamento_map().items():
        texto += f"{k} - {v}\n"
    return texto


def _parse_valor_informado(s: str) -> float:
    """
    Tenta extrair um número do texto enviado pelo usuário.
    Aceita '50', '50.00', '50,00', 'R$ 50', etc.
    Retorna float ou lança ValueError.
    """
    s = s.strip().lower()
    # remover 'r$', espaços, etc
    s = s.replace("r$", "").replace(" ", "").replace("rs", "")
    s = s.replace(",", ".")
    # manter apenas dígitos e ponto
    allowed = "0123456789."
    filtrado = ''.join(ch for ch in s if ch in allowed)
    if not filtrado:
        raise ValueError("Valor inválido")
    return float(filtrado)


def processar_mensagem(msg_raw: str) -> str:
    global etapa, subetapa, pizza_temp, pedido, bebida_temp, modo_teste_forcado
    global pagamento_step, pagamento_split_count, pagamentos_temp, pagamento_current_choice

    msg = normalize_text(msg_raw)

    # --- LIBERAÇÃO POR "TESTE"
    if "teste" == msg:
        modo_teste_forcado = True
        reset_conversacao()
        etapa = 1
        return ("🟢 MODO TESTE ATIVADO!\n"
                "Atendimento liberado independentemente do horário.\n\n"
                "O que deseja?\n1️⃣ Fazer Pedido\n2️⃣ Ver Cardápio\n3️⃣ Sair")

    # --- HORÁRIO DE ATENDIMENTO (somente quando etapa == 0)
    if etapa == 0:
        if not dentro_horario() and not modo_teste_forcado:
            return ("⚠ Nosso horário de atendimento é das 18:00 às 23:00.\n"
                    "Digite **teste** para usar o sistema em modo de teste.")
        reset_conversacao()
        etapa = 1
        return ("Olá! 🍕 Bem-vindo à Pizzaria Sabor da Massa!\n"
                "O que deseja?\n1️⃣ Fazer Pedido\n2️⃣ Ver Cardápio\n3️⃣ Sair")

    # ---- OPÇÃO DE CANCELAR (sempre que menu numerado aparecer)
    if msg == "0":
        return cancelar_pedido()

    # ------------- Subfluxo: Pagamento Fracionado (etapas 8.6 / 8.7) -------------
    # Se estivermos dentro do subfluxo de pagamento (pagamento_step != 0), tratar primeiro
    if pagamento_step != 0:
        # etapa em que escolhemos 2 ou 3 formas: pagamento_step == 1
        if pagamento_step == 1:
            if msg not in ("1", "2"):
                return "Escolha 0 (cancelar), 1 (Em 2 formas) ou 2 (Em 3 formas)."
            if msg == "1":
                pagamento_split_count = 2
            else:
                pagamento_split_count = 3
            pagamentos_temp = []
            pagamento_step = 2  # iniciar coleta da forma 1
            return ("Agora escolha a forma de pagamento 1:\n" +
                    _menu_formas_simples().strip() + "\n0 - Cancelar")
        # pagamento_step == 2 -> aguardando escolha da forma 1
        if pagamento_step == 2:
            if msg not in ("1", "2", "3", "4", "5"):
                return "Escolha uma forma válida (1 a 5) ou 0 para cancelar."
            pagamento_current_choice = _formas_pagamento_map()[msg]
            pagamento_step = 3  # pedir valor para forma 1
            return (f"Informe o valor para {pagamento_current_choice} (ex: 50,00). Total do pedido: R$ {pedido.get('total',0.0):.2f}")
        # pagamento_step == 3 -> aguardando valor da forma 1
        if pagamento_step == 3:
            # interpretar valor
            try:
                valor1 = _parse_valor_informado(msg_raw)
            except:
                return "Valor inválido. Digite apenas o número (ex: 50 ou 50,00)."
            total_atual = pedido.get("total", 0.0)
            if valor1 <= 0:
                return "Valor deve ser maior que zero. Tente novamente."
            if valor1 > total_atual:
                return f"O valor informado não pode exceder o total (R$ {total_atual:.2f}). Digite um valor menor."
            # armazenar primeira forma
            pagamentos_temp.append({"forma": pagamento_current_choice, "valor": round(valor1, 2)})
            # Se o split for 2, calcular restante e pedir escolha da forma 2
            if pagamento_split_count == 2:
                restante = round(total_atual - valor1, 2)
                if restante < 0:
                    return "Erro no cálculo do restante. Tente novamente."
                if restante == 0:
                    # já fechado — aplicar pagamentos e seguir para resumo
                    pedido["pagamentos"] = pagamentos_temp.copy()
                    pagamento_step = 0
                    etapa = 9
                    return resumo_pedido()
                # pedir forma 2 (valor será o restante)
                pagamento_step = 4  # escolher forma 2
                return (f"Valor restante a ser pago: R$ {restante:.2f}\n"
                        "Escolha a forma de pagamento 2:\n" + _menu_formas_simples().strip() + "\n0 - Cancelar")
            else:
                # split_count == 3 -> pedir forma 2
                pagamento_step = 4
                return "Agora escolha a forma de pagamento 2:\n" + _menu_formas_simples().strip() + "\n0 - Cancelar"
        # pagamento_step == 4 -> aguardando escolha da forma 2
        if pagamento_step == 4:
            if msg not in ("1", "2", "3", "4", "5"):
                return "Escolha uma forma válida (1 a 5) ou 0 para cancelar."
            pagamento_current_choice = _formas_pagamento_map()[msg]
            if pagamento_split_count == 2:
                # atribuir automaticamente o restante
                total_atual = pedido.get("total", 0.0)
                valor_ja = sum(p["valor"] for p in pagamentos_temp)
                restante = round(total_atual - valor_ja, 2)
                # aceitar restante >= 0
                pagamentos_temp.append({"forma": pagamento_current_choice, "valor": restante})
                pedido["pagamentos"] = pagamentos_temp.copy()
                pagamento_step = 0
                etapa = 9
                return resumo_pedido()
            else:
                # split_count == 3 -> pedir valor para forma 2
                pagamento_step = 5
                return (f"Informe o valor para {pagamento_current_choice} (ex: 30,00). Total do pedido: R$ {pedido.get('total',0.0):.2f}\n"
                        f"Já informado: R$ {sum(p['valor'] for p in pagamentos_temp):.2f}")
        # pagamento_step == 5 -> aguardando valor para forma 2 (no split de 3)
        if pagamento_step == 5:
            try:
                valor2 = _parse_valor_informado(msg_raw)
            except:
                return "Valor inválido. Digite apenas o número (ex: 50 ou 50,00)."
            if valor2 <= 0:
                return "Valor deve ser maior que zero. Tente novamente."
            total_atual = pedido.get("total", 0.0)
            valor_ja = sum(p["valor"] for p in pagamentos_temp)
            if (valor_ja + valor2) > total_atual:
                return f"A soma dos valores não pode exceder o total (R$ {total_atual:.2f}). Digite um valor menor."
            pagamentos_temp.append({"forma": pagamento_current_choice, "valor": round(valor2, 2)})
            restante = round(total_atual - sum(p['valor'] for p in pagamentos_temp), 2)
            if restante < 0:
                return "Erro no cálculo do restante. Tente novamente."
            if restante == 0:
                # fechou exatamente com 2 formas (mesmo que tenha dito 3) -> aplicar e seguir
                pedido["pagamentos"] = pagamentos_temp.copy()
                pagamento_step = 0
                etapa = 9
                return resumo_pedido()
            # pedir escolha da forma 3 (valor será o restante)
            pagamento_step = 6
            return (f"Valor restante a ser pago: R$ {restante:.2f}\n"
                    "Escolha a forma de pagamento 3:\n" + _menu_formas_simples().strip() + "\n0 - Cancelar")
        # pagamento_step == 6 -> aguardando escolha da forma 3 (valor automático)
        if pagamento_step == 6:
            if msg not in ("1", "2", "3", "4", "5"):
                return "Escolha uma forma válida (1 a 5) ou 0 para cancelar."
            pagamento_current_choice = _formas_pagamento_map()[msg]
            total_atual = pedido.get("total", 0.0)
            restante = round(total_atual - sum(p['valor'] for p in pagamentos_temp), 2)
            pagamentos_temp.append({"forma": pagamento_current_choice, "valor": restante})
            pedido["pagamentos"] = pagamentos_temp.copy()
            pagamento_step = 0
            etapa = 9
            return resumo_pedido()

    # ------------- Fluxo normal segue -------------
    if etapa == 1:
        if msg == "1":
            etapa = 2
            subetapa = "tipo_pizza"
            return "Vamos começar.\n0 - Cancelar\n1 - Inteira\n2 - Meia a Meia"

        if msg == "2":
            return mostrar_cardapio()

        if msg == "3":
            reset_conversacao()
            return "Até logo! 👋"

        return "Escolha uma opção válida (0 a 3)."

    # ---- ETAPA 2 (PIZZAS)
    if etapa == 2:
        if len(pedido["pizzas"]) >= MAX_PIZZAS:
            transferir_para_atendente_simulado()
            return None

        if subetapa == "tipo_pizza":
            if msg == "1":
                subetapa = "inteira"
                return menu_pizzas()
            if msg == "2":
                pizza_temp = {"sabores": [], "preco": 0.0}
                subetapa = "meia_1"
                return menu_pizzas("primeira metade")
            return "Responda 0 (cancelar), 1 (inteira) ou 2 (meia)."

        if subetapa == "inteira":
            try:
                idx = int(msg) - 1
                sabor = list(PRECOS.keys())[idx]
            except:
                return "Escolha o número correspondente ao sabor."
            preco = PRECOS[sabor]
            pizza_temp = {"sabores": [sabor.capitalize()], "preco": preco}
            subetapa = "observacao"
            return "Deseja adicionar observação? (ou 'não')"

        if subetapa == "meia_1":
            try:
                idx = int(msg) - 1
                sabor1 = list(PRECOS.keys())[idx]
            except:
                return "Escolha o número correspondente ao sabor para a primeira metade."
            pizza_temp["sabores"].append(sabor1.capitalize())
            subetapa = "meia_2"
            return menu_pizzas("segunda metade")

        if subetapa == "meia_2":
            try:
                idx = int(msg) - 1
                sabor2 = list(PRECOS.keys())[idx]
            except:
                return "Escolha o número correspondente ao sabor."
            pizza_temp["sabores"].append(sabor2.capitalize())
            preco = max(PRECOS[pizza_temp["sabores"][0].lower()], PRECOS[sabor2])
            pizza_temp["preco"] = preco
            subetapa = "observacao"
            return "Deseja adicionar observação? (ou 'não')"

        if subetapa == "observacao":
            if msg in ["nao", "não", "sem"]:
                pizza_temp["observacao"] = ""
            else:
                pizza_temp["observacao"] = msg_raw.strip().capitalize()

            subetapa = "borda_por_pizza"
            return menu_bordas()

        if subetapa == "borda_por_pizza":
            try:
                escolha = int(msg)
                if escolha == len(BORDA_OPCOES) + 1:
                    pizza_temp["borda"] = "Sem borda"
                elif 1 <= escolha <= len(BORDA_OPCOES):
                    pizza_temp["borda"] = BORDA_OPCOES[escolha - 1].capitalize()
                else:
                    return "Escolha um número válido."
            except:
                return "Escolha por número."

            pedido["pizzas"].append(pizza_temp.copy())
            pizza_temp.clear()
            etapa = 3
            subetapa = ""
            return "🍕 Pizza adicionada!\n0 - Cancelar\nDeseja outra? (1 - Sim / 2 - Não)"

    # ---- ETAPA 3 (ADICIONAR MAIS PIZZAS)
    if etapa == 3:
        if msg == "1":
            if len(pedido["pizzas"]) >= MAX_PIZZAS:
                transferir_para_atendente_simulado()
                return None
            etapa = 2
            subetapa = "tipo_pizza"
            return ("Ok — próxima pizza!\n"
                    "0 - Cancelar\n1 - Inteira / 2 - Meia a Meia")
        else:
            etapa = 5
            return "Deseja refrigerantes?\n0 - Cancelar\n1 - Sim\n2 - Não"

    # ---- ETAPA 5 (BEBIDAS)
    if etapa == 5:
        if msg == "1":
            etapa = 5.1
            return menu_refrigerantes()
        else:
            etapa = 7
            return menu_entrega()

    if etapa == 5.1:
        try:
            idx = int(msg) - 1
            bebida_temp["tipo"] = REFRIGERANTES[idx]
        except:
            return "Escolha uma opção válida."
        etapa = 5.2
        return "Quantidade?"

    if etapa == 5.2:
        if not msg.isdigit():
            return "Digite a quantidade numérica."
        bebida_temp["qtd"] = int(msg)
        pedido["bebidas"].append(bebida_temp.copy())
        bebida_temp.clear()
        etapa = 5.3
        return "Adicionar outro tipo?\n0 - Cancelar\n1 - Sim / 2 - Não"

    if etapa == 5.3:
        if msg == "1":
            etapa = 5.1
            return menu_refrigerantes()
        else:
            etapa = 7
            return menu_entrega()

    # ---- ETAPA 7 (ENTREGA / RETIRADA)
    if etapa == 7:
        if msg == "1":
            pedido["tipo_entrega"] = "Entrega"
            etapa = 7.1
            return "Informe o endereço:"
        elif msg == "2":
            pedido["tipo_entrega"] = "Retirada no local"
            pedido["endereco"] = "Cliente retirará no balcão"
            pedido["taxa_entrega"] = 0.0
            etapa = 8.5
            return _menu_formas_pagamento_sem_outras()
        else:
            return "Escolha 0, 1 ou 2."

    if etapa == 7.1:
        pedido["endereco"] = msg_raw.strip()
        etapa = 7.2
        return ("Informe distância:\n"
                "1 - Até 1km (4,00)\n2 - Até 1,5km (5,00)\n"
                "3 - Até 2km (6,00)\n4 - 2,5km ou mais (7,00)")

    if etapa == 7.2:
        taxas = {"1": 4.0, "2": 5.0, "3": 6.0, "4": 7.0}
        if msg not in taxas:
            return "Escolha 1 a 4."
        pedido["taxa_entrega"] = taxas[msg]
        etapa = 8.5
        return _menu_formas_pagamento_sem_outras()

    # ---- ETAPA 8.5 (PAGAMENTO)
    if etapa == 8.5:
        opcoes = {
            "1": "Em espécie (dinheiro)",
            "2": "Crédito",
            "3": "Débito",
            "4": "Pix na hora",
            "5": "Pix pelo sistema",
            "6": "Outras"
        }
        if msg not in opcoes:
            return "Escolha 0 ou 1 a 6."
        if msg != "6":
            # pagamento simples (1 a 5)
            pedido["forma_pagamento"] = opcoes[msg]
            pedido["pagamentos"] = []  # garantir vazio
            etapa = 9
            return resumo_pedido()
        else:
            # iniciar subfluxo de "Outras"
            # garantir que total esteja calculado no resumo
            # calculamos total agora (resumo_pedido atualiza pedido['total'])
            _ = resumo_pedido()  # atualiza pedido['total']
            pagamento_step = 1
            return ("Você deseja dividir em quantas formas?\n0 - Cancelar\n1 - Em 2 formas\n2 - Em 3 formas")

    # ---- ETAPA 9 (CONFIRMAR)
    if etapa == 9:
        if msg == "1":
            salvar_pedido()
            reset_conversacao()
            return "✅ Pedido confirmado e impresso! Obrigado!"
        else:
            reset_conversacao()
            return "❌ Pedido cancelado."

    return "Desculpe, não entendi."


# ---- Menus ----

def menu_pizzas(parte="inteira"):
    texto = f"Escolha o sabor da {parte} pizza:\n0 - Cancelar\n"
    for i, (s, v) in enumerate(PRECOS.items(), 1):
        texto += f"{i} - {s.capitalize()} - R$ {v:.2f}\n"
    return texto


def menu_bordas():
    texto = "Deseja adicionar borda?\n0 - Cancelar\n"
    for i, b in enumerate(BORDA_OPCOES, 1):
        texto += f"{i} - {b.title()} (+R$ {PRECO_BORDA:.2f})\n"
    texto += f"{len(BORDA_OPCOES)+1} - Sem borda"
    return texto


def menu_refrigerantes():
    texto = "Escolha o tipo de refrigerante:\n0 - Cancelar\n"
    for i, r in enumerate(REFRIGERANTES, 1):
        texto += f"{i} - {r}\n"
    return texto


def menu_entrega():
    return "O pedido será:\n0 - Cancelar\n1 - Entrega\n2 - Retirada no local"


# ---- RESUMO ----

def resumo_pedido() -> str:
    """
    Gera texto do resumo e também atualiza pedido['total'].
    Mostra pagamentos estruturados se existirem (pedido['pagamentos']),
    caso contrário exibe pedido['forma_pagamento'].
    """
    total = 0.0
    texto = "🧾 RESUMO DO PEDIDO:\n"
    for i, p in enumerate(pedido["pizzas"], 1):
        sabores = " / ".join(p["sabores"])
        texto += f"{i}. {sabores} - R$ {p['preco']:.2f}\n"
        if p.get("observacao"):
            texto += f"   Obs: {p['observacao']}\n"
        if p.get("borda") and p["borda"] != "Sem borda":
            texto += f"   Borda: {p['borda']} (+R$ {PRECO_BORDA:.2f})\n"
            total += PRECO_BORDA
        else:
            texto += "   Borda: Sem borda\n"
        total += p["preco"]

    if pedido["bebidas"]:
        texto += "\nBebidas:\n"
        for b in pedido["bebidas"]:
            texto += f"  - {b['qtd']}x {b['tipo']} (R$ {b['qtd']*PRECO_REFRI:.2f})\n"
            total += b['qtd'] * PRECO_REFRI
    else:
        texto += "\nBebidas: Nenhuma\n"

    texto += f"\nTaxa de entrega: R$ {pedido.get('taxa_entrega', 0.0):.2f}\n"
    total += pedido.get('taxa_entrega', 0.0)

    # Atualiza total no pedido
    pedido["total"] = round(total, 2)

    # Mostrar pagamento: se existe lista estruturada, mostrar ela; se não, mostrar forma_pagamento simples
    if pedido.get("pagamentos"):
        texto += "\nPagamento:\n"
        for pay in pedido["pagamentos"]:
            texto += f"  - R$ {pay['valor']:.2f} - {pay['forma']}\n"
    else:
        texto += f"\nPagamento: {pedido.get('forma_pagamento','-')}\n"

    texto += (f"\nTipo: {pedido.get('tipo_entrega','-')}\nEndereço: {pedido.get('endereco','-')}\n"
              f"\n💰 TOTAL: R$ {pedido['total']:.2f}\n\n"
              "Confirmar pedido? (1 - Sim / 2 - Não)")

    return texto


# ---- SALVAR / IMPRIMIR ----

def salvar_pedido():
    numero = datetime.now().strftime("%Y%m%d_%H%M%S")
    caminho = os.path.join(PASTA_PEDIDOS, f"pedido_{numero}.txt")
    with open(caminho, "w", encoding="utf-8") as f:
        f.write("=== COMPROVANTE DE PEDIDO ===\n")
        f.write(f"Data: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}\n\n")
        total = 0.0
        for p in pedido["pizzas"]:
            f.write(f"Pizza: {' / '.join(p['sabores'])} - R$ {p['preco']:.2f}\n")
            if p.get("borda") and p["borda"] != "Sem borda":
                f.write(f"Borda: {p['borda']} (+R$ {PRECO_BORDA:.2f})\n")
                total += PRECO_BORDA
            if p.get("observacao"):
                f.write(f"Obs: {p['observacao']}\n")
            total += p['preco']
            f.write("\n")

        if pedido["bebidas"]:
            f.write("Bebidas:\n")
            for b in pedido["bebidas"]:
                valor = b["qtd"] * PRECO_REFRI
                f.write(f"  - {b['qtd']}x {b['tipo']} (R$ {valor:.2f})\n")
                total += valor

        f.write(f"\nTaxa de entrega: R$ {pedido.get('taxa_entrega',0.0):.2f}\n")
        total += pedido.get('taxa_entrega',0.0)

        f.write(f"\nTipo: {pedido.get('tipo_entrega','-')}\nEndereço: {pedido.get('endereco','-')}\n")

        # Escrever formas de pagamento:
        if pedido.get('pagamentos'):
            f.write("\nPagamento(s):\n")
            for pay in pedido['pagamentos']:
                f.write(f"  - R$ {pay['valor']:.2f} - {pay['forma']}\n")
        else:
            f.write(f"\nPagamento: {pedido.get('forma_pagamento','-')}\n")

        f.write(f"\nTOTAL GERAL: R$ {total:.2f}\n")
        f.write("=============================\nObrigado pela preferência!\n")

    try:
        if os.name == "nt":
            os.startfile(caminho, "print")
    except Exception as e:
        append_chat(f"⚠ Erro ao imprimir: {e}")


# ---- CARDÁPIO ----

def mostrar_cardapio() -> str:
    texto = "📋 Cardápio de Pizzas:\n"
    for i, (s, v) in enumerate(PRECOS.items(), 1):
        texto += f"{i} - {s.capitalize()}: R$ {v:.2f}\n"
    texto += f"\nBordas (+R$ {PRECO_BORDA:.2f}):\n"
    for i, b in enumerate(BORDA_OPCOES, 1):
        texto += f"{i} - {b.title()}\n"
    texto += f"{len(BORDA_OPCOES)+1} - Sem borda\n"
    texto += "\nRefrigerantes:\n"
    for i, r in enumerate(REFRIGERANTES, 1):
        texto += f"{i} - {r}\n"
    texto += f"\nMáximo por pedido: {MAX_PIZZAS} pizzas."
    return texto


# ---- INTERFACE TK ----

janela = tk.Tk()
janela.title("Chatbot - Pizzaria Sabor da Massa")
janela.geometry("620x700")
janela.configure(bg="#f8f8f8")

chat = scrolledtext.ScrolledText(janela, wrap=tk.WORD, bg="white", font=("Segoe UI", 10))
chat.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)

entrada = tk.Entry(janela, font=("Segoe UI", 11))
entrada.pack(padx=10, pady=5, fill=tk.X)

tk.Button(janela, text="Enviar", bg="#d63333", fg="white",
          font=("Segoe UI", 10, "bold"), relief="flat",
          command=enviar_texto).pack(padx=10, pady=10, fill=tk.X)

entrada.bind("<Return>", lambda e: enviar_texto())

append_chat("Bot: 👋 Digite qualquer coisa para começar o atendimento.\n\n")

reset_conversacao()
janela.mainloop()
