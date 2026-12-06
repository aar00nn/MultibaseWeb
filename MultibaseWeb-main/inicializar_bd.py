import os
import sqlite3
from datetime import datetime, timedelta

from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RUTA_SISTEMA = os.path.join(BASE_DIR, "sistema.db")
RUTA_SALUD = os.path.join(BASE_DIR, "salud_externa.db")


def crear_tablas_sistema():
    conn = sqlite3.connect(RUTA_SISTEMA)
    cursor = conn.cursor()
    cursor.executescript("""
    CREATE TABLE IF NOT EXISTS db_usuarios (
        id_usuario INTEGER PRIMARY KEY AUTOINCREMENT,
        usuario TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        nombre TEXT NOT NULL,
        rol TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS db_sensores (
        id_sensor INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL,
        hospital TEXT NOT NULL,
        tipo TEXT NOT NULL,
        estado TEXT NOT NULL DEFAULT 'Activo'
    );

    CREATE TABLE IF NOT EXISTS db_telemetria (
        id_lectura INTEGER PRIMARY KEY AUTOINCREMENT,
        id_sensor INTEGER NOT NULL,
        temperatura REAL NOT NULL,
        humedad REAL NOT NULL,
        fecha_hora TEXT NOT NULL,
        FOREIGN KEY (id_sensor) REFERENCES db_sensores (id_sensor)
    );

    CREATE TABLE IF NOT EXISTS db_ordenes_compra (
        id_orden INTEGER PRIMARY KEY AUTOINCREMENT,
        insumo TEXT NOT NULL,
        hospital TEXT NOT NULL,
        cantidad INTEGER NOT NULL,
        estado TEXT NOT NULL DEFAULT 'Generada',
        fecha_orden TEXT NOT NULL
    );
    """)
    conn.commit()
    return conn


def crear_tablas_salud():
    conn = sqlite3.connect(RUTA_SALUD)
    cursor = conn.cursor()
    cursor.executescript("""
    CREATE TABLE IF NOT EXISTS db_stock_hospitalario (
        id_stock INTEGER PRIMARY KEY AUTOINCREMENT,
        hospital TEXT NOT NULL,
        insumo TEXT NOT NULL,
        cantidad INTEGER NOT NULL,
        nivel_pct REAL NOT NULL,
        fecha_actualizacion TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS db_historial_suministros (
        id_historial INTEGER PRIMARY KEY AUTOINCREMENT,
        hospital TEXT NOT NULL,
        periodo TEXT NOT NULL,
        nivel_pct REAL NOT NULL
    );

    CREATE TABLE IF NOT EXISTS db_reportes_escasez (
        id_reporte INTEGER PRIMARY KEY AUTOINCREMENT,
        hospital TEXT NOT NULL,
        insumo TEXT NOT NULL,
        nivel_pct REAL NOT NULL,
        descripcion TEXT,
        fecha_reporte TEXT NOT NULL
    );
    """)
    conn.commit()
    return conn


def sembrar_usuarios(conn):
    if conn.execute("SELECT COUNT(*) FROM db_usuarios").fetchone()[0] > 0:
        return
    usuarios = [
        ("admin", generate_password_hash("admin123"), "Dr. M. Aranda", "admin"),
        ("empleado", generate_password_hash("empleado123"), "Empleado de la Dependencia", "empleado"),
    ]
    conn.executemany(
        "INSERT INTO db_usuarios (usuario, password_hash, nombre, rol) VALUES (?, ?, ?, ?)",
        usuarios,
    )
    conn.commit()


