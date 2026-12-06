import os
import sqlite3
from datetime import datetime
from functools import wraps

from flask import (
    Flask,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash

app = Flask(__name__)
app.secret_key = "multibase-salud-clave-local"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RUTA_DB_SISTEMA = os.path.join(BASE_DIR, "sistema.db")
RUTA_DB_SALUD = os.path.join(BASE_DIR, "salud_externa.db")


def conectar_sistema():
    conn = sqlite3.connect(RUTA_DB_SISTEMA)
    conn.row_factory = sqlite3.Row
    return conn


def conectar_salud():
    conn = sqlite3.connect(RUTA_DB_SALUD)
    conn.row_factory = sqlite3.Row
    return conn


def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "id_usuario" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)

    return wrapper


def role_required(*roles):
    def decorador(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            if "id_usuario" not in session:
                return redirect(url_for("login"))
            if session.get("rol") not in roles:
                return redirect(url_for("index"))
            return f(*args, **kwargs)

        return wrapper

    return decorador


# ---------------------------------------------------------------------------
# Consultas
# ---------------------------------------------------------------------------
def obtener_candidatos():
    conn = conectar_sistema()
    try:
        return conn.execute("""
            SELECT e.id_estudiante,
                   e.nombre_alumno AS Estudiante,
                   e.carrera AS Carrera,
                   GROUP_CONCAT(p.titulo_proyecto, ' | ') AS Proyecto,
                   GROUP_CONCAT(p.tecnologias, ', ') AS Tecnologias,
                   MAX(b.tipo_beca) AS Beca,
                   MAX(b.estatus_beca) AS EstatusBeca
            FROM db_control_escolar e
            JOIN db_portafolio p
                 ON p.id_estudiante = e.id_estudiante AND p.dominio = 'Salud'
            LEFT JOIN db_becas b ON b.id_estudiante = e.id_estudiante
            WHERE e.disponible = 'Sí'
            GROUP BY e.id_estudiante
            ORDER BY e.id_estudiante
        """).fetchall()
    finally:
        conn.close()


def obtener_registros():
    conn = conectar_sistema()
    try:
        return conn.execute("""
            SELECT e.id_estudiante,
                   e.nombre_alumno AS Estudiante,
                   e.carrera AS Carrera,
                   e.materias_cursadas AS Materias,
                   e.disponible AS Disponible,
                   GROUP_CONCAT(p.titulo_proyecto, ' | ') AS Proyectos,
                   GROUP_CONCAT(p.tecnologias, ', ') AS Tecnologias,
                   MAX(b.tipo_beca) AS Beca,
                   MAX(b.estatus_beca) AS EstatusBeca
            FROM db_control_escolar e
            LEFT JOIN db_portafolio p ON p.id_estudiante = e.id_estudiante
            LEFT JOIN db_becas b ON b.id_estudiante = e.id_estudiante
            GROUP BY e.id_estudiante
            ORDER BY e.id_estudiante
        """).fetchall()
    finally:
        conn.close()


def obtener_dependencias():
    conn = conectar_sistema()
    try:
        return conn.execute(
            "SELECT * FROM db_dependencias ORDER BY id_reto"
        ).fetchall()
    finally:
        conn.close()


def obtener_stats_telemetria():
    conn = conectar_sistema()
    try:
        sensores = conn.execute(
            "SELECT COUNT(*) FROM db_sensores WHERE estado = 'Activo'"
        ).fetchone()[0]
        promedios = conn.execute(
            "SELECT AVG(temperatura), AVG(humedad) FROM db_telemetria"
        ).fetchone()
        alertas = conn.execute(
            "SELECT COUNT(*) FROM db_telemetria WHERE temperatura >= 8"
        ).fetchone()[0]
        return {
            "sensores": sensores,
            "temp_prom": round(promedios[0] or 0, 1),
            "hum_prom": round(promedios[1] or 0, 0),
            "alertas": alertas,
        }
    finally:
        conn.close()


def obtener_grafica_telemetria():
    conn = conectar_sistema()
    try:
        filas = conn.execute("""
            SELECT t.temperatura, t.fecha_hora, s.nombre AS sensor, s.hospital
            FROM db_telemetria t
            JOIN db_sensores s ON s.id_sensor = t.id_sensor
            WHERE t.id_sensor = 1
            ORDER BY t.fecha_hora DESC
            LIMIT 12
        """).fetchall()
        return list(reversed(filas))
    finally:
        conn.close()


def obtener_ultimos_registros():
    conn = conectar_sistema()
    try:
        return conn.execute("""
            SELECT t.fecha_hora, s.hospital, s.nombre AS sensor, t.temperatura
            FROM db_telemetria t
            JOIN db_sensores s ON s.id_sensor = t.id_sensor
            ORDER BY t.fecha_hora DESC
            LIMIT 10
        """).fetchall()
    finally:
        conn.close()


def obtener_stock():
    conn = conectar_salud()
    try:
        return conn.execute(
            "SELECT * FROM db_stock_hospitalario ORDER BY nivel_pct"
        ).fetchall()
    finally:
        conn.close()


def obtener_historial_suministros():
    conn = conectar_salud()
    try:
        return conn.execute(
            "SELECT * FROM db_historial_suministros ORDER BY id_historial"
        ).fetchall()
    finally:
        conn.close()


def obtener_asignaciones():
    conn = conectar_sistema()
    try:
        return conn.execute("""
            SELECT a.id_asignacion,
                   a.id_estudiante,
                   a.id_reto,
                   a.nombre_equipo,
                   a.rol_asignado,
                   a.estatus_aceptacion,
                   COALESCE(e.nombre_alumno, 'Estudiante #' || a.id_estudiante) AS Estudiante,
                   COALESCE(e.carrera, '—') AS Carrera,
                   COALESCE(d.entidad_salud, 'Proyecto #' || a.id_reto) AS Entidad,
                   COALESCE(d.descripcion_problema, '—') AS Descripcion
            FROM db_asignacion_equipos a
            LEFT JOIN db_control_escolar e ON e.id_estudiante = a.id_estudiante
            LEFT JOIN db_dependencias d ON d.id_reto = a.id_reto
            ORDER BY a.id_asignacion DESC
        """).fetchall()
    finally:
        conn.close()


def obtener_reportes_escasez():
    conn = conectar_salud()
    try:
        return conn.execute(
            "SELECT * FROM db_reportes_escasez ORDER BY id_reporte DESC LIMIT 10"
        ).fetchall()
    finally:
        conn.close()


def obtener_ordenes_compra():
    conn = conectar_sistema()
    try:
        return conn.execute(
            "SELECT * FROM db_ordenes_compra ORDER BY id_orden DESC LIMIT 10"
        ).fetchall()
    finally:
        conn.close()


def obtener_carreras():
    conn = conectar_sistema()
    try:
        filas = conn.execute("""
            SELECT DISTINCT carrera
            FROM db_control_escolar
            WHERE carrera IS NOT NULL AND carrera <> ''
            ORDER BY carrera
        """).fetchall()
        return [fila["carrera"] for fila in filas]
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Autenticación
# ---------------------------------------------------------------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if "id_usuario" in session:
        return redirect(url_for("index"))

    if request.method == "POST":
        usuario = request.form.get("usuario", "").strip()
        password = request.form.get("password", "")

        conn = conectar_sistema()
        try:
            fila = conn.execute(
                "SELECT * FROM db_usuarios WHERE usuario = ?", (usuario,)
            ).fetchone()
        finally:
            conn.close()

        if fila and check_password_hash(fila["password_hash"], password):
            session["id_usuario"] = fila["id_usuario"]
            session["usuario"] = fila["usuario"]
            session["nombre"] = fila["nombre"]
            session["rol"] = fila["rol"]
            return redirect(url_for("index"))

        flash("Usuario o contraseña incorrectos.")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------
@app.route("/")
@login_required
def index():
    es_admin = session.get("rol") == "admin"

    permitidas = (
        {
            "bases",
            "alumnos",
            "dependencias",
            "asignaciones",
            "telemetria",
            "predictivo",
            "centros",
        }
        if es_admin
        else {"telemetria", "predictivo"}
    )
    pantalla = request.args.get("pantalla")
    if pantalla not in permitidas:
        pantalla = "bases" if es_admin else "telemetria"

    contexto = {
        "usuario": session.get("nombre"),
        "rol": session.get("rol"),
        "pantalla_inicial": pantalla,
        "stats": obtener_stats_telemetria(),
        "grafica_telemetria": obtener_grafica_telemetria(),
        "ultimos_registros": obtener_ultimos_registros(),
        "ordenes": obtener_ordenes_compra(),
    }

    if es_admin:
        contexto.update(
            {
                "candidatos": obtener_candidatos(),
                "registros": obtener_registros(),
                "dependencias": obtener_dependencias(),
                "asignaciones": obtener_asignaciones(),
                "carreras": obtener_carreras(),
                "stock": obtener_stock(),
                "historial": obtener_historial_suministros(),
                "reportes": obtener_reportes_escasez(),
            }
        )

    return render_template("index.html", **contexto)


@app.route("/asignar", methods=["POST"])
@role_required("admin")
def asignar():
    ids_seleccionados = request.form.getlist("estudiantes")
    asignados = 0
    omitidos = 0

    if ids_seleccionados:
        conn = conectar_sistema()
        try:
            for id_est in ids_seleccionados:
                ya_existe = conn.execute(
                    """
                    SELECT 1 FROM db_asignacion_equipos
                    WHERE id_estudiante = ? AND id_reto = 1
                    LIMIT 1
                    """,
                    (id_est,),
                ).fetchone()
                if ya_existe:
                    omitidos += 1
                    continue

                conn.execute(
                    """
                    INSERT INTO db_asignacion_equipos
                        (id_estudiante, id_reto, nombre_equipo, rol_asignado, estatus_aceptacion)
                    VALUES (?, 1, 'Equipo MedPredict-ITSLP', 'Candidato Aceptado', 'Aceptado')
                    """,
                    (id_est,),
                )
                asignados += 1

            if asignados:
                conn.execute(
                    "UPDATE db_dependencias SET estado_reto = 'asignado' WHERE id_reto = 1"
                )
            conn.commit()
        finally:
            conn.close()

    flash(
        f"{asignados} candidato(s) asignados al Equipo MedPredict. "
        f"{omitidos} omitido(s) por ya estar asignados."
    )
    return redirect(
        url_for("index", pantalla="bases", asignado=asignados, omitidos=omitidos)
    )


@app.route("/asignaciones/registrar", methods=["POST"])
@role_required("admin")
def registrar_asignacion():
    id_estudiante = request.form.get("id_estudiante", "").strip()
    id_reto = request.form.get("id_reto", "").strip()
    nombre_equipo = (
        request.form.get("nombre_equipo", "").strip() or "Equipo MedPredict-ITSLP"
    )
    rol_asignado = request.form.get("rol_asignado", "Candidato Aceptado")
    estatus = request.form.get("estatus_aceptacion", "Aceptado")

    if not id_estudiante or not id_reto:
        flash("Debes seleccionar un alumno y un proyecto.")
        return redirect(url_for("index", pantalla="asignaciones"))

    conn = conectar_sistema()
    try:
        ya_existe = conn.execute(
            """
            SELECT 1 FROM db_asignacion_equipos
            WHERE id_estudiante = ? AND id_reto = ?
            LIMIT 1
            """,
            (id_estudiante, id_reto),
        ).fetchone()

        if ya_existe:
            flash("Ese alumno ya está asignado a ese proyecto.")
        else:
            conn.execute(
                """
                INSERT INTO db_asignacion_equipos
                    (id_estudiante, id_reto, nombre_equipo, rol_asignado, estatus_aceptacion)
                VALUES (?, ?, ?, ?, ?)
                """,
                (id_estudiante, id_reto, nombre_equipo, rol_asignado, estatus),
            )
            conn.execute(
                "UPDATE db_dependencias SET estado_reto = 'asignado' WHERE id_reto = ?",
                (id_reto,),
            )
            conn.commit()
            flash("Alumno asignado al proyecto correctamente.")
    finally:
        conn.close()

    return redirect(url_for("index", pantalla="asignaciones"))


@app.route("/asignaciones/eliminar", methods=["POST"])
@role_required("admin")
def eliminar_asignacion():
    id_asignacion = request.form.get("id_asignacion", "").strip()

    if id_asignacion:
        conn = conectar_sistema()
        try:
            conn.execute(
                "DELETE FROM db_asignacion_equipos WHERE id_asignacion = ?",
                (id_asignacion,),
            )
            conn.commit()
        finally:
            conn.close()
        flash("Asignación eliminada correctamente.")

    return redirect(url_for("index", pantalla="asignaciones"))


@app.route("/alumnos/registrar", methods=["POST"])
@role_required("admin")
def registrar_alumno():
    nombre = request.form.get("nombre_alumno", "").strip()
    carrera = request.form.get("carrera", "").strip()
    materias = request.form.get("materias_cursadas", "").strip()
    disponible = request.form.get("disponible", "Sí")
    beca_tipo = request.form.get("beca_tipo", "").strip()
    beca_estatus = request.form.get("beca_estatus", "Pendiente")

    titulos = request.form.getlist("proyecto_titulo")
    dominios = request.form.getlist("proyecto_dominio")
    tecnologias = request.form.getlist("proyecto_tec")

    if not nombre or not carrera or not materias:
        flash("Nombre, carrera y materias son obligatorios.")
        return redirect(url_for("index", pantalla="alumnos"))

    conn = conectar_sistema()
    try:
        cursor = conn.execute(
            """
            INSERT INTO db_control_escolar
                (nombre_alumno, carrera, materias_cursadas, disponible)
            VALUES (?, ?, ?, ?)
            """,
            (nombre, carrera, materias, disponible),
        )
        id_estudiante = cursor.lastrowid

        for titulo, dominio, tec in zip(titulos, dominios, tecnologias):
            titulo = titulo.strip()
            if not titulo:
                continue
            conn.execute(
                """
                INSERT INTO db_portafolio
                    (id_estudiante, titulo_proyecto, dominio, tecnologias)
                VALUES (?, ?, ?, ?)
                """,
                (
                    id_estudiante,
                    titulo,
                    dominio.strip() or "General",
                    tec.strip() or "No especificadas",
                ),
            )

        if beca_tipo:
            conn.execute(
                """
                INSERT INTO db_becas (id_estudiante, tipo_beca, estatus_beca)
                VALUES (?, ?, ?)
                """,
                (id_estudiante, beca_tipo, beca_estatus or "Pendiente"),
            )

        conn.commit()
    finally:
        conn.close()

    flash("Alumno registrado correctamente.")
    return redirect(url_for("index", pantalla="alumnos"))


@app.route("/dependencias/registrar", methods=["POST"])
@role_required("admin")
def registrar_dependencia():
    entidad = request.form.get("entidad_salud", "").strip()
    descripcion = request.form.get("descripcion_problema", "").strip()
    estado = request.form.get("estado_reto", "abierto")

    if not entidad or not descripcion:
        flash("Entidad y descripción son obligatorias.")
        return redirect(url_for("index", pantalla="dependencias"))

    conn = conectar_sistema()
    try:
        conn.execute(
            """
            INSERT INTO db_dependencias (entidad_salud, descripcion_problema, estado_reto)
            VALUES (?, ?, ?)
            """,
            (entidad, descripcion, estado),
        )
        conn.commit()
    finally:
        conn.close()

    flash("Dependencia registrada correctamente.")
    return redirect(url_for("index", pantalla="dependencias"))


@app.route("/centros/registrar", methods=["POST"])
@role_required("admin")
def registrar_stock():
    hospital = request.form.get("hospital", "").strip()
    insumo = request.form.get("insumo", "").strip()
    cantidad = request.form.get("cantidad", "0").strip()
    nivel = request.form.get("nivel_pct", "0").strip()

    try:
        cantidad_int = int(cantidad)
        nivel_float = float(nivel)
    except ValueError:
        flash("Cantidad y nivel deben ser numéricos.")
        return redirect(url_for("index", pantalla="centros"))

    if not hospital or not insumo:
        flash("Hospital e insumo son obligatorios.")
        return redirect(url_for("index", pantalla="centros"))

    conn = conectar_salud()
    try:
        conn.execute(
            """
            INSERT INTO db_stock_hospitalario
                (hospital, insumo, cantidad, nivel_pct, fecha_actualizacion)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                hospital,
                insumo,
                cantidad_int,
                max(0.0, min(100.0, nivel_float)),
                datetime.now().strftime("%Y-%m-%d %H:%M"),
            ),
        )
        conn.commit()
    finally:
        conn.close()

    flash("Nivel de stock registrado correctamente.")
    return redirect(url_for("index", pantalla="centros"))


@app.route("/centros/reportar", methods=["POST"])
@role_required("admin")
def reportar_escasez():
    hospital = request.form.get("hospital", "").strip() or "General"
    insumo = request.form.get("insumo", "").strip() or "Todos los insumos"
    descripcion = request.form.get("descripcion", "").strip()
    try:
        nivel = float(request.form.get("nivel_pct", "0") or 0)
    except ValueError:
        nivel = 0.0

    conn = conectar_salud()
    try:
        conn.execute(
            """
            INSERT INTO db_reportes_escasez
                (hospital, insumo, nivel_pct, descripcion, fecha_reporte)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                hospital,
                insumo,
                nivel,
                descripcion,
                datetime.now().strftime("%Y-%m-%d %H:%M"),
            ),
        )
        conn.commit()
    finally:
        conn.close()

    flash(f"Reporte de escasez registrado para {hospital}.")
    return redirect(url_for("index", pantalla="centros", reporte=1))


