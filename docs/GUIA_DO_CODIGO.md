# Guia do código — StockFlow API

## 1. Como tudo se conecta

Cliente (Swagger/HTTP) → rota FastAPI → validação Pydantic → autenticação → repositório → SQLite → resposta JSON.

A separação em camadas evita uma única função gigante. As rotas recebem pedidos, o repositório impõe regras de negócio e conversa com o banco, os modelos definem os contratos e a segurança verifica identidade. A injeção de dependências do FastAPI passa configurações e repositórios às rotas, facilitando testes.

## 2. app/config.py — configuração

- Settings é uma dataclass imutável (frozen=True), que reúne caminho do banco, segredo JWT e validade do token.
- __post_init__ valida um segredo com pelo menos 32 caracteres e duração positiva. Sem segredo, a aplicação não inicia.
- from_env é um método de classe: lê variáveis de ambiente, deixando os segredos fora do código. STOCK_DB é opcional; STOCK_SECRET é obrigatório. O arquivo .env.example é somente uma referência; o programa não carrega .env automaticamente.

## 3. app/database.py — persistência

O SQLite é um banco relacional que armazena dados em arquivo. O script SCHEMA contém três tabelas:

| Tabela | Finalidade | Chaves |
|---|---|---|
| users | Identidade e hash de senha | id PK, username UNIQUE |
| products | Cadastro e saldo | id PK, sku UNIQUE |
| movements | Registro de cada entrada e saída | id PK, product_id e user_id FK |

PK é chave primária; FK é chave estrangeira. Um produto e um usuário podem ter várias movimentações. CHECK impede saldo ou preço negativos e movimentações inválidas. O índice idx_movements_product facilita a busca do histórico.

- connection usa contextmanager: abre a conexão quando chamado em um bloco with, ativa as chaves estrangeiras, disponibiliza registros como sqlite3.Row, confirma transações se houver sucesso, faz rollback em erros e fecha a conexão no finally.
- initialize cria a pasta necessária e executa o esquema. IF NOT EXISTS evita recriar tabelas já existentes.
- Os parâmetros SQL com ? são enviados separadamente dos comandos para evitar interpolar dados diretamente na instrução SQL.

## 4. app/schemas.py — validação

Annotated acrescenta regras aos tipos. StringConstraints limita strings e normaliza SKU; Field impede inteiros negativos, valores excessivos ou conversões indevidas de números fracionários.

- InputModel: rejeita campos extras para detectar erros do cliente.
- ProductCreate: valida os dados de cadastro, com descrição e mínimo opcionais.
- ProductUpdate: herda as regras de ProductCreate para PUT; a quantidade não pode ser alterada diretamente.
- ProductRead: acrescenta id, quantidade e data para o resultado HTTP.
- MovementCreate: aceita somente IN e OUT, quantidade positiva e observação.
- MovementRead: acrescenta identificadores e data.
- Login: recebe usuário e senha.
- Token: padroniza a resposta com access_token e token_type.
- Summary: define os quatro indicadores de estoque.

O FastAPI usa esses modelos para gerar a documentação OpenAPI e retornar 422 quando o corpo não corresponde ao contrato. response_model também valida e organiza a saída.

## 5. app/security.py — segurança

- hash_password transforma senha em hash usando PBKDF2-HMAC-SHA256, salt aleatório de 16 bytes e 600.000 iterações. Guarda iterações, salt e hash, nunca a senha em texto puro.
- verify_password recupera as partes gravadas, recalcula o hash e compara com hmac.compare_digest. Um formato inválido resulta em False.
- issue_token gera um JWT assinado por HS256, com sub (id do usuário), iat (hora de emissão) e exp (expiração). O token expira por padrão em 30 minutos. JWT assinado não é criptografado; não inclui senha.
- unauthorized constrói uma exceção 401 e o cabeçalho WWW-Authenticate.
- get_settings recupera a configuração associada à instância FastAPI.
- current_user extrai o token do cabeçalho Authorization, confere assinatura, algoritmo e validade, converte sub em id e verifica a existência do usuário no banco. Retorna o id para as rotas.

HTTPBearer permite inserir o token no Swagger. O cadastro de usuários é local e administrativo, não uma rota aberta.

## 6. app/repository.py — banco e regras de negócio

NotFound e Conflict são exceções de domínio que não dependem do protocolo HTTP.

InventoryRepository encapsula operações no banco. __init__ guarda o caminho do arquivo. Cada método abre sua própria conexão usando o gerenciador de contexto.

- _product (staticmethod): consulta pelo id; retorna uma linha ou lança NotFound.
- create: INSERT com SKU, nome, descrição, preço e mínimo. O saldo começa em zero pela regra DEFAULT. Se SKU já existir, traduz o erro do SQLite para Conflict. Retorna o cadastro com id.
- get: chama _product e converte o registro em dict.
- list_products: SELECT com busca por nome/SKU. Se low_stock estiver ligado, só inclui saldo menor ou igual ao mínimo. LIMIT e OFFSET implementam paginação; ORDER BY id mantém a ordem estável.
- update: UPDATE de dados cadastrais, sem modificar o saldo. Se nenhuma linha for alterada ou o SKU duplicar, lança exceção de domínio correspondente.
- delete: DELETE pelo id. A FK impede exclusão de produto com histórico e a regra é traduzida para Conflict.
- move: inicia BEGIN IMMEDIATE antes de consultar o produto para serializar escritas concorrentes. Calcula delta positivo ou negativo. Se o saldo ficaria negativo ou acima do limite, rejeita a operação. Atualiza saldo e insere histórico na mesma transação; caso alguma instrução falhe, nenhuma das duas alterações permanece.
- history: confirma que o produto existe e lista movimentações do mais recente ao mais antigo, com paginação.
- summary: lê quantidade, mínimo e preço dos produtos. Soma quantidades, conta produtos abaixo/no mínimo e multiplica quantidade por preço em centavos. O Python realiza essas somas com inteiros sem limite de 64 bits para o total.

