
from flask import Flask, render_template, request, redirect, url_for, flash, session
from conexão import obter_conexao
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps

app = Flask(__name__)
app.secret_key = "biblioteca_escolar_2026"


# ==========================================
# PROTEGER AS PÁGINAS
# ==========================================

def login_obrigatorio(func):
    @wraps(func)
    def verificar_login(*args, **kwargs):
        if "usuario_id" not in session:
            return redirect(url_for("login"))

        return func(*args, **kwargs)

    return verificar_login


# ==========================================
# PÁGINA INICIAL
# ==========================================

@app.route("/")
@login_obrigatorio
def inicio():
    return render_template("index.html")


# ==========================================
# PESQUISAR LIVROS
# ==========================================

@app.route("/pesquisar", methods=["GET"])
@login_obrigatorio
def pesquisar():

    termo = request.args.get("q", "").strip()
    livros = []

    conexao = None
    cursor = None

    if termo:
        try:
            conexao = obter_conexao()
            cursor = conexao.cursor(dictionary=True)

            sql = """
                SELECT
                    l.id_livro,
                    l.titulo,
                    l.isbn,
                    l.ano_publicacao,
                    l.quantidade,
                    c.nome AS categoria,
                    e.nome AS editora,
                    GROUP_CONCAT(
                        DISTINCT a.nome
                        ORDER BY a.nome
                        SEPARATOR ', '
                    ) AS autores
                FROM livros l
                LEFT JOIN categorias c
                    ON c.id_categoria = l.id_categoria
                LEFT JOIN editoras e
                    ON e.id_editora = l.id_editora
                LEFT JOIN livros_autores la
                    ON la.id_livro = l.id_livro
                LEFT JOIN autores a
                    ON a.id_autor = la.id_autor
                WHERE l.titulo LIKE %s
                   OR a.nome LIKE %s
                   OR c.nome LIKE %s
                GROUP BY
                    l.id_livro,
                    l.titulo,
                    l.isbn,
                    l.ano_publicacao,
                    l.quantidade,
                    c.nome,
                    e.nome
                ORDER BY l.titulo
            """

            busca = f"%{termo}%"

            cursor.execute(sql, (busca, busca, busca))
            livros = cursor.fetchall()

        except Exception as erro:
            print("ERRO NA PESQUISA:", repr(erro), flush=True)
            flash(f"Erro ao pesquisar: {erro}", "erro")

        finally:
            if cursor:
                cursor.close()

            if conexao and conexao.is_connected():
                conexao.close()

    return render_template(
        "pesquisar.html",
        livros=livros,
        termo=termo
    )


# ==========================================
# CADASTRAR LIVROS
# ==========================================

