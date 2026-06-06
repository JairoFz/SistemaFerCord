# app.py
import os
from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager,
    UserMixin,
    login_user,
    login_required,
    logout_user,
    current_user,
)
from datetime import datetime
from fpdf import FPDF
from datetime import datetime

app = Flask(__name__)
app.config["SECRET_KEY"] = "fercord2024secreto"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///fercord.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

# --- MODELOS DE BASE DE DATOS ---

# --- MODELOS ---


class Usuario(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True)
    password = db.Column(db.String(100))
    rol = db.Column(db.String(20))


class Cliente(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100))
    nit = db.Column(db.String(20))


class Producto(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100))
    tipo = db.Column(db.String(20))  # Ave, Cerdo, etc.
    etapa = db.Column(db.String(50))  # Inicio, Crecimiento, etc.
    tipo_venta = db.Column(db.String(20))  # 'peso' o 'unidad'
    precio_kg = db.Column(db.Float)
    precio_arroba = db.Column(db.Float)
    precio_medio = db.Column(db.Float)
    precio_saco = db.Column(db.Float)
    precio_unidad = db.Column(db.Float)  # Precio por unidad
    stock_kg = db.Column(db.Float, default=0)
    stock_unidad = db.Column(db.Integer, default=0)  # Stock por unidad


# ... resto de modelos igual