def sembrar_sensores(conn):
    if conn.execute("SELECT COUNT(*) FROM db_sensores").fetchone()[0] > 0:
        return
    sensores = [
        ("Refrigerador A-1", "Hospital Central", "Temperatura/Humedad", "Activo"),
        ("Refrigerador B-3", "Hospital de Zona No. 1", "Temperatura/Humedad", "Activo"),
        ("Almacén General", "Centro Comunitario", "Temperatura/Humedad", "Activo"),
        ("Refrigerador C-2", "Hospital Central", "Temperatura/Humedad", "Activo"),
        ("Almacén de Vacunas", "Hospital de Zona No. 1", "Temperatura/Humedad", "Activo"),
    ]
    conn.executemany(
        "INSERT INTO db_sensores (nombre, hospital, tipo, estado) VALUES (?, ?, ?, ?)",
        sensores,
    )
    conn.commit()


def sembrar_telemetria(conn):
    if conn.execute("SELECT COUNT(*) FROM db_telemetria").fetchone()[0] > 0:
        return

    ahora = datetime.now().replace(minute=0, second=0, microsecond=0)
    temperaturas = [4.1, 4.5, 3.8, 8.5, 5.0, 9.2, 5.1, 4.2, 4.4, 4.0, 4.7, 4.3]
    humedades = [45, 46, 44, 52, 48, 55, 47, 45, 46, 44, 45, 46]

    registros = []
    for i, (temp, hum) in enumerate(zip(temperaturas, humedades)):
        fecha = (ahora - timedelta(hours=11 - i)).strftime("%Y-%m-%d %H:%M")
        registros.append((1, temp, hum, fecha))

    extra = [
        (2, 8.5, 52, ahora - timedelta(minutes=15)),
        (3, 4.5, 48, ahora - timedelta(minutes=20)),
        (4, 4.2, 45, ahora - timedelta(minutes=25)),
        (5, 3.9, 43, ahora - timedelta(minutes=30)),
    ]
    for id_sensor, temp, hum, fecha in extra:
        registros.append((id_sensor, temp, hum, fecha.strftime("%Y-%m-%d %H:%M")))

    conn.executemany(
        "INSERT INTO db_telemetria (id_sensor, temperatura, humedad, fecha_hora) VALUES (?, ?, ?, ?)",
        registros,
    )
    conn.commit()


def sembrar_salud(conn):
    if conn.execute("SELECT COUNT(*) FROM db_stock_hospitalario").fetchone()[0] == 0:
        ahora = datetime.now().strftime("%Y-%m-%d %H:%M")
        stock = [
            ("Hospital Central", "Medicamentos generales", 150, 15.0, ahora),
            ("Hospital de Zona No. 1", "Medicamentos generales", 850, 85.0, ahora),
            ("Centro Comunitario", "Medicamentos generales", 500, 50.0, ahora),
        ]
        conn.executemany(
            "INSERT INTO db_stock_hospitalario (hospital, insumo, cantidad, nivel_pct, fecha_actualizacion) VALUES (?, ?, ?, ?, ?)",
            stock,
        )

    if conn.execute("SELECT COUNT(*) FROM db_historial_suministros").fetchone()[0] == 0:
        historial = [
            ("Hospital Central", "Jun", 30.0),
            ("Hospital Central", "Jul", 50.0),
            ("Hospital Central", "Ago", 70.0),
            ("Hospital Central", "Sep", 45.0),
            ("Hospital Central", "Oct", 65.0),
            ("Hospital Central", "Nov", 85.0),
        ]
        conn.executemany(
            "INSERT INTO db_historial_suministros (hospital, periodo, nivel_pct) VALUES (?, ?, ?)",
            historial,
        )
    conn.commit()


def main():
    conn_sistema = crear_tablas_sistema()
    try:
        sembrar_usuarios(conn_sistema)
        sembrar_sensores(conn_sistema)
        sembrar_telemetria(conn_sistema)
    finally:
        conn_sistema.close()

    conn_salud = crear_tablas_salud()
    try:
        sembrar_salud(conn_salud)
    finally:
        conn_salud.close()

    print("Base de datos inicializada correctamente.")
    print("  Usuarios: admin/admin123  y  empleado/empleado123")


if __name__ == "__main__":
    main()
