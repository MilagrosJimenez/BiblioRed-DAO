"""Verificación de solo lectura de la base local BiblioRed.

Colocar este archivo junto a main.py y biblioteca.db y ejecutar:
    py verificar_der_bibliored.py
No crea ni modifica tablas, registros ni archivos de base de datos.
El esquema de referencia procede de datos/*.py en main (commit 9de737a).
"""

import sqlite3
from pathlib import Path

EXPECTED_COLUMNS = {'sedes': ['id_sede', 'nombre', 'direccion', 'telefono', 'horarios', 'activa'], 'socios': ['id_socio', 'documento', 'nombre', 'apellido', 'telefono', 'correo', 'habilitado'], 'libros': ['id_libro', 'isbn', 'titulo', 'autor', 'editorial'], 'ejemplares': ['id_ejemplar', 'codigo', 'id_libro', 'id_sede', 'id_sede_actual', 'estado'], 'solicitudes_prestamo': ['id_solicitud', 'id_socio', 'id_ejemplar', 'id_sede_origen', 'id_sede_destino', 'tipo', 'estado', 'fecha_solicitud'], 'reservas': ['id_reserva', 'id_socio', 'id_libro', 'id_sede', 'estado', 'fecha_reserva', 'id_solicitud'], 'remitos': ['id_remito', 'id_solicitud', 'id_ejemplar', 'id_sede_origen', 'id_sede_destino', 'estado', 'fecha_creacion'], 'historial_remitos': ['id_historial', 'id_remito', 'estado', 'fecha'], 'prestamos': ['id_prestamo', 'id_solicitud', 'id_socio', 'id_ejemplar', 'fecha_prestamo', 'fecha_vencimiento', 'fecha_devolucion', 'estado'], 'devoluciones': ['id_devolucion', 'id_prestamo', 'id_ejemplar', 'id_sede_recepcion', 'fecha', 'estado_fisico', 'observaciones'], 'remitos_retorno': ['id_remito', 'id_devolucion', 'id_ejemplar', 'id_sede_origen', 'id_sede_destino', 'estado', 'fecha_creacion'], 'historial_retornos': ['id_historial', 'id_remito', 'estado', 'fecha']}
EXPECTED_FKS = {'sedes': [], 'socios': [], 'libros': [], 'ejemplares': [('id_libro', 'libros', 'id_libro'), ('id_sede', 'sedes', 'id_sede')], 'solicitudes_prestamo': [('id_socio', 'socios', 'id_socio'), ('id_ejemplar', 'ejemplares', 'id_ejemplar'), ('id_sede_origen', 'sedes', 'id_sede'), ('id_sede_destino', 'sedes', 'id_sede')], 'reservas': [('id_socio', 'socios', 'id_socio'), ('id_libro', 'libros', 'id_libro'), ('id_sede', 'sedes', 'id_sede'), ('id_solicitud', 'solicitudes_prestamo', 'id_solicitud')], 'remitos': [('id_solicitud', 'solicitudes_prestamo', 'id_solicitud'), ('id_ejemplar', 'ejemplares', 'id_ejemplar'), ('id_sede_origen', 'sedes', 'id_sede'), ('id_sede_destino', 'sedes', 'id_sede')], 'historial_remitos': [('id_remito', 'remitos', 'id_remito')], 'prestamos': [('id_solicitud', 'solicitudes_prestamo', 'id_solicitud'), ('id_socio', 'socios', 'id_socio'), ('id_ejemplar', 'ejemplares', 'id_ejemplar')], 'devoluciones': [('id_prestamo', 'prestamos', 'id_prestamo'), ('id_ejemplar', 'ejemplares', 'id_ejemplar'), ('id_sede_recepcion', 'sedes', 'id_sede')], 'remitos_retorno': [('id_devolucion', 'devoluciones', 'id_devolucion'), ('id_ejemplar', 'ejemplares', 'id_ejemplar'), ('id_sede_origen', 'sedes', 'id_sede'), ('id_sede_destino', 'sedes', 'id_sede')], 'historial_retornos': [('id_remito', 'remitos_retorno', 'id_remito')]}


def main():
    db = Path(__file__).resolve().parent / "biblioteca.db"
    if not db.is_file():
        print("No se encontró biblioteca.db junto a este archivo.")
        return 2

    # SQLite abre el archivo en modo de solo lectura: nunca lo crea/modifica.
    conexion = sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)
    errores = []
    avisos = []
    try:
        reales = {f[0] for f in conexion.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' "
            "AND name NOT LIKE 'sqlite_%'"
        )}
        faltantes = sorted(set(EXPECTED_COLUMNS) - reales)
        extras = sorted(reales - set(EXPECTED_COLUMNS))
        if faltantes:
            errores.append("Tablas faltantes: " + ", ".join(faltantes))
        if extras:
            avisos.append("Tablas adicionales: " + ", ".join(extras))

        relaciones_reales = 0
        for tabla, columnas in EXPECTED_COLUMNS.items():
            if tabla not in reales:
                continue
            info = conexion.execute('PRAGMA table_info("' + tabla + '")').fetchall()
            tiene = {f[1] for f in info}
            diferencia = set(columnas) - tiene
            if diferencia:
                errores.append(tabla + ": faltan columnas " + ", ".join(sorted(diferencia)))
            sobrantes = tiene - set(columnas)
            if sobrantes:
                avisos.append(tabla + ": columnas agregadas " + ", ".join(sorted(sobrantes)))

            fk_info = conexion.execute('PRAGMA foreign_key_list("' + tabla + '")').fetchall()
            fk_reales = {(f[3], f[2], f[4]) for f in fk_info}
            fk_esperadas = set(EXPECTED_FKS.get(tabla, []))
            relaciones_reales += len(fk_info)
            for fk in sorted(fk_esperadas - fk_reales):
                errores.append(tabla + ": falta FK " + fk[0] + " -> " + fk[1] + "." + fk[2])
            for fk in sorted(fk_reales - fk_esperadas):
                avisos.append(tabla + ": FK adicional " + fk[0] + " -> " + fk[1] + "." + fk[2])

        violaciones = conexion.execute("PRAGMA foreign_key_check").fetchall()
        if violaciones:
            errores.append("Hay " + str(len(violaciones)) + " violaciones referenciales; "+
                           "primeras: " + repr(violaciones[:5]))

        print("BiblioRed | Verificación de DER vs base local")
        print("Tablas detectadas:", len(reales), "| Esperadas:", len(EXPECTED_COLUMNS))
        print("Claves foráneas detectadas:", relaciones_reales, "| Esperadas: 26")
        print("Control de datos existentes (foreign_key_check):",
              "CORRECTO" if not violaciones else "CON ERRORES")
        print("\nNOTA: id_sede_actual es una referencia lógica; no tiene FK en el código actual.")
        for a in avisos:
            print("AVISO:", a)
        for e in errores:
            print("ERROR:", e)
        if not errores:
            print("\nRESULTADO: Esquema compatible con el DER generado.")
            return 0
        print("\nRESULTADO: Hay diferencias que deben revisarse antes de actualizar el DER.")
        return 1
    finally:
        conexion.close()


if __name__ == "__main__":
    raise SystemExit(main())