@app.route("/predictivo/orden", methods=["POST"])
@login_required
def generar_orden():
    insumo = request.form.get("insumo", "").strip() or "Paracetamol"
    hospital = request.form.get("hospital", "").strip() or "Hospital Central"
    try:
        cantidad = int(request.form.get("cantidad", "100") or 100)
    except ValueError:
        cantidad = 100

    conn = conectar_sistema()
    try:
        conn.execute(
            """
            INSERT INTO db_ordenes_compra
                (insumo, hospital, cantidad, estado, fecha_orden)
            VALUES (?, ?, ?, 'Generada', ?)
            """,
            (insumo, hospital, cantidad, datetime.now().strftime("%Y-%m-%d %H:%M")),
        )
        conn.commit()
    finally:
        conn.close()

    flash(f"Orden de compra generada: {insumo} para {hospital}.")
    return redirect(url_for("index", pantalla="predictivo", orden=1))


@app.route("/api/telemetria")
@login_required
def api_telemetria():
    return jsonify(
        [
            {
                "temperatura": fila["temperatura"],
                "fecha_hora": fila["fecha_hora"],
                "sensor": fila["sensor"],
                "hospital": fila["hospital"],
            }
            for fila in obtener_grafica_telemetria()
        ]
    )


if __name__ == "__main__":
    from inicializar_bd import main as inicializar_bd

    inicializar_bd()
    app.run(debug=True)