### Exemplo da regra de movimentação

Se há 10 unidades e uma saída pede 7, delta = -7 e o novo saldo é 3. Uma saída posterior de 4 produziria -1, então recebe 409 e não altera o banco.

## 7. app/routers/auth.py — login HTTP

APIRouter agrupa as rotas com prefixo /auth. login busca o usuário por nome, verifica o hash da senha e chama issue_token. Credenciais inválidas recebem 401. response_model=Token define o formato da resposta.

## 8. app/routers/products.py — endpoints

APIRouter exige current_user em todas as rotas. Depends implementa injeção de dependências. get_repository recebe configurações e instancia InventoryRepository. Repo, ProductId, Limit e Offset são aliases que reaproveitam tipos e validações.

| Função da rota | Método do repositório | Motivo |
|---|---|---|
| create_product | create | Cadastro (201) |
| list_products | list_products | Busca, filtro e paginação |
| get_product | get | Consulta por id |
| update_product | update | Atualização de dados |
| delete_product | delete | Exclusão (204, sem corpo) |
| create_movement | move | Registro (201) associado ao usuário autenticado |
| list_movements | history | Histórico paginado |
| inventory_summary | summary | Indicadores |

Os decorators @router.get, @router.post, @router.put e @router.delete relacionam funções a métodos HTTP. O FastAPI fornece as dependências e valida entradas antes de chamar cada função. A autenticação é reutilizada pela dependência da rota de movimentação para obter o id do usuário.

## 9. app/main.py — ponto de entrada

- create_app fabrica uma instância FastAPI e recebe Settings opcional, útil para testes. Sem argumento, usa variáveis de ambiente.
- lifespan inicializa o esquema durante a inicialização da API (e não a cada requisição). O yield marca o período de execução.
- include_router integra autenticação e estoque.
- not_found trata NotFound e gera HTTP 404 com mensagem JSON.
- conflict trata Conflict e gera HTTP 409.
- health é uma rota pública de verificação de disponibilidade.

Uvicorn executa create_app com --factory; --reload reinicia o servidor quando código muda durante desenvolvimento.

## 10. app/create_user.py — ferramenta de administração

main lê o nome do usuário com argparse, valida seu tamanho, solicita a senha e confirmação com getpass (entrada não exibida), obtém configurações e inicializa o banco. Grava o hash usando INSERT parametrizado e trata colisão de nome. O bloco if __name__ == "__main__" permite executar o módulo diretamente sem executar a função ao importar.

## 11. tests/test_api.py — testes

InventoryTests herda unittest.TestCase. setUpClass calcula uma senha de teste compartilhada. setUp cria um diretório temporário, uma aplicação com chave específica e um usuário de teste, autentica e prepara dados, antes de cada teste. addCleanup e enterContext encerram recursos ao final. create e movement são helpers que evitam repetição de chamadas.

| Teste | O que verifica |
|---|---|
| test_health | Disponibilidade |
| test_login_invalid | Rejeição de senha incorreta |
| test_requires_authentication | Rejeição de acesso sem token ou token malformado |
| test_expired_token | Rejeição de token expirado |
| test_password_hash | Hash e verificação de senha |
| test_crud | Criação, consulta, edição e exclusão |
| test_duplicate_and_invalid_input | SKU duplicado, preço negativo, saldo direto |
| test_movements_and_history | Entradas, saídas, saldo insuficiente, histórico e exclusão protegida |
| test_filters_pagination_and_summary | Busca, filtro, paginação e somas |
| test_openapi | Geração do contrato de API |

## 12. Arquivos de apoio

- __init__.py: marca diretórios como pacotes Python.
- requirements.txt: dependências de execução com versões fixadas.
- requirements-dev.txt: dependências de execução e cliente HTTP para testes.
- .gitignore: impede versionar cache, ambientes, .env e banco local.
- .env.example: exemplo de nomes de variáveis, sem credenciais reais.
- .github/workflows/tests.yml: define testes automáticos do GitHub Actions. O checkout baixa o código, setup-python prepara Python 3.12, pip instala bibliotecas e unittest roda os testes.
- README.md: apresentação do projeto, instruções e contrato resumido dos endpoints.

## 13. Como explicar em uma entrevista

Pratique a descrição: "StockFlow API é uma aplicação backend REST em Python. Utiliza FastAPI para endpoints, Pydantic para validação, SQLite relacional e JWT para autenticação. O controle de estoque é transacional: entradas e saídas atualizam saldo e histórico juntos, e o sistema impede saldo negativo. O projeto possui separação de responsabilidades e testes automatizados."

Saiba demonstrar a diferença entre PUT (substituição de cadastro) e uma movimentação, e por que os valores monetários são armazenados em centavos. Execute os testes e experimente alterar um requisito antes de apresentar o projeto como parte do seu portfólio. Seja transparente sobre a assistência de IA no desenvolvimento.