class Venta(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    fecha = db.Column(db.DateTime, default=datetime.now)
    vendedor_id = db.Column(db.Integer)
    cliente_id = db.Column(db.Integer)
    total = db.Column(db.Float)
    detalle = db.Column(db.Text)
    metodo_pago = db.Column(db.String(20))


class Caja(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    fecha = db.Column(db.DateTime, default=datetime.now)
    tipo = db.Column(db.String(10))
    monto = db.Column(db.Float)
    motivo = db.Column(db.String(100))
    apertura_id = db.Column(db.Integer)  # NUEVO: para relacionar con la apertura


class AperturaCaja(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    fecha_apertura = db.Column(db.DateTime, default=datetime.now)
    fecha_cierre = db.Column(db.DateTime, nullable=True)
    monto_inicial = db.Column(db.Float)
    monto_final = db.Column(db.Float, nullable=True)
    estado = db.Column(db.String(20), default="abierta")
    usuario_id = db.Column(db.Integer)


# --- CONSTANTES ---
ARROBA_KG = 12.5
SACO_KG = 40.0


@login_manager.user_loader
def load_user(user_id):
    return Usuario.query.get(int(user_id))


# --- RUTAS ---


@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        user = Usuario.query.filter_by(username=username).first()
        if user and user.password == password:
            login_user(user)
            return redirect(url_for("dashboard"))
        flash("Credenciales incorrectas", "danger")
    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    caja_abierta = AperturaCaja.query.filter_by(estado="abierta").first()
    ventas_hoy = Venta.query.all()
    total_ventas = sum(v.total for v in ventas_hoy)
    productos_bajos = Producto.query.filter(Producto.stock_kg < 50).all()

    return render_template(
        "dashboard.html",
        ventas=ventas_hoy,
        total=total_ventas,
        productos=productos_bajos,
        caja_abierta=caja_abierta,
    )


@app.route("/descargar_reporte", methods=["POST"])
@login_required
def descargar_reporte():
    from flask import make_response

    fecha_inicio = request.form.get("fecha_inicio")
    fecha_fin = request.form.get("fecha_fin")

    fini = datetime.strptime(fecha_inicio, "%Y-%m-%d")
    ffin = datetime.strptime(fecha_fin, "%Y-%m-%d")
    ffin = ffin.replace(hour=23, minute=59, second=59)

    ventas = Venta.query.filter(Venta.fecha >= fini, Venta.fecha <= ffin).all()
    gastos = Caja.query.filter(
        Caja.tipo == "salida", Caja.fecha >= fini, Caja.fecha <= ffin
    ).all()

    total_ventas = sum(v.total for v in ventas)
    total_gastos = sum(g.monto for g in gastos)

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", "B", 16)
    pdf.cell(0, 10, "FERCORD - Reporte de Ventas y Gastos", 0, 1, "C")
    pdf.set_font("Arial", "", 10)
    pdf.cell(0, 10, f"Periodo: {fecha_inicio} al {fecha_fin}", 0, 1, "C")
    pdf.ln(5)

    pdf.set_font("Arial", "B", 12)
    pdf.cell(95, 10, f"Total Ventas: S/{total_ventas:.2f}", 0, 0)
    pdf.cell(95, 10, f"Total Gastos: S/{total_gastos:.2f}", 0, 1)
    pdf.ln(5)

    pdf.set_font("Arial", "B", 12)
    pdf.cell(0, 10, "Ventas", 0, 1)
    pdf.set_font("Arial", "", 8)
    pdf.cell(25, 8, "Fecha", 1)
    pdf.cell(25, 8, "Total", 1)
    pdf.cell(30, 8, "Metodo", 1)
    pdf.cell(110, 8, "Detalle", 1)
    pdf.ln()

    for v in ventas:
        pdf.cell(25, 8, v.fecha.strftime("%Y-%m-%d"), 1)
        pdf.cell(25, 8, f"S/{v.total}", 1)
        pdf.cell(30, 8, v.metodo_pago, 1)
        desc = v.detalle[:60] if v.detalle else ""
        pdf.cell(110, 8, desc, 1)
        pdf.ln()

    pdf.ln(5)
    pdf.set_font("Arial", "B", 12)
    pdf.cell(0, 10, "Gastos", 0, 1)
    pdf.set_font("Arial", "", 8)
    pdf.cell(40, 8, "Fecha", 1)
    pdf.cell(40, 8, "Monto", 1)
    pdf.cell(110, 8, "Motivo", 1)
    pdf.ln()

    for g in gastos:
        pdf.cell(40, 8, g.fecha.strftime("%Y-%m-%d %H:%M"), 1)
        pdf.cell(40, 8, f"S/{g.monto}", 1)
        motivo = g.motivo[:60] if g.motivo else ""
        pdf.cell(110, 8, motivo, 1)
        pdf.ln()

    # Guardar temporalmente
    nombre_archivo = f"Reporte_FERCORD_{fecha_inicio}_{fecha_fin}.pdf"
    pdf.output(nombre_archivo)

    # Leer y retornar
    with open(nombre_archivo, "rb") as f:
        pdf_data = f.read()

    import os

    os.remove(nombre_archivo)

    response = make_response(pdf_data)
    response.headers["Content-Disposition"] = f"attachment; filename={nombre_archivo}"
    response.mimetype = "application/pdf"
    return response


@app.route("/apertura_caja", methods=["POST"])
@login_required
def apertura_caja():
    monto_inicial = float(request.form["monto_inicial"])

    # Cerrar cualquier caja abierta anterior
    caja_anterior = AperturaCaja.query.filter_by(estado="abierta").first()
    if caja_anterior:
        caja_anterior.estado = "cerrada"

    nueva_apertura = AperturaCaja(
        monto_inicial=monto_inicial, usuario_id=current_user.id, estado="abierta"
    )
    db.session.add(nueva_apertura)
    db.session.commit()
    flash(f"Caja aperturada con S/{monto_inicial}", "success")
    return redirect(url_for("dashboard"))


@app.route("/cierre_caja", methods=["POST"])
@login_required
def cierre_caja():
    monto_final = float(request.form["monto_final"])

    caja_abierta = AperturaCaja.query.filter_by(estado="abierta").first()
    if caja_abierta:
        caja_abierta.estado = "cerrada"
        caja_abierta.monto_final = monto_final
        caja_abierta.fecha_cierre = datetime.now()
        db.session.commit()
        flash(f"Caja cerrada. Monto final: S/{monto_final}", "success")

    return redirect(url_for("dashboard"))


@app.route("/pos", methods=["GET", "POST"])
@login_required
def pos():
    caja_abierta = AperturaCaja.query.filter_by(estado="abierta").first()
    if not caja_abierta:
        flash("LA CAJA ESTA CERRADA. Debe aperturar caja para vender.", "danger")
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        productos_data = request.form.getlist("producto_id[]")
        cantidades = request.form.getlist("cantidad[]")
        unidades = request.form.getlist("unidad[]")
        precios_personalizados = request.form.getlist("precio_unitario[]")
        metodo_pago = request.form.get("metodo_pago", "efectivo")

        cliente_nombre = request.form.get("cliente_nombre", "Mostrador")
        cliente = Cliente.query.filter_by(nombre=cliente_nombre).first()
        if not cliente:
            cliente = Cliente(nombre=cliente_nombre)
            db.session.add(cliente)
            db.session.commit()

        total_venta = 0
        detalle_lista = []

        for i in range(len(productos_data)):
            pid = productos_data[i]
            cant_str = cantidades[i]
            uni = unidades[i]
            precio_personalizado = (
                precios_personalizados[i] if i < len(precios_personalizados) else None
            )

            prod_obj = Producto.query.get(pid)

            # Determinar precio según tipo de venta
            if prod_obj.tipo_venta == "unidad":
                # Producto por unidad
                if precio_personalizado and precio_personalizado.strip():
                    precio_unitario = float(precio_personalizado)
                else:
                    precio_unitario = prod_obj.precio_unidad

                cantidad = int(cant_str)
                if prod_obj.stock_unidad < cantidad:
                    flash(f"No hay suficiente stock de {prod_obj.nombre}", "danger")
                    return redirect(url_for("pos"))

                prod_obj.stock_unidad -= cantidad
                subtotal = cantidad * precio_unitario
                detalle_lista.append(
                    f"{prod_obj.nombre} (unidad): {cantidad} x S/{precio_unitario}"
                )
                total_venta += subtotal
            else:
                # Producto por peso
                if precio_personalizado and precio_personalizado.strip():
                    precio_unitario = float(precio_personalizado)
                else:
                    if uni == "kilo":
                        precio_unitario = prod_obj.precio_kg
                    elif uni == "arroba":
                        precio_unitario = prod_obj.precio_arroba
                    elif uni == "saco":
                        precio_unitario = prod_obj.precio_saco
                    elif uni == "medio":
                        precio_unitario = prod_obj.precio_medio

                if uni == "kilo":
                    cantidad_vendida_kg = float(cant_str)
                elif uni == "arroba":
                    cantidad_vendida_kg = float(cant_str) * ARROBA_KG
                elif uni == "saco":
                    cantidad_vendida_kg = float(cant_str) * SACO_KG
                elif uni == "medio":
                    cantidad_vendida_kg = float(cant_str) * (SACO_KG / 2)

                if prod_obj.stock_kg < cantidad_vendida_kg:
                    flash(f"No hay suficiente stock de {prod_obj.nombre}", "danger")
                    return redirect(url_for("pos"))

                prod_obj.stock_kg -= cantidad_vendida_kg
                subtotal = float(cant_str) * precio_unitario
                detalle_lista.append(
                    f"{prod_obj.nombre} ({uni}): {cant_str} x S/{precio_unitario}"
                )
                total_venta += subtotal

                nueva_venta = Venta(
                    vendedor_id=current_user.id,
                    cliente_id=cliente.id,
                    total=total_venta,
                    detalle=", ".join(detalle_lista),
                    metodo_pago=metodo_pago,
                )
                db.session.add(nueva_venta)
                db.session.flush()  # <-- NUEVO: obtener ID sin hacer commit

        if metodo_pago == "efectivo":
            caja_entrada = Caja(
                tipo="entrada",
                monto=total_venta,
                motivo=f"Venta ID: {nueva_venta.id}",  # <-- Ahora sí tendrá el ID
                apertura_id=caja_abierta.id,
            )
            db.session.add(caja_entrada)

        db.session.commit()
        flash(f"Venta exitosa! Total: S/{total_venta:.2f}", "success")
        return redirect(url_for("pos"))

    productos = Producto.query.all()
    return render_template("pos.html", productos=productos, arroba_val=ARROBA_KG)


@app.route("/stock", methods=["GET", "POST"])
@login_required
def stock():
    if request.method == "POST":
        if current_user.rol != "admin":
            flash("No tienes permiso para modificar inventario", "danger")
            return redirect(url_for("stock"))

        action = request.form.get("action")

        if action == "agregar_peso":
            pid = request.form["producto"]
            cantidad_sacos = float(request.form["cantidad"])
            prod = Producto.query.get(pid)
            prod.stock_kg += cantidad_sacos * SACO_KG
            db.session.commit()  # <-- FALTABA
            flash("Inventario actualizado", "success")

        elif action == "agregar_unidad":
            pid = request.form["producto"]
            cantidad = int(request.form["cantidad"])
            prod = Producto.query.get(pid)
            prod.stock_unidad += cantidad
            db.session.commit()  # <-- FALTABA
            flash("Inventario actualizado", "success")

    productos = Producto.query.all()
    return render_template("stock.html", productos=productos)


@app.route("/agregar_producto", methods=["GET", "POST"])
@login_required
def agregar_producto():
    if current_user.rol != "admin":
        flash("Solo el administrador puede agregar productos", "danger")
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        nombre = request.form["nombre"]
        tipo = request.form["tipo"]
        etapa = request.form["etapa"]
        tipo_venta = request.form["tipo_venta"]

        # Función segura para convertir a float
        def to_float(val):
            if not val or val.strip() == "":
                return 0.0
            try:
                return float(val)
            except:
                return 0.0

        # Solo usar los campos relevantes según el tipo
        if tipo_venta == "unidad":
            precio_kg = 0.0
            precio_arroba = 0.0
            precio_medio = 0.0
            precio_saco = 0.0
            precio_unidad = to_float(request.form.get("precio_unidad", "0"))
        else:
            precio_kg = to_float(request.form.get("precio_kg", "0"))
            precio_arroba = to_float(request.form.get("precio_arroba", "0"))
            precio_medio = to_float(request.form.get("precio_medio", "0"))
            precio_saco = to_float(request.form.get("precio_saco", "0"))
            precio_unidad = 0.0

        nuevo_producto = Producto(
            nombre=nombre,
            tipo=tipo,
            etapa=etapa,
            tipo_venta=tipo_venta,
            precio_kg=precio_kg,
            precio_arroba=precio_arroba,
            precio_medio=precio_medio,
            precio_saco=precio_saco,
            precio_unidad=precio_unidad,
            stock_kg=0,
            stock_unidad=0,
        )
        db.session.add(nuevo_producto)
        db.session.commit()
        flash(f"Producto {nombre} creado exitosamente", "success")
        return redirect(url_for("stock"))

    return render_template("agregar_producto.html")


@app.route("/editar_precios", methods=["GET", "POST"])
@login_required
def editar_precios():
    if current_user.rol != "admin":
        flash("Solo el administrador puede editar precios", "danger")
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        producto_id = request.form["producto_id"]
        prod = Producto.query.get(producto_id)

        def to_float(val):
            if not val or val.strip() == "":
                return 0.0
            try:
                return float(val)
            except:
                return 0.0

        prod.precio_kg = to_float(request.form.get("precio_kg"))
        prod.precio_arroba = to_float(request.form.get("precio_arroba"))
        prod.precio_medio = to_float(request.form.get("precio_medio"))
        prod.precio_saco = to_float(request.form.get("precio_saco"))
        prod.precio_unidad = to_float(request.form.get("precio_unidad"))

        db.session.commit()
        flash(f"Precios de {prod.nombre} actualizados", "success")
        return redirect(url_for("editar_precios"))

    productos = Producto.query.all()
    return render_template("editar_precios.html", productos=productos)


@app.route("/caja", methods=["GET", "POST"])
@login_required
def caja():
    caja_abierta = AperturaCaja.query.filter_by(estado="abierta").first()

    if not caja_abierta:
        flash("La caja está cerrada. Abre caja desde el Dashboard.", "warning")
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        monto = float(request.form["monto"])
        motivo = request.form["motivo"]
        nuevo_gasto = Caja(
            tipo="salida", monto=monto, motivo=motivo, apertura_id=caja_abierta.id
        )
        db.session.add(nuevo_gasto)
        db.session.commit()
        flash("Gasto registrado", "success")

    # Solo movimientos de ESTA apertura de caja
    movimientos = (
        Caja.query.filter_by(apertura_id=caja_abierta.id)
        .order_by(Caja.fecha.desc())
        .all()
    )

    # Sumar solo entradas y salidas de ESTA sesión
    entradas = (
        db.session.query(db.func.sum(Caja.monto))
        .filter(Caja.tipo == "entrada", Caja.apertura_id == caja_abierta.id)
        .scalar()
        or 0
    )

    salidas = (
        db.session.query(db.func.sum(Caja.monto))
        .filter(Caja.tipo == "salida", Caja.apertura_id == caja_abierta.id)
        .scalar()
        or 0
    )

    # CORREGIDO: ahora resta 'salidas' no 'saldo'
    saldo = caja_abierta.monto_inicial + entradas - salidas

    return render_template(
        "caja.html", movimientos=movimientos, saldo=saldo, caja_abierta=caja_abierta
    )


@app.route("/reportes", methods=["GET", "POST"])
@login_required
def reportes():
    if request.method == "POST":
        fecha_inicio = request.form.get("fecha_inicio")
        fecha_fin = request.form.get("fecha_fin")

        fini = datetime.strptime(fecha_inicio, "%Y-%m-%d")
        ffin = datetime.strptime(fecha_fin, "%Y-%m-%d")
        ffin = ffin.replace(hour=23, minute=59, second=59)

        todas_ventas = (
            Venta.query.filter(Venta.fecha >= fini, Venta.fecha <= ffin)
            .order_by(Venta.fecha.desc())
            .all()
        )
        todos_gastos = (
            Caja.query.filter(
                Caja.tipo == "salida", Caja.fecha >= fini, Caja.fecha <= ffin
            )
            .order_by(Caja.fecha.desc())
            .all()
        )

        total_ventas = sum(v.total for v in todas_ventas)
        total_gastos = sum(g.monto for g in todos_gastos)

        return render_template(
            "reportes.html",
            ventas=todas_ventas,
            gastos=todos_gastos,
            total_ventas=total_ventas,
            total_gastos=total_gastos,
        )

    # Si no hay filtro, mostrar todo
    todas_ventas = Venta.query.order_by(Venta.fecha.desc()).all()
    todos_gastos = Caja.query.filter_by(tipo="salida").order_by(Caja.fecha.desc()).all()

    total_ventas = sum(v.total for v in todas_ventas)
    total_gastos = sum(g.monto for g in todos_gastos)

    return render_template(
        "reportes.html",
        ventas=todas_ventas,
        gastos=todos_gastos,
        total_ventas=total_ventas,
        total_gastos=total_gastos,
    )


# --- RUTAS DE USUARIOS ---


@app.route("/usuarios", methods=["GET", "POST"])
@login_required
def usuarios():
    # Solo admin puede ver esta página
    if current_user.rol != "admin":
        flash("Solo el administrador puede gestionar usuarios", "danger")
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        action = request.form.get("action")

        if action == "crear":
            username = request.form["username"]
            password = request.form["password"]
            rol = request.form["rol"]

            if Usuario.query.filter_by(username=username).first():
                flash("El usuario ya existe", "danger")
            else:
                nuevo_usuario = Usuario(username=username, password=password, rol=rol)
                db.session.add(nuevo_usuario)
                db.session.commit()
                flash(f"Usuario {username} creado exitosamente", "success")

        elif action == "editar":
            usuario_id = request.form["usuario_id"]
            nuevo_password = request.form.get("nuevo_password")
            nuevo_rol = request.form["rol"]

            usu = Usuario.query.get(usuario_id)
            if usu:
                if nuevo_password:
                    usu.password = nuevo_password
                usu.rol = nuevo_rol
                db.session.commit()
                flash(f"Usuario {usu.username} actualizado", "success")

        elif action == "eliminar":
            usuario_id = request.form["usuario_id"]
            usu = Usuario.query.get(usuario_id)
            if usu and usu.id != current_user.id:
                db.session.delete(usu)
                db.session.commit()
                flash("Usuario eliminado", "success")

        return redirect(url_for("usuarios"))

    todos_usuarios = Usuario.query.all()
    return render_template("usuarios.html", usuarios=todos_usuarios)


@app.route("/perfil", methods=["GET", "POST"])
@login_required
def perfil():
    if request.method == "POST":
        nuevo_password = request.form.get("nuevo_password")

        if nuevo_password:
            current_user.password = nuevo_password
            db.session.commit()
            flash("Contraseña actualizada", "success")

        return redirect(url_for("perfil"))

    return render_template("perfil.html", usuario=current_user)


# --- INICIALIZAR ---
def init_db():
    with app.app_context():
        db.create_all()
        if not Usuario.query.filter_by(username="admin").first():
            admin = Usuario(username="admin", password="admin123", rol="admin")
            vende = Usuario(username="vendedor", password="vende123", rol="vendedor")
            db.session.add(admin)
            db.session.add(vende)

            # Productos CONCENTRADOS (por peso)
            p1 = Producto(
                nombre="Concentrado Pollo Inicio",
                tipo="Ave",
                etapa="Inicio",
                tipo_venta="peso",
                precio_kg=3,
                precio_arroba=33,
                precio_medio=56,
                precio_saco=112,
                precio_unidad=0,
                stock_kg=0,
                stock_unidad=0,
            )
            p2 = Producto(
                nombre="Concentrado Pollo Crecimiento",
                tipo="Ave",
                etapa="Crecimiento",
                tipo_venta="peso",
                precio_kg=3,
                precio_arroba=33,
                precio_medio=55,
                precio_saco=110,
                precio_unidad=0,
                stock_kg=0,
                stock_unidad=0,
            )
            p3 = Producto(
                nombre="Concentrado Pollo Engorde",
                tipo="Ave",
                etapa="Engorde",
                tipo_venta="peso",
                precio_kg=3,
                precio_arroba=33,
                precio_medio=54,
                precio_saco=108,
                precio_unidad=0,
                stock_kg=0,
                stock_unidad=0,
            )
            p4 = Producto(
                nombre="Concentrado Pollo Postura",
                tipo="Ave",
                etapa="Postura",
                tipo_venta="peso",
                precio_kg=2.8,
                precio_arroba=31,
                precio_medio=52,
                precio_saco=104,
                precio_unidad=0,
                stock_kg=0,
                stock_unidad=0,
            )

            p5 = Producto(
                nombre="Concentrado Cerdo Inicio",
                tipo="Cerdo",
                etapa="Inicio",
                tipo_venta="peso",
                precio_kg=3.4,
                precio_arroba=34,
                precio_medio=60,
                precio_saco=120,
                precio_unidad=0,
                stock_kg=0,
                stock_unidad=0,
            )
            p6 = Producto(
                nombre="Concentrado Cerdo Crecimiento",
                tipo="Cerdo",
                etapa="Crecimiento",
                tipo_venta="peso",
                precio_kg=3,
                precio_arroba=33,
                precio_medio=54,
                precio_saco=108,
                precio_unidad=0,
                stock_kg=0,
                stock_unidad=0,
            )
            p7 = Producto(
                nombre="Concentrado Cerdo Engorde",
                tipo="Cerdo",
                etapa="Engorde",
                tipo_venta="peso",
                precio_kg=3,
                precio_arroba=33,
                precio_medio=53,
                precio_saco=106,
                precio_unidad=0,
                stock_kg=0,
                stock_unidad=0,
            )
            p8 = Producto(
                nombre="Concentrado Cerdo Lactancia",
                tipo="Cerdo",
                etapa="Lactancia",
                tipo_venta="peso",
                precio_kg=3,
                precio_arroba=33,
                precio_medio=55,
                precio_saco=110,
                precio_unidad=0,
                stock_kg=0,
                stock_unidad=0,
            )
            p9 = Producto(
                nombre="Concentrado Cerdo Gestacion",
                tipo="Cerdo",
                etapa="Gestacion",
                tipo_venta="peso",
                precio_kg=3,
                precio_arroba=30,
                precio_medio=50,
                precio_saco=100,
                precio_unidad=0,
                stock_kg=0,
                stock_unidad=0,
            )

            # Productos por UNIDAD
            u1 = Producto(
                nombre="Vitamina B Complex",
                tipo="Vitaminas",
                etapa="General",
                tipo_venta="unidad",
                precio_kg=0,
                precio_arroba=0,
                precio_medio=0,
                precio_saco=0,
                precio_unidad=5,
                stock_kg=0,
                stock_unidad=0,
            )
            u2 = Producto(
                nombre="Vitamina AD3",
                tipo="Vitaminas",
                etapa="General",
                tipo_venta="unidad",
                precio_kg=0,
                precio_arroba=0,
                precio_medio=0,
                precio_saco=0,
                precio_unidad=8,
                stock_kg=0,
                stock_unidad=0,
            )
            u3 = Producto(
                nombre="Antibiotico",
                tipo="Medicinas",
                etapa="General",
                tipo_venta="unidad",
                precio_kg=0,
                precio_arroba=0,
                precio_medio=0,
                precio_saco=0,
                precio_unidad=15,
                stock_kg=0,
                stock_unidad=0,
            )
            u4 = Producto(
                nombre="Desparasitario",
                tipo="Medicinas",
                etapa="General",
                tipo_venta="unidad",
                precio_kg=0,
                precio_arroba=0,
                precio_medio=0,
                precio_saco=0,
                precio_unidad=10,
                stock_kg=0,
                stock_unidad=0,
            )
            u5 = Producto(
                nombre="Vitamina C",
                tipo="Vitaminas",
                etapa="General",
                tipo_venta="unidad",
                precio_kg=0,
                precio_arroba=0,
                precio_medio=0,
                precio_saco=0,
                precio_unidad=12,
                stock_kg=0,
                stock_unidad=0,
            )

            db.session.add_all([p1, p2, p3, p4, p5, p6, p7, p8, p9, u1, u2, u3, u4, u5])
            db.session.commit()
            print("Base de datos creada.")


if __name__ == "__main__":
    if not os.path.exists("fercord.db"):
        init_db()
    app.run(debug=True, port=5000)
