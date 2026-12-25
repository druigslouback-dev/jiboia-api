# IG Auto Poster

O **IG Auto Poster** é um serviço em Python que publica automaticamente uma imagem no Instagram a partir de uma fila organizada no Google Drive.

A aplicação possui duas formas de execução:

- **execução direta por linha de comando**, usada pelo GitHub Actions;
- **API HTTP com FastAPI**, que permite disparar manualmente a publicação ou integrá-la a um cron externo.

O projeto foi criado para selecionar uma imagem por vez, publicar a imagem no Instagram usando a Graph API da Meta e, depois de uma publicação bem-sucedida, mover o arquivo para uma pasta de publicados.

## Índice

- [Como funciona](#como-funciona)
- [Estrutura do projeto](#estrutura-do-projeto)
- [Fluxo completo de execução](#fluxo-completo-de-execu%C3%A7%C3%A3o)
- [Detalhamento dos módulos](#detalhamento-dos-m%C3%B3dulos)
- [API FastAPI](#api-fastapi)
- [Automação com GitHub Actions](#automa%C3%A7%C3%A3o-com-github-actions)
- [Variáveis de ambiente](#vari%C3%A1veis-de-ambiente)
- [Google ](#google-drive)Drive
- [Instagram e Meta](#instagram-e-meta)
- [Instalação local](#instala%C3%A7%C3%A3o-local)
- [Execução local](#execu%C3%A7%C3%A3o-local)
- [Deploy da API](#deploy-da-api)
- [Dependências](#depend%C3%AAncias)
- [Respostas esperadas](#respostas-esperadas)
- [Segurança](#seguran%C3%A7a)
- [Erros e falhas](#erros-e-falhas)
- [Limitações conhecidas](#limita%C3%A7%C3%B5es-conhecidas)
- [Boas melhorias futuras](#boas-melhorias-futuras)

---

## Como funciona

O fluxo principal é:

 1. O aplicativo obtém os IDs das duas pastas do Google Drive e as credenciais da conta de serviço.
 2. Conecta à API do Google Drive.
 3. Consulta a pasta de fila.
 4. Localiza o arquivo JPEG ou PNG criado há mais tempo.
 5. Gera uma legenda a partir do nome do arquivo.
 6. Monta uma URL pública de download do Google Drive.
 7. Envia essa URL e a legenda para a Graph API da Meta.
 8. Cria um container de mídia no Instagram.
 9. Aguarda cinco segundos para a Meta processar a imagem.
10. Solicita a publicação do container.
11. Move o arquivo da pasta de fila para a pasta de publicados.
12. Retorna o nome do arquivo e o ID da mídia criada no Instagram.

Se a pasta estiver vazia, o programa retorna um estado de fila vazia e não faz nenhuma chamada ao Instagram.

---

## Estrutura do projeto

```text
ig-auto-poster/
├── .github/
│   └── workflows/
│       └── post_daily.yaml
├── api/
│   └── index.py
├── src/
│   ├── __init__.py
│   └── poster.py
├── .env.example
├── .gitignore
├── README.md
├── requirements.txt
└── touch.txt
```

### `.github/workflows/post_daily.yaml`

Contém o workflow de agendamento do GitHub Actions.

Ele:

- baixa o repositório;
- configura Python 3.12;
- instala as dependências;
- fornece as variáveis de ambiente por meio de GitHub Secrets;
- executa `python src/poster.py`.

### `api/index.py`

Contém a aplicação FastAPI:

- endpoint `GET /` para verificar se o serviço está ativo;
- endpoint `POST /api/publish`;
- endpoint `GET /api/publish`.

A API aceita os dois métodos para facilitar integrações com plataformas de cron, chamadas manuais e webhooks.

### `src/poster.py`

Contém toda a lógica principal do aplicativo:

- autenticação no Google Drive;
- consulta da fila;
- criação da legenda;
- publicação no Instagram;
- movimentação do arquivo no Drive;
- orquestração completa da operação.

### `src/__init__.py`

Arquivo vazio que permite tratar `src` como um pacote Python.

### `requirements.txt`

Lista as bibliotecas Python necessárias e fixa suas versões.

### `.env.example`

É um modelo das variáveis de ambiente usadas pelo projeto.

As variáveis de Instagram e proteção da API devem ser incluídas neste arquivo em uma futura atualização.

### `.gitignore`

Impede o versionamento local de:

- `.env`;
- `.venv`.

### `touch.txt`

Arquivo auxiliar que registra comandos usados durante a preparação do ambiente local.

Ele não é utilizado pela aplicação e pode ser removido ou transformado em documentação de histórico de instalação.

---

## Fluxo completo de execução

```text
GitHub Actions ou chamada da API
                │
                ▼
       ler variáveis de ambiente
                │
                ▼
      autenticar no Google Drive
                │
                ▼
      consultar pasta da fila
                │
       ┌────────┴────────┐
       │                 │
  fila vazia         imagem encontrada
       │                 │
       ▼                 ▼
 retornar empty   gerar legenda
                           │
                           ▼
                  chamar a Meta API
                           │
                           ▼
                 criar container de mídia
                           │
                           ▼
                 aguardar processamento
                           │
                           ▼
                   publicar container
                           │
                           ▼
               mover arquivo no Drive
                           │
                           ▼
                  retornar publicado
```

A publicação ocorre uma imagem por vez. O algoritmo não seleciona todas as imagens da pasta simultaneamente.

---

## Detalhamento dos módulos

## Modelo `PublishPayload`

O Pydantic usa `PublishPayload` para validar os dados enviados à função de publicação.

Campos:

| Campo | Tipo | Validação |
| --- | --- | --- |
| `ig_user_id` | `str` | mínimo de três caracteres |
| `image_url` | `HttpUrl` | deve ser uma URL HTTP válida |
| `caption` | `str` | máximo de 2200 caracteres |
| `access_token` | `str` | mínimo de dez caracteres |

Essa validação impede que o aplicativo faça requisições para a Meta com dados básicos incorretos.

## Autenticação no Google Drive

`get_drive_service(sa_json_str)` recebe o JSON completo da conta de serviço.

O JSON é convertido de texto para objeto Python com:

```python
json.loads(sa_json_str)
```

Depois, o projeto:

- solicita o escopo `https://www.googleapis.com/auth/drive`;
- cria as credenciais da conta de serviço;
- constrói o cliente da API `drive/v3`.

O escopo solicitado concede acesso amplo ao Google Drive para essa conta.

Na prática, a conta de serviço precisa ter acesso às pastas de fila e de publicados. Compartilhar as pastas apenas com o usuário pessoal não é suficiente; elas devem ser compartilhadas com o e-mail da conta de serviço.

## Seleção da imagem mais antiga

`pick_oldest_image(service, queue_folder_id)` executa uma consulta no Google Drive.

A consulta busca:

```text
'ID_DA_PASTA' in parents
```

Também exige:

- `trashed = false`;
- arquivo JPEG ou PNG;
- ordenação pela data de criação em ordem crescente;
- somente o primeiro resultado.

O código equivalente à seleção é:

```text
orderBy = createdTime asc
pageSize = 1
```

O campo `createdTime` é usado como critério de antiguidade.

Somente arquivos diretamente dentro da pasta são considerados. Arquivos encontrados dentro de subpastas não são tratados pela consulta atual.

`pick_oldest_image()` retorna:

- um dicionário com `id`, `name` e `mimeType`;
- `None` quando a fila não possui imagens.

## Geração da legenda

`build_caption(filename)` gera a legenda usando o nome do arquivo.

Exemplo:

```text
pedido_especial.jpg
```

Primeiro, a função:

- remove a extensão `.jpg`;
- substitui `_` por espaços;
- remove espaços nas extremidades.

Depois, acrescenta:

```text

#detalhes #processo
```

Portanto, a legenda final é:

```text
pedido especial

#detalhes #processo
```

A geração é totalmente baseada no nome do arquivo. Não há leitura de metadados do arquivo nem arquivo de legendas separado.

## Criação da URL da imagem

Para o arquivo selecionado, o programa monta:

```text
https://drive.google.com/uc?export=download&id=ID_DO_ARQUIVO
```

Esse link é enviado à Meta como `image_url`.

A URL precisa ser acessível pelo servidor da Meta. Uma pasta privada compartilhada apenas com a conta de serviço pode não ser suficiente para que a Meta consiga baixar o arquivo diretamente.

## Publicação no Instagram

`publish_to_instagram(payload)` usa a versão `v21.0` da Graph API da Meta.

### Criação do container

A primeira chamada é:

```text
POST https://graph.facebook.com/v21.0/{ig_user_id}/media
```

Os dados enviados são:

- `image_url`;
- `caption`;
- `access_token`.

Se a chamada falhar, `raise_for_status()` gera uma exceção antes da publicação.

Quando bem-sucedida, a resposta deve conter:

```json
{
  "id": "ID_DO_CONTAINER"
}
```

Esse ID é chamado de `creation_id`.

### Tempo de processamento

Após criar o container, o programa aguarda cinco segundos:

```python
time.sleep(5)
```

Esse intervalo tenta dar tempo para a Meta processar a URL da imagem antes da segunda chamada.

### Publicação do container

A segunda chamada é:

```text
POST https://graph.facebook.com/v21.0/{ig_user_id}/media_publish
```

Ela envia:

- `creation_id`;
- `access_token`.

Se bem-sucedida, a resposta deve conter o ID da mídia publicada no Instagram.

Cada requisição HTTP possui timeout de 30 segundos.

## Movimentação no Google Drive

`move_file(service, file_id, from_folder_id, to_folder_id)` usa a API de atualização de arquivo do Google Drive.

A atualização adiciona:

- `to_folder_id` como novo pai;

e remove:

- `from_folder_id` como pai antigo.

O mesmo arquivo passa a pertencer à pasta de publicados.

## Orquestração principal

`run_poster()` realiza toda a operação.

Ela lê seis possíveis fontes de dados:

- `DRIVE_QUEUE_FOLDER_ID`;
- `DRIVE_POSTED_FOLDER_ID`;
- `GOOGLE_SERVICE_ACCOUNT_JSON`;
- `IG_USER_ID`;
- `IG_ACCESS_TOKEN`;
- a variável opcional `CRON_SECRET`, usada pela API.

Se a fila estiver vazia, retorna:

```json
{
  "status": "empty",
  "message": "Fila vazia. Nada para postar hoje."
}
```

Se a fila possuir uma imagem, executa:

1. geração da legenda;
2. validação do payload;
3. publicação no Instagram;
4. movimentação no Drive;
5. retorno do resultado.

O resultado da publicação contém:

```json
{
  "status": "published",
  "file": "nome da imagem",
  "ig_media_id": "ID da mídia"
}
```

## Execução como script

O arquivo possui:

```python
if __name__ == "__main__":
    main()
```

Isso permite iniciar o código diretamente:

```powershell
python src/poster.py
```

Nesse modo, `main()` chama `run_poster()` e imprime o resultado no terminal.

O valor não é retornado como JSON pelo processo. Ele é convertido em texto pelo `print()`.

---

## API FastAPI

A API é criada em `api/index.py`:

```python
app = FastAPI(title="IG Auto Poster API")
```

Ela torna disponíveis a documentação Swagger e os endpoints HTTP.

## Endpoint de saúde

### `GET /`

Exemplo de resposta:

```json
{
  "ok": true,
  "service": "ig-auto-poster"
}
```

Esse endpoint verifica apenas se a aplicação FastAPI está respondendo. Ele não testa o Google Drive nem o Instagram.

## Endpoint de publicação

Os dois métodos abaixo executam `run_poster()`:

```text
GET /api/publish
POST /api/publish
```

São aceitos dois métodos para compatibilidade com plataformas de cron, que normalmente usam `GET`, e integrações que costumam usar `POST`.

Uma chamada pode retornar uma fila vazia:

```json
{
  "status": "empty",
  "message": "Fila vazia. Nada para postar hoje."
}
```

ou uma publicação concluída:

```json
{
  "status": "published",
  "file": "imagem.jpg",
  "ig_media_id": "123456789"
}
```

## Proteção do endpoint

A API lê o header HTTP:

```text
Authorization: Bearer <CRON_SECRET>
```

O valor do header é comparado com a variável `CRON_SECRET`.

Se houver diferença ou o header estiver ausente, o endpoint retorna HTTP 401:

```json
{
  "detail": "Unauthorized"
}
```

Se `CRON_SECRET` não estiver configurada, a proteção é desativada.

Nesse caso, qualquer pessoa que puder acessar a URL da API poderá tentar executar uma publicação.

## Erros da API

Falhas internas são capturadas com uma exceção ampla.

O conteúdo da exceção é usado como:

```json
{
  "detail": "mensagem da exceção"
}
```

e devolvido com HTTP 500.

Esse comportamento facilita o diagnóstico, mas pode revelar detalhes internos em ambientes públicos.

---

## Automação com GitHub Actions

O workflow está em `.github/workflows/post_daily.yaml`.

```yaml
on:
  schedule:
    - cron: "0 12 * * *"
  workflow_dispatch:
```

O workflow pode ser iniciado:

- automaticamente pelo agendamento;
- manualmente por meio da opção **Run workflow**.

O cron atual usa `0 12 * * *`, ou seja, aproximadamente às 12:00 UTC todos os dias.

O horário pode ser confirmado ou alterado conforme o fuso desejado. É importante lembrar que o GitHub Actions usa UTC na configuração de cron.

O workflow realiza:

1. checkout do repositório;
2. configuração do Python 3.12;
3. instalação das dependências;
4. execução de `python src/poster.py`.

O código recebe as variáveis por meio do ambiente do job:

```yaml
env:
  DRIVE_QUEUE_FOLDER_ID: ${{ secrets.DRIVE_QUEUE_FOLDER_ID }}
  DRIVE_POSTED_FOLDER_ID: ${{ secrets.DRIVE_POSTED_FOLDER_ID }}
  GOOGLE_SERVICE_ACCOUNT_JSON: ${{ secrets.GOOGLE_SERVICE_ACCOUNT_JSON }}
  IG_USER_ID: ${{ secrets.IG_USER_ID }}
  IG_ACCESS_TOKEN: ${{ secrets.IG_ACCESS_TOKEN }}
```

Essas variáveis devem ser cadastradas em:

```text
Settings → Secrets and variables → Actions → Repository secrets
```

O agendamento no GitHub Actions não precisa usar `CRON_SECRET`, pois o workflow executa o script diretamente.

---

## Variáveis de ambiente

| Variável | Obrigatória | Uso |
| --- | --- | --- |
| `DRIVE_QUEUE_FOLDER_ID` | Sim | ID da pasta que contém as imagens pendentes |
| `DRIVE_POSTED_FOLDER_ID` | Sim | ID da pasta que receberá os arquivos publicados |
| `GOOGLE_SERVICE_ACCOUNT_JSON` | Sim | JSON completo da conta de serviço do Google |
| `IG_USER_ID` | Sim | ID da conta profissional do Instagram |
| `IG_ACCESS_TOKEN` | Sim | token de acesso da Graph API da Meta |
| `CRON_SECRET` | Para API protegida | senha usada no header Authorization |

## Obtendo os IDs das pastas

Abra a pasta no Google Drive e copie o identificador contido na URL.

Exemplo:

```text
https://drive.google.com/drive/folders/1AbCdEfGhIjKlMnOp
```

O valor da pasta é:

```text
1AbCdEfGhIjKlMnOp
```

## Arquivo JSON da conta de serviço

`GOOGLE_SERVICE_ACCOUNT_JSON` deve conter o JSON completo da chave da conta de serviço.

Exemplo estrutural:

```json
{
  "type": "service_account",
  "project_id": "projeto",
  "private_key_id": "identificador",
  "private_key": "-----BEGIN PRIVATE KEY-----...",
  "client_email": "conta@projeto.iam.gserviceaccount.com",
  "client_id": "identificador",
  "token_uri": "https://oauth2.googleapis.com/token"
}
```

O valor real não deve ser colocado no repositório.

O arquivo ou texto secreto deve ser compartilhado somente com o GitHub Actions, ambiente local seguro ou plataforma de deploy.

---

## Google Drive

Configuração recomendada:

1. Criar uma conta de serviço no Google Cloud.
2. Ativar a API do Google Drive.
3. Criar uma chave JSON.
4. Criar uma pasta de fila.
5. Criar uma pasta de publicados.
6. Compartilhar ambas as pastas com o e-mail da conta de serviço.
7. Conceder pelo menos permissão de edição às duas pastas.
8. Usar os IDs das pastas nas variáveis de ambiente.

Formato da estrutura:

```text
Google Drive
├── fila/
│   ├── imagem-antiga.jpg
│   ├── imagem-intermediaria.png
│   └── imagem-nova.jpg
└── publicados/
```

Após a primeira publicação:

```text
fila/
├── imagem-intermediaria.png
└── imagem-nova.jpg

publicados/
└── imagem-antiga.jpg
```

O próximo arquivo selecionado será `imagem-intermediaria.png`, pois é o próximo mais antigo da fila.

---

## Instagram e Meta

O projeto usa uma conta profissional do Instagram integrada à Graph API.

Antes de executar a publicação, são necessários:

- conta profissional do Instagram;
- conta relacionada à Meta;
- ID do usuário do Instagram;
- token de acesso válido da Graph API;
- permissões para criar e publicar mídia;
- arquivo de imagem disponível por uma URL acessível à Meta.

O programa suporta nomes e formatos filtrados no Google Drive:

- `image/jpeg`;
- `image/png`.

Outros formatos não são selecionados pela consulta atual.

---

## Instalação local

Na raiz do projeto, execute no PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Se a criação do ambiente virtual não estiver disponível, use:

```powershell
py -3.12 -m venv .venv
```

Embora o ambiente atual tenha sido criado com Python 3.15, o GitHub Actions usa Python 3.12.

É recomendado configurar o ambiente local também com Python 3.12 para diminuir diferenças de comportamento.

---

## Execução local

Configure as variáveis no terminal ou em um sistema seguro de gerenciamento de ambiente.

Exemplo em PowerShell:

```powershell
$env:DRIVE_QUEUE_FOLDER_ID="ID_DA_FILA"
$env:DRIVE_POSTED_FOLDER_ID="ID_DOS_PUBLICADOS"
$env:GOOGLE_SERVICE_ACCOUNT_JSON='{"type":"service_account",...}'
$env:IG_USER_ID="ID_DA_CONTA"
$env:IG_ACCESS_TOKEN="TOKEN"
```

Depois, execute:

```powershell
python src/poster.py
```

Exemplo de saída:

```text
{'status': 'published', 'file': 'imagem.jpg', 'ig_media_id': '123456789'}
```

Se não houver imagem:

```text
{'status': 'empty', 'message': 'Fila vazia. Nada para postar hoje.'}
```

## Executar a API localmente

Instale Uvicorn junto das dependências:

```powershell
pip install uvicorn
```

Configure `CRON_SECRET`, se desejar proteção:

```powershell
$env:CRON_SECRET="uma-senha-longa"
```

Inicie a aplicação:

```powershell
uvicorn api.index:app --reload
```

URLs locais:

- aplicação: `http://127.0.0.1:8000`;
- documentação: `http://127.0.0.1:8000/docs`;
- publicação: `http://127.0.0.1:8000/api/publish`.

Teste a publicação protegida:

```powershell
curl.exe -X POST "http://127.0.0.1:8000/api/publish" `
  -H "Authorization: Bearer uma-senha-longa"
```

---

## Deploy da API

A API pode ser implantada em plataformas serverless compatíveis com FastAPI, como a Vercel, desde que a aplicação exponha `app` em `api/index.py`.

Antes do deploy:

1. configure todas as seis variáveis necessárias na plataforma;
2. use um valor longo e aleatório para `CRON_SECRET`;
3. confirme que a conta de serviço possui acesso às pastas;
4. confirme que a URL do arquivo pode ser acessada pela Meta;
5. faça o deploy;
6. teste primeiro `GET /`;
7. depois teste `POST /api/publish` com o header de autorização.

Exemplo de chamada remota:

```powershell
curl.exe -X POST "https://seu-projeto.example/api/publish" `
  -H "Authorization: Bearer <CRON_SECRET>"
```

Nenhum arquivo `vercel.json` está atualmente versionado neste projeto. Um cron pode ser configurado diretamente na plataforma ou por meio de um arquivo próprio de configuração.

O workflow do GitHub Actions já fornece um agendamento completo e não exige uma função serverless para executar diariamente.

---

## Dependências

O projeto fixa estas versões:

| Dependência | Versão | Responsabilidade |
| --- | --- | --- |
| `google-api-python-client` | `2.149.0` | acesso à API do Google Drive |
| `google-auth` | `2.35.0` | autenticação da conta de serviço |
| `pydantic` | `2.9.2` | validação dos dados de publicação |
| `requests` | `2.32.3` | chamadas HTTP à Meta |
| `fastapi` | `0.115.6` | API HTTP |

Outras dependências podem ser instaladas automaticamente como dependências transitivas.

Para atualizar dependências, é recomendável:

1. criar uma nova branch;
2. alterar uma ou poucas bibliotecas por vez;
3. testar o script;
4. testar a API;
5. confirmar compatibilidade da versão do Python;
6. executar o workflow no GitHub Actions.

---

## Respostas esperadas

## Script

Fila vazia:

```python
{"status": "empty", "message": "Fila vazia. Nada para postar hoje."}
```

Imagem publicada:

```python
{
    "status": "published",
    "file": "nome-da-imagem.jpg",
    "ig_media_id": "123456789",
}
```

## API

Aplicação ativa:

```json
{
  "ok": true,
  "service": "ig-auto-poster"
}
```

Não autorizado:

```json
{
  "detail": "Unauthorized"
}
```

Falha interna:

```json
{
  "detail": "mensagem da exceção"
}
```

---

## Segurança

As credenciais são sensíveis e não devem ser commitadas.

Não faça commit de:

- JSON da conta de serviço;
- token de acesso do Instagram;
- `CRON_SECRET`;
- arquivos `.env`;
- ambiente virtual `.venv`;
- credenciais exportadas em scripts;
- prints que contenham tokens.

No GitHub:

```text
Settings → Secrets and variables → Actions → Repository secrets
```

No ambiente local:

- utilize variáveis de ambiente;
- mantenha `.env` fora do Git;
- não compartilhe o conteúdo da chave privada;
- restrinja o acesso ao repositório.

Na API:

- configure `CRON_SECRET`;
- use HTTPS;
- evite deixar logs contendo a query ou o header de autorização;
- restrinja o acesso da plataforma sempre que possível.

Uma senha pequena ou reutilizada não deve ser usada como `CRON_SECRET`.

---

## Erros e falhas

## Variável não definida

O código usa:

```python
os.environ["NOME_DA_VARIAVEL"]
```

Portanto, uma variável ausente gera `KeyError`.

A API transforma esse erro em HTTP 500.

No script, o erro termina o processo e pode aparecer no terminal ou nos logs do GitHub Actions.

## JSON da conta de serviço inválido

Se `GOOGLE_SERVICE_ACCOUNT_JSON` não estiver no formato JSON ou não possuir a estrutura correta, `json.loads()` ou a criação das credenciais pode gerar uma exceção.

## Falha na pasta do Google Drive

Problemas possíveis:

- ID incorreto;
- pasta não compartilhada com a conta de serviço;
- conta sem permissão de edição;
- pasta excluída ou inacessível.

## Falha ao baixar ou acessar a imagem

A Meta pode recusar a URL se:

- o arquivo estiver privado;
- o arquivo estiver indisponível;
- o Drive bloquear o download direto;
- o formato não estiver suportado;
- o link retornar redirecionamento inadequado;
- o servidor não concluir o download dentro do tempo esperado.

## Falha na Meta

Exemplos:

- token expirado;
- conta sem permissão;
- ID incorreto;
- limite de API excedido;
- formato ou proporção não suportados;
- container ainda não processado.

Erros da API são transformados em exceções pela chamada `raise_for_status()`.

## Falha ao mover o arquivo

Se a publicação no Instagram tiver ocorrido, mas a movimentação no Drive falhar:

- o Instagram já terá recebido a publicação;
- o arquivo continuará na pasta da fila;
- a próxima execução poderá tentar publicar novamente o mesmo arquivo.

Esse é um caso de falha parcial que não possui compensação automática no projeto atual.

---

## Limitações conhecidas

- não envia imagens em carrossel;
- não gera Stories ou Reels;
- não oferece agendamento por hora individual;
- não permite legendas personalizadas por arquivo;
- não suporta legendas armazenadas em arquivos separados;
- não encontra imagens em subpastas;
- não detecta duplicidade de publicação além da movimentação no Drive;
- não possui fila persistente própria;
- não possui banco de dados;
- não possui logs estruturados;
- não possui métricas;
- não possui testes automatizados;
- não possui confirmação humana antes da publicação;
- não possui mecanismo de retry;
- não possui rollback automático;
- não valida o formato da imagem além do MIME type do Drive;
- não verifica se o arquivo foi realmente movido antes de retornar sucesso;
- não atualiza ou renova tokens automaticamente;
- não possui interface administrativa.

O texto da exceção pode revelar detalhes internos em um endpoint público.

Se `CRON_SECRET` estiver ausente, o endpoint de publicação não possui autenticação.

## Timeout em execução serverless

Uma plataforma serverless pode cancelar a requisição antes da conclusão da publicação.

A operação pode envolver:

- consulta ao Google Drive;
- criação de container;
- espera de cinco segundos;
- publicação na Meta;
- movimentação no Drive.

Em planos com limite de execução curto, isso pode causar timeout.

Para processos completos, o GitHub Actions é mais adequado. Uma API serverless deve preferencialmente ser usada para acionamento rápido ou monitoramento, ou para plataformas que permitam tempo de execução suficiente.

Se necessário, o atraso de cinco segundos pode ser reduzido ou substituído por uma consulta de status mais apropriada, mas isso não remove todos os riscos de timeout.

---

## Boas melhorias futuras

Sugestões organizadas por prioridade:

 1. adicionar testes unitários e testes de integração;
 2. completar `.env.example`;
 3. remover o arquivo `touch.txt` ou torná-lo documentação;
 4. implementar tratamento específico de erros;
 5. não retornar mensagens internas no endpoint público;
 6. adicionar retry com limite;
 7. registrar logs estruturados;
 8. incluir identificador da publicação no próprio arquivo ou em um banco;
 9. criar idempotência para evitar publicação duplicada;
10. separar serviços de Google, Instagram e orquestração;
11. validar formato, proporção e tamanho da imagem;
12. permitir legenda configurável por arquivo;
13. suportar arquivos em subpastas;
14. renovar credenciais da Meta automaticamente;
15. adicionar métricas e alertas;
16. criar uma interface para fila e histórico;
17. usar uma fila permanente ou banco de dados;
18. adicionar Docker;
19. implementar pipeline de testes e lint;
20. separar ambientes de desenvolvimento e produção.