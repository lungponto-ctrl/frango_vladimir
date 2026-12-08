# Frango Assado do Vladimir

Sistema web mobile-first desenvolvido em **Python + Flask + SQLite** para divulgação, encomendas via WhatsApp e controle de caixa aos domingos para o **Frango Assado do Vladimir** (`(31) 99785-2075`).

## Funcionalidades

* **Cardápio Mobile (`/`)**:
  * Exibição de produtos com fotos, preços e status de disponibilidade (*Disponível* / *Esgotado*).
  * Montagem de pedido com seleção de quantidade, retirada ou entrega, horário e forma de pagamento.
  * Registro automático da encomenda no sistema e abertura do WhatsApp com a mensagem formatada.
  * Limpeza automática dos campos e atualização do total após o envio, com aviso visual de pedido enviado.
* **Caixa, Encomendas e Financeiro (`/caixa`)**:
  * Protegido por PIN numérico rápido.
  * Visualização das encomendas recebidas pelo cardápio com opção de lançar direto no caixa.
  * Registro de vendas com cálculo automático de troco para pagamentos em dinheiro e atalhos de cédulas.
  * Resumo do dia (vendas por forma de pagamento, gastos, sobra do dia e dinheiro esperado na gaveta com fundo de troco inicial).
* **Gestão de Produtos (`/produtos`)**:
  * Adicionar novos produtos, alterar nomes, preços e descrições, enviar/trocar fotos e alternar entre *Disponível* e *Esgotado*.

## Como rodar localmente

```bash
python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py