import os
import uuid
from datetime import date, datetime
from functools import wraps
from flask import (
    Flask, render_template, request, redirect, url_for,
    session, flash, jsonify
)
from flask_sqlalchemy import SQLAlchemy
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "vladimir-frango-2026")
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///frango.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["UPLOAD_FOLDER"] = os.path.join("static", "uploads")
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
os.makedirs("instance", exist_ok=True)

db = SQLAlchemy(app)

PIN_ACESSO = os.environ.get("PIN_VLADIMIR", "1234")
WHATSAPP_LOJA = "5531997852075"
EXTENSOES_PERMITIDAS = {"png", "jpg", "jpeg", "webp"}


# ==================== MODELOS ====================

class Produto(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    descricao = db.Column(db.String(200), default="")
    preco = db.Column(db.Float, nullable=False)
    foto = db.Column(db.String(255), default="")
    disponivel = db.Column(db.Boolean, default=True)
    ordem = db.Column(db.Integer, default=0)


class Encomenda(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    data_hora = db.Column(db.DateTime, default=datetime.now)
    data_dia = db.Column(db.Date, default=date.today)
    cliente = db.Column(db.String(100), nullable=False)
    modalidade = db.Column(db.String(40), default="Retirar no local")
    endereco = db.Column(db.String(200), default="")
    horario = db.Column(db.String(40), default="")
    forma_pagamento = db.Column(db.String(30), default="Pix")
    observacao = db.Column(db.String(200), default="")
    resumo_itens = db.Column(db.String(350), nullable=False)
    total = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default="Pendente")  # Pendente, Lancada, Cancelada


class CaixaDia(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    data = db.Column(db.Date, unique=True, nullable=False, default=date.today)
    troco_inicial = db.Column(db.Float, default=0.0)


class Venda(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    data_hora = db.Column(db.DateTime, default=datetime.now)
    data_dia = db.Column(db.Date, default=date.today)
    cliente = db.Column(db.String(100), default="Balcão")
    resumo_itens = db.Column(db.String(350), nullable=False)
    total = db.Column(db.Float, nullable=False)
    forma_pagamento = db.Column(db.String(20), nullable=False)
    valor_recebido = db.Column(db.Float, default=0.0)
    troco = db.Column(db.Float, default=0.0)


class Gasto(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    data_hora = db.Column(db.DateTime, default=datetime.now)
    data_dia = db.Column(db.Date, default=date.today)
    descricao = db.Column(db.String(120), nullable=False)
    valor = db.Column(db.Float, nullable=False)
    saiu_da_gaveta = db.Column(db.Boolean, default=True)


# ==================== AUXILIARES ====================

def arquivo_valido(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in EXTENSOES_PERMITIDAS


def salvar_foto(file_storage):
    if not file_storage or file_storage.filename == "":
        return None
    if not arquivo_valido(file_storage.filename):
        return None
    ext = file_storage.filename.rsplit(".", 1)[1].lower()
    nome_unico = f"{uuid.uuid4().hex}.{ext}"
    caminho = os.path.join(app.config["UPLOAD_FOLDER"], secure_filename(nome_unico))
    file_storage.save(caminho)
    return f"uploads/{nome_unico}"


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("vladimir_logado"):
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def obter_ou_criar_caixa_hoje():
    hoje = date.today()
    caixa = CaixaDia.query.filter_by(data=hoje).first()
    if not caixa:
        caixa = CaixaDia(data=hoje, troco_inicial=0.0)
        db.session.add(caixa)
        db.session.commit()
    return caixa


def seed_produtos_iniciais():
    if Produto.query.count() == 0:
        iniciais = [
            Produto(nome="Frango Assado", descricao="Assado na máquina de frango, tempero especial da casa", preco=50.00, ordem=1),
            Produto(nome="Joelho Assado", descricao="Assado na máquina de frango, suculento e douradinho", preco=60.00, ordem=2),
            Produto(nome="Pernil Recheado", descricao="Assado na máquina de frango, super macio e recheado", preco=80.00, ordem=3),
        ]
        db.session.add_all(iniciais)
        db.session.commit()
    else:
        # Atualiza qualquer descrição antiga que ainda mencione "na brasa"
        for p in Produto.query.all():
            if p.descricao and "na brasa" in p.descricao.lower():
                p.descricao = p.descricao.replace("na brasa", "na máquina de frango").replace("Na brasa", "Na máquina de frango")
        db.session.commit()


with app.app_context():
    db.create_all()
    seed_produtos_iniciais()


# ==================== ROTAS PÚBLICAS (CLIENTE) ====================

@app.route("/")
def cardapio():
    produtos = Produto.query.order_by(Produto.ordem.asc(), Produto.id.asc()).all()
    return render_template("cardapio.html", produtos=produtos, whatsapp=WHATSAPP_LOJA)


@app.route("/api/encomenda", methods=["POST"])
def criar_encomenda():
    dados = request.get_json(silent=True) or {}
    cliente = (dados.get("cliente") or "").strip() or "Cliente"
    modalidade = (dados.get("modalidade") or "Retirar no local").strip()
    endereco = (dados.get("endereco") or "").strip()
    horario = (dados.get("horario") or "").strip()
    forma_pagamento = (dados.get("forma_pagamento") or "Pix").strip()
    observacao = (dados.get("observacao") or "").strip()
    resumo_itens = (dados.get("resumo_itens") or "").strip()
    total = float(dados.get("total") or 0)

    if not resumo_itens or total <= 0:
        return jsonify({"ok": False, "erro": "Pedido inválido"}), 400

    enc = Encomenda(
        cliente=cliente,
        modalidade=modalidade,
        endereco=endereco,
        horario=horario,
        forma_pagamento=forma_pagamento,
        observacao=observacao,
        resumo_itens=resumo_itens,
        total=total,
        status="Pendente",
    )
    db.session.add(enc)
    db.session.commit()
    return jsonify({"ok": True, "id": enc.id})


# ==================== AUTENTICAÇÃO PIN ====================

@app.route("/entrar", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        pin = request.form.get("pin", "").strip()
        if pin == PIN_ACESSO:
            session["vladimir_logado"] = True
            return redirect(url_for("caixa"))
        flash("PIN incorreto. Tente novamente.", "danger")
    return render_template("login.html")


@app.route("/sair")
def logout():
    session.pop("vladimir_logado", None)
    return redirect(url_for("cardapio"))


# ==================== CAIXA & ENCOMENDAS (VLADIMIR) ====================

@app.route("/caixa")
@login_required
def caixa():
    hoje = date.today()
    caixa_hoje = obter_ou_criar_caixa_hoje()
    produtos = Produto.query.filter_by(disponivel=True).order_by(Produto.ordem.asc(), Produto.id.asc()).all()
    encomendas = Encomenda.query.filter(Encomenda.status != "Cancelada").order_by(Encomenda.id.desc()).all()
    vendas = Venda.query.filter_by(data_dia=hoje).order_by(Venda.id.desc()).all()
    gastos = Gasto.query.filter_by(data_dia=hoje).order_by(Gasto.id.desc()).all()

    total_vendas = sum(v.total for v in vendas)
    total_pix = sum(v.total for v in vendas if v.forma_pagamento == "Pix")
    total_dinheiro = sum(v.total for v in vendas if v.forma_pagamento == "Dinheiro")
    total_cartao = sum(v.total for v in vendas if v.forma_pagamento == "Cartao")

    total_gastos = sum(g.valor for g in gastos)
    gastos_gaveta = sum(g.valor for g in gastos if g.saiu_da_gaveta)

    lucro_dia = total_vendas - total_gastos
    dinheiro_gaveta = caixa_hoje.troco_inicial + total_dinheiro - gastos_gaveta

    return render_template(
        "caixa.html",
        caixa_hoje=caixa_hoje,
        produtos=produtos,
        encomendas=encomendas,
        vendas=vendas,
        gastos=gastos,
        total_vendas=total_vendas,
        total_pix=total_pix,
        total_dinheiro=total_dinheiro,
        total_cartao=total_cartao,
        total_gastos=total_gastos,
        lucro_dia=lucro_dia,
        dinheiro_gaveta=dinheiro_gaveta,
    )


@app.route("/caixa/encomenda/<int:enc_id>/lancar", methods=["POST"])
@login_required
def lancar_encomenda_no_caixa(enc_id):
    enc = Encomenda.query.get_or_404(enc_id)
    forma = request.form.get("forma_pagamento") or ("Cartao" if "Cart" in enc.forma_pagamento else enc.forma_pagamento)
    if forma not in ("Pix", "Dinheiro", "Cartao"):
        forma = "Pix"

    venda = Venda(
        cliente=f"Encomenda: {enc.cliente}",
        resumo_itens=enc.resumo_itens,
        total=enc.total,
        forma_pagamento=forma,
        valor_recebido=enc.total,
        troco=0.0,
    )
    enc.status = "Lancada"
    db.session.add(venda)
    db.session.commit()
    flash(f"Pedido de {enc.cliente} lançado no caixa ({forma})!", "success")
    return redirect(url_for("caixa"))


@app.route("/caixa/encomenda/<int:enc_id>/cancelar", methods=["POST"])
@login_required
def cancelar_encomenda(enc_id):
    enc = Encomenda.query.get_or_404(enc_id)
    enc.status = "Cancelada"
    db.session.commit()
    flash("Encomenda removida da lista.", "info")
    return redirect(url_for("caixa"))


@app.route("/caixa/troco-inicial", methods=["POST"])
@login_required
def salvar_troco_inicial():
    caixa_hoje = obter_ou_criar_caixa_hoje()
    valor = float(request.form.get("troco_inicial", "0").replace(",", ".") or 0)
    caixa_hoje.troco_inicial = max(0.0, valor)
    db.session.commit()
    flash("Fundo de troco atualizado!", "success")
    return redirect(url_for("caixa"))


@app.route("/caixa/vender", methods=["POST"])
@login_required
def registrar_venda():
    resumo_itens = request.form.get("resumo_itens", "").strip()
    cliente = request.form.get("cliente", "").strip() or "Balcão"
    total = float(request.form.get("total", "0").replace(",", ".") or 0)
    forma_pagamento = request.form.get("forma_pagamento", "Pix")
    valor_recebido = float(request.form.get("valor_recebido", "0").replace(",", ".") or 0)

    if total <= 0 or not resumo_itens:
        flash("Selecione pelo menos um item antes de finalizar.", "warning")
        return redirect(url_for("caixa"))

    troco = 0.0
    if forma_pagamento == "Dinheiro":
        if valor_recebido < total:
            flash("Valor recebido é menor que o total da venda!", "danger")
            return redirect(url_for("caixa"))
        troco = round(valor_recebido - total, 2)
    else:
        valor_recebido = total

    venda = Venda(
        cliente=cliente,
        resumo_itens=resumo_itens,
        total=total,
        forma_pagamento=forma_pagamento,
        valor_recebido=valor_recebido,
        troco=troco,
    )
    db.session.add(venda)
    db.session.commit()

    if troco > 0:
        flash(f"Venda registrada! TROCO A DEVOLVER: R$ {troco:,.2f}".replace(".", ","), "success")
    else:
        flash("Venda registrada com sucesso!", "success")
    return redirect(url_for("caixa"))


@app.route("/caixa/venda/<int:venda_id>/excluir", methods=["POST"])
@login_required
def excluir_venda(venda_id):
    venda = Venda.query.get_or_404(venda_id)
    db.session.delete(venda)
    db.session.commit()
    flash("Venda removida.", "info")
    return redirect(url_for("caixa"))


@app.route("/caixa/gasto", methods=["POST"])
@login_required
def registrar_gasto():
    descricao = request.form.get("descricao", "").strip()
    valor = float(request.form.get("valor", "0").replace(",", ".") or 0)
    saiu_da_gaveta = request.form.get("saiu_da_gaveta") == "1"

    if not descricao or valor <= 0:
        flash("Informe a descrição e o valor do gasto.", "warning")
        return redirect(url_for("caixa"))

    gasto = Gasto(descricao=descricao, valor=valor, saiu_da_gaveta=saiu_da_gaveta)
    db.session.add(gasto)
    db.session.commit()
    flash("Gasto registrado!", "success")
    return redirect(url_for("caixa"))


# ==================== GERENCIAR PRODUTOS ====================

@app.route("/produtos")
@login_required
def gerenciar_produtos():
    produtos = Produto.query.order_by(Produto.ordem.asc(), Produto.id.asc()).all()
    return render_template("produtos.html", produtos=produtos)


@app.route("/produtos/novo", methods=["POST"])
@login_required
def novo_produto():
    nome = request.form.get("nome", "").strip()
    descricao = request.form.get("descricao", "").strip()
    preco = float(request.form.get("preco", "0").replace(",", ".") or 0)
    foto_path = salvar_foto(request.files.get("foto"))

    if not nome or preco <= 0:
        flash("Preencha o nome e o preço do produto.", "warning")
        return redirect(url_for("gerenciar_produtos"))

    prod = Produto(
        nome=nome,
        descricao=descricao,
        preco=preco,
        foto=foto_path or "",
        disponivel=True,
        ordem=Produto.query.count() + 1,
    )
    db.session.add(prod)
    db.session.commit()
    flash(f"{nome} adicionado ao cardápio!", "success")
    return redirect(url_for("gerenciar_produtos"))


@app.route("/produtos/<int:prod_id>/editar", methods=["POST"])
@login_required
def editar_produto(prod_id):
    prod = Produto.query.get_or_404(prod_id)
    prod.nome = request.form.get("nome", prod.nome).strip()
    prod.descricao = request.form.get("descricao", "").strip()
    prod.preco = float(request.form.get("preco", prod.preco).replace(",", ".") or prod.preco)

    nova_foto = salvar_foto(request.files.get("foto"))
    if nova_foto:
        prod.foto = nova_foto

    db.session.commit()
    flash(f"{prod.nome} atualizado!", "success")
    return redirect(url_for("gerenciar_produtos"))


@app.route("/produtos/<int:prod_id>/alternar", methods=["POST"])
@login_required
def alternar_disponibilidade(prod_id):
    prod = Produto.query.get_or_404(prod_id)
    prod.disponivel = not prod.disponivel
    db.session.commit()
    status = "Disponível" if prod.disponivel else "Esgotado"
    flash(f"{prod.nome} marcado como {status}.", "info")
    return redirect(url_for("gerenciar_produtos"))


@app.route("/produtos/<int:prod_id>/excluir", methods=["POST"])
@login_required
def excluir_produto(prod_id):
    prod = Produto.query.get_or_404(prod_id)
    db.session.delete(prod)
    db.session.commit()
    flash("Produto removido.", "info")
    return redirect(url_for("gerenciar_produtos"))


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)