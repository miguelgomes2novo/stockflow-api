# StockFlow API

API REST de gerenciamento de estoque, desenvolvida em Python para demonstrar desenvolvimento backend, banco de dados relacional, autenticação e testes automatizados.

## Funcionalidades

- Cadastro, consulta, edição e exclusão de produtos (CRUD).
- Busca por SKU ou nome, paginação e filtro de estoque baixo.
- Entradas e saídas com validação de saldo e histórico de movimentações.
- Resumo de quantidades e valor total do estoque.
- Autenticação via JWT e senhas protegidas com PBKDF2.
- Documentação interativa gerada pelo FastAPI.
- Testes automatizados com banco SQLite temporário.

## Tecnologias

Python 3.12, FastAPI, SQLite (biblioteca padrão), Pydantic, PyJWT, Uvicorn, unittest, GitHub Actions.

## Executar localmente

Clone o repositório ou extraia o ZIP. Abra o terminal na pasta do projeto.

```bash
python -m venv .venv
```

Ative o ambiente virtual:

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
```

```bash
# Linux/macOS
source .venv/bin/activate
```

Instale as dependências:

```bash
python -m pip install -r requirements.txt
```

Gere uma chave aleatória (não compartilhe nem publique o resultado):

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Defina a chave no mesmo terminal (substitua CHAVE_GERADA pela saída anterior):

```powershell
$env:STOCK_SECRET = "CHAVE_GERADA"
```

```bash
# Linux/macOS
export STOCK_SECRET="CHAVE_GERADA"
```

Crie um usuário; a senha será solicitada sem aparecer no terminal:

```bash
python -m app.create_user admin
```

Inicie a API:

```bash
python -m uvicorn app.main:create_app --factory --reload
```

Abra [Swagger UI](http://127.0.0.1:8000/docs) para testar ou [ReDoc](http://127.0.0.1:8000/redoc) para consultar os contratos. O banco stock.db é criado automaticamente.

## Usando a API no Swagger

1. Execute POST /auth/token com o usuário cadastrado e sua senha.
2. Copie o valor de access_token (sem aspas).
3. Clique em Authorize e cole o token (sem adicionar manualmente o prefixo Bearer).
4. Execute POST /products com o JSON abaixo.
5. Use o id retornado para registrar uma entrada pelo endpoint POST /products/{product_id}/movements.
6. Consulte GET /inventory/summary.

Cadastro:

```json
{
  "sku": "TEC-001",
  "name": "Teclado USB",
  "description": "Teclado para estação de trabalho",
  "price_cents": 8990,
  "minimum_quantity": 5
}
```

Movimentação:

```json
{
  "kind": "IN",
  "quantity": 20,
  "note": "Compra de reposição"
}
```

O preço é guardado em centavos: 8990 = R$ 89,90. O saldo começa em zero e só muda por movimentações. IN significa entrada; OUT significa saída.

## Endpoints

| Método | Rota | Operação |
|---|---|---|
| GET | /health | Verifica se a API responde |
| POST | /auth/token | Emite token JWT |
| POST | /products | Cadastra produto |
| GET | /products | Lista produtos (search, low_stock, limit, offset) |
| GET | /products/{product_id} | Consulta produto |
| PUT | /products/{product_id} | Substitui dados cadastrais |
| DELETE | /products/{product_id} | Exclui produto sem histórico |
| POST | /products/{product_id}/movements | Registra entrada ou saída |
| GET | /products/{product_id}/movements | Consulta histórico paginado |
| GET | /inventory/summary | Retorna indicadores |

As duas primeiras rotas são públicas; as demais exigem autenticação. Respostas previsíveis: 201 (criado), 204 (excluído), 401 (não autorizado), 404 (não encontrado), 409 (conflito), 422 (dados inválidos).

## Estrutura

```text
estoque-api/
├── app/
│   ├── routers/
│   │   ├── auth.py
│   │   └── products.py
│   ├── config.py
│   ├── create_user.py
│   ├── database.py
│   ├── main.py
│   ├── repository.py
│   ├── schemas.py
│   └── security.py
├── tests/test_api.py
├── docs/GUIA_DO_CODIGO.md
├── .github/workflows/tests.yml
├── .env.example
├── .gitignore
├── requirements.txt
├── requirements-dev.txt
└── README.md
```

Leia [o guia detalhado do código](docs/GUIA_DO_CODIGO.md) para entender a arquitetura, SQL, autenticação, regras de negócio e testes.

## Testes

```bash
python -m pip install -r requirements-dev.txt
python -m unittest discover -v
```

Cada teste usa um banco temporário, evitando alterações no estoque real. O workflow do GitHub Actions executa os testes em pushes e pull requests quando o Actions está habilitado.

## Escopo e melhorias planejadas

Projeto educacional para execução local, sem frontend separado. Todos os usuários têm as mesmas permissões. Para produção seriam necessários HTTPS, limitação de tentativas de login, gestão de usuários e permissões, logs, migrações, backups, observabilidade e revisão de segurança. A busca usa os curingas LIKE do SQLite (% e _) e os timestamps são registrados em UTC. A documentação interativa é pública no servidor local.