@app.route("/cadastrar", methods=["GET", "POST"])
@login_obrigatorio
def cadastrar():

    if request.method == "POST":

        titulo = request.form.get("titulo", "").strip()
        autor = request.form.get("autor", "").strip()
        categoria = request.form.get("categoria", "").strip()
        editora = request.form.get("editora", "").strip()
        ano = request.form.get("ano", "").strip()
        quantidade = request.form.get("quantidade", "1").strip()
        isbn = request.form.get("isbn", "").strip()

        # VERIFICAR CAMPOS OBRIGATÓRIOS
        if not titulo or not autor or not categoria or not editora:
            flash(
                "Preencha título, autor, categoria e editora.",
                "erro"
            )
            return render_template("cadastrar.html")

        # VALIDAR ANO E QUANTIDADE
        try:
            quantidade = int(quantidade)

            if quantidade < 1:
                raise ValueError(
                    "A quantidade precisa ser maior que zero."
                )

            ano_db = int(ano) if ano else None

            if ano_db is not None and not (1901 <= ano_db <= 2155):
                raise ValueError(
                    "O ano precisa estar entre 1901 e 2155."
                )

        except ValueError as erro:
            flash(f"Confira os dados informados: {erro}", "erro")
            return render_template("cadastrar.html")

        conexao = None
        cursor = None

        try:
            print("INICIANDO CADASTRO...", flush=True)

            # CONECTAR AO BANCO
            conexao = obter_conexao()
            cursor = conexao.cursor()

            print("CONEXÃO REALIZADA!", flush=True)

            # 1. VERIFICAR OU CADASTRAR CATEGORIA
            cursor.execute(
                "SELECT id_categoria FROM categorias WHERE nome = %s",
                (categoria,)
            )

            resultado = cursor.fetchone()

            if resultado:
                id_categoria = resultado[0]
            else:
                cursor.execute(
                    "INSERT INTO categorias (nome) VALUES (%s)",
                    (categoria,)
                )
                id_categoria = cursor.lastrowid

            # 2. VERIFICAR OU CADASTRAR EDITORA
            cursor.execute(
                "SELECT id_editora FROM editoras WHERE nome = %s",
                (editora,)
            )

            resultado = cursor.fetchone()

            if resultado:
                id_editora = resultado[0]
            else:
                cursor.execute(
                    "INSERT INTO editoras (nome) VALUES (%s)",
                    (editora,)
                )
                id_editora = cursor.lastrowid

            # 3. CADASTRAR LIVRO
            cursor.execute(
                """
                INSERT INTO livros
                (
                    titulo,
                    isbn,
                    ano_publicacao,
                    quantidade,
                    id_categoria,
                    id_editora
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    titulo,
                    isbn if isbn else None,
                    ano_db,
                    quantidade,
                    id_categoria,
                    id_editora
                )
            )

            id_livro = cursor.lastrowid

            # 4. VERIFICAR OU CADASTRAR AUTOR
            cursor.execute(
                "SELECT id_autor FROM autores WHERE nome = %s",
                (autor,)
            )

            resultado = cursor.fetchone()

            if resultado:
                id_autor = resultado[0]
            else:
                cursor.execute(
                    "INSERT INTO autores (nome) VALUES (%s)",
                    (autor,)
                )
                id_autor = cursor.lastrowid

            # 5. RELACIONAR LIVRO E AUTOR
            cursor.execute(
                """
                INSERT INTO livros_autores (id_livro, id_autor)
                VALUES (%s, %s)
                """,
                (id_livro, id_autor)
            )

            # 6. SALVAR NO BANCO
            conexao.commit()

            print(
                f"LIVRO CADASTRADO COM SUCESSO! ID: {id_livro}",
                flush=True
            )

            flash("Livro cadastrado com sucesso!", "sucesso")
            return redirect(url_for("cadastrar"))

        except Exception as erro:

            if conexao and conexao.is_connected():
                conexao.rollback()

            print(
                "ERRO REAL AO CADASTRAR:",
                repr(erro),
                flush=True
            )

            flash(f"ERRO NO BANCO DE DADOS: {erro}", "erro")

        finally:
            if cursor:
                cursor.close()

            if conexao and conexao.is_connected():
                conexao.close()

    return render_template("cadastrar.html")


# ==========================================
# CADASTRO DE USUÁRIOS
# ==========================================

@app.route("/cadastro_usuario", methods=["GET", "POST"])
def cadastro_usuario():

    if request.method == "POST":

        nome = request.form.get("nome", "").strip()
        email = request.form.get("email", "").strip().lower()
        senha = request.form.get("senha", "")

        if not nome or not email or not senha:
            flash("Preencha todos os campos.", "erro")
            return render_template("cadastro_usuario.html")

        if len(senha) < 6:
            flash(
                "A senha precisa ter pelo menos 6 caracteres.",
                "erro"
            )
            return render_template("cadastro_usuario.html")

        conexao = None
        cursor = None

        try:
            conexao = obter_conexao()
            cursor = conexao.cursor()

            senha_protegida = generate_password_hash(senha)

            cursor.execute(
                """
                INSERT INTO usuarios (nome, email, senha)
                VALUES (%s, %s, %s)
                """,
                (nome, email, senha_protegida)
            )

            conexao.commit()

            flash(
                "Conta criada! Agora faça seu login.",
                "sucesso"
            )

            return redirect(url_for("login"))

        except Exception as erro:

            if conexao and conexao.is_connected():
                conexao.rollback()

            print(
                "ERRO NO CADASTRO DE USUÁRIO:",
                repr(erro),
                flush=True
            )

            if getattr(erro, "errno", None) == 1062:
                flash("Este e-mail já está cadastrado.", "erro")
            else:
                flash(f"Erro ao criar conta: {erro}", "erro")

        finally:
            if cursor:
                cursor.close()

            if conexao and conexao.is_connected():
                conexao.close()

    return render_template("cadastro_usuario.html")


# ==========================================
# LOGIN
# ==========================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        senha = request.form.get("senha", "")

        conexao = None
        cursor = None

        try:
            conexao = obter_conexao()
            cursor = conexao.cursor(dictionary=True)

            cursor.execute(
                "SELECT * FROM usuarios WHERE email = %s",
                (email,)
            )

            usuario = cursor.fetchone()

            if usuario and check_password_hash(usuario["senha"], senha):

                session.clear()
                session["usuario_id"] = usuario["id_usuario"]
                session["usuario_nome"] = usuario["nome"]

                flash("Login realizado com sucesso!", "sucesso")

                return redirect(url_for("inicio"))

            flash("E-mail ou senha incorretos.", "erro")

        except Exception as erro:
            print("ERRO NO LOGIN:", repr(erro), flush=True)
            flash(f"Erro ao entrar: {erro}", "erro")

        finally:
            if cursor:
                cursor.close()

            if conexao and conexao.is_connected():
                conexao.close()

    return render_template("login.html")


# ==========================================
# SAIR DA CONTA
# ==========================================

@app.route("/logout")
def logout():

    session.clear()

    flash("Você saiu da sua conta.", "sucesso")

    return redirect(url_for("login"))


# ==========================================
# INICIAR O SISTEMA
# ==========================================

if __name__ == "__main__":
    app.run(debug=True)
