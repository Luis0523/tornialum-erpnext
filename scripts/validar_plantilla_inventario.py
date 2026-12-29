#!/usr/bin/env python3
"""Valida y extrae la plantilla Excel de inventario TorniAlum.

Uso:
    python scripts/validar_plantilla_inventario.py [archivo.xlsx] [--json salida.json]

Requiere: openpyxl.
No modifica el archivo ni el sistema ERP: hace una validación en seco y puede
generar un JSON normalizado listo para una futura carga masiva.
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

try:
    from openpyxl import load_workbook
except ImportError:
    print(
        "Falta la librería openpyxl. Instálela, por ejemplo:\n"
        "  python3 -m venv /tmp/venv_inventario && /tmp/venv_inventario/bin/pip install openpyxl\n"
        "  /tmp/venv_inventario/bin/python scripts/validar_plantilla_inventario.py",
        file=sys.stderr,
    )
    sys.exit(2)

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FILE = ROOT / "plantillas" / "Plantilla_Inventario_TorniAlum.xlsx"

PRESENTATIONS = {
    "Media docena": (6, ("O", "P", "Q")),
    "Docena": (12, ("R", "S", "T")),
    "Medio ciento": (50, ("U", "V", "W")),
    "Ciento": (100, ("X", "Y", "Z")),
}
REQUIRED_HEADERS = {
    "A": "Código de producto *",
    "B": "Nombre del producto *",
    "C": "Categoría *",
    "E": "Unidad base",
    "F": "Costo actual unitario (Q) *",
    "G": "Activo (Sí/No)",
    "H": "Stock inicial / ingreso Tienda (Unidad)",
    "I": "Stock inicial / ingreso Tienda norte (Unidad)",
    "K": "Stock mínimo Tienda (Unidad)",
    "L": "Stock mínimo Tienda norte (Unidad)",
    "M": "Unidad - Precio Minorista (Q) *",
    "N": "Unidad - Precio Mayorista (Q) *",
}
OTHER_EXPECTED_HEADERS = {
    "D": "Descripción corta",
    "J": "Stock inicial total (Unidad) [auto]",
    "O": "Media docena - ¿Aplica? (Sí/No)",
    "P": "Media docena - Precio Minorista (Q)",
    "Q": "Media docena - Precio Mayorista (Q)",
    "R": "Docena - ¿Aplica? (Sí/No)",
    "S": "Docena - Precio Minorista (Q)",
    "T": "Docena - Precio Mayorista (Q)",
    "U": "Medio ciento - ¿Aplica? (Sí/No)",
    "V": "Medio ciento - Precio Minorista (Q)",
    "W": "Medio ciento - Precio Mayorista (Q)",
    "X": "Ciento - ¿Aplica? (Sí/No)",
    "Y": "Ciento - Precio Minorista (Q)",
    "Z": "Ciento - Precio Mayorista (Q)",
}


def norm_text(value):
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value).strip()


def to_float(value, field, row, errors, default=None, required=False, positive=False):
    text = norm_text(value)
    if text == "":
        if required:
            errors.append(f"Fila {row}: falta {field}.")
        return default
    try:
        number = float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        errors.append(f"Fila {row}: {field} debe ser numérico (valor: {value!r}).")
        return default
    if number < 0:
        errors.append(f"Fila {row}: {field} no puede ser negativo.")
    if positive and number <= 0:
        errors.append(f"Fila {row}: {field} debe ser mayor a 0.")
    return number


def load_categories(wb):
    ws = wb["Categorías"] if "Categorías" in wb.sheetnames else wb["Categorias"]
    categories = {}
    for r in range(2, ws.max_row + 1):
        name = norm_text(ws.cell(row=r, column=1).value)
        if not name:
            continue
        categories.setdefault(
            name,
            {
                "origen": norm_text(ws.cell(row=r, column=2).value) or "Existente",
                "estado": norm_text(ws.cell(row=r, column=4).value) or "Pendiente",
            },
        )
    return categories


def validate_workbook(path):
    wb = load_workbook(path, data_only=False)
    for required_sheet in ("Productos", "Categorías"):
        if required_sheet not in wb.sheetnames:
            raise RuntimeError(f"El archivo no contiene la hoja obligatoria '{required_sheet}'.")

    ws = wb["Productos"]
    errors = []
    warnings = []
    products = []

    # Validar encabezados esperados
    expected = {**REQUIRED_HEADERS, **OTHER_EXPECTED_HEADERS}
    for col, title in expected.items():
        actual = norm_text(ws[f"{col}1"].value)
        if actual != title:
            errors.append(
                f"Encabezado inesperado en Productos!{col}1: se esperaba {title!r} y se encontró {actual!r}."
            )

    categories = load_categories(wb)
    seen_codes = {}
    rows_with_data = 0

    for row in range(2, ws.max_row + 1):
        code_raw = norm_text(ws[f"A{row}"].value)
        name_raw = norm_text(ws[f"B{row}"].value)
        if not code_raw and not name_raw:
            continue
        rows_with_data += 1
        row_errors = []
        if not code_raw:
            row_errors.append(f"Fila {row}: falta Código de producto.")
        if not name_raw:
            row_errors.append(f"Fila {row}: falta Nombre del producto.")

        code = code_raw.upper()
        if code:
            if len(code) > 20:
                row_errors.append(f"Fila {row}: el código excede 20 caracteres ({code!r}).")
            if re.search(r"\s", code):
                row_errors.append(f"Fila {row}: el código no debe contener espacios ({code!r}).")
            if code_raw != code:
                warnings.append(f"Fila {row}: el código {code_raw!r} se normalizará a {code!r}.")
            if code in seen_codes:
                row_errors.append(f"Fila {row}: código duplicado {code!r} (también en fila {seen_codes[code]}).")
            else:
                seen_codes[code] = row

        category = norm_text(ws[f"C{row}"].value)
        if not category:
            row_errors.append(f"Fila {row}: falta Categoría.")
        elif category not in categories:
            row_errors.append(
                f"Fila {row}: la categoría {category!r} no está registrada en la hoja Categorías."
            )
        elif categories[category]["estado"].lower() == "pendiente":
            warnings.append(f"Fila {row}: la categoría {category!r} está pendiente de aprobación/estandarización.")

        description = norm_text(ws[f"D{row}"].value) or name_raw
        base_uom = norm_text(ws[f"E{row}"].value) or "Unidad"
        if base_uom != "Unidad":
            row_errors.append(f"Fila {row}: Unidad base debe ser 'Unidad' (valor: {base_uom!r}).")

        cost = to_float(ws[f"F{row}"].value, "Costo actual unitario", row, row_errors, required=True)

        active_text = norm_text(ws[f"G{row}"].value) or "Sí"
        if active_text not in ("Sí", "No"):
            row_errors.append(f"Fila {row}: Activo debe ser 'Sí' o 'No' (valor: {active_text!r}).")
            enabled = True
        else:
            enabled = active_text == "Sí"

        stock_t = to_float(ws[f"H{row}"].value, "Stock inicial Tienda", row, row_errors, default=0.0)
        stock_n = to_float(ws[f"I{row}"].value, "Stock inicial Tienda norte", row, row_errors, default=0.0)
        min_t = to_float(ws[f"K{row}"].value, "Stock mínimo Tienda", row, row_errors, default=0.0)
        min_n = to_float(ws[f"L{row}"].value, "Stock mínimo Tienda norte", row, row_errors, default=0.0)

        unit_min = to_float(ws[f"M{row}"].value, "Precio Minorista Unidad", row, row_errors, required=True, positive=True)
        unit_may = to_float(ws[f"N{row}"].value, "Precio Mayorista Unidad", row, row_errors, required=True, positive=True)

        presentations = [
            {
                "uom": "Unidad",
                "factor": 1,
                "prices": {"Minorista": unit_min, "Mayorista": unit_may},
            }
        ]

        for pres_name, (factor, cols) in PRESENTATIONS.items():
            apply_col, min_col, may_col = cols
            apply_text = norm_text(ws[f"{apply_col}{row}"].value) or "No"
            if apply_text not in ("Sí", "No"):
                row_errors.append(
                    f"Fila {row}: {pres_name} - ¿Aplica? debe ser 'Sí' o 'No' (valor: {apply_text!r})."
                )
                continue
            if apply_text != "Sí":
                continue
            price_min = to_float(
                ws[f"{min_col}{row}"].value,
                f"Precio Minorista {pres_name}",
                row,
                row_errors,
                required=True,
                positive=True,
            )
            price_may = to_float(
                ws[f"{may_col}{row}"].value,
                f"Precio Mayorista {pres_name}",
                row,
                row_errors,
                required=True,
                positive=True,
            )
            presentations.append(
                {
                    "uom": pres_name,
                    "factor": factor,
                    "prices": {"Minorista": price_min, "Mayorista": price_may},
                }
            )

        errors.extend(row_errors)
        if row_errors:
            continue

        products.append(
            {
                "code": code,
                "name": name_raw,
                "group": category,
                "description": description,
                "stock_uom": "Unidad",
                "cost": cost,
                "enabled": enabled,
                "min_tienda": min_t,
                "min_norte": min_n,
                "stock_inicial": {
                    "Tienda - T": stock_t,
                    "Tienda norte - T": stock_n,
                },
                "presentations": presentations,
            }
        )

    if rows_with_data == 0:
        warnings.append("La hoja Productos no tiene filas de productos registradas.")

    total_units = sum(
        p["stock_inicial"]["Tienda - T"] + p["stock_inicial"]["Tienda norte - T"] for p in products
    )
    total_cost_value = sum(
        (p["stock_inicial"]["Tienda - T"] + p["stock_inicial"]["Tienda norte - T"]) * p["cost"]
        for p in products
    )
    total_potential_min = sum(
        (p["stock_inicial"]["Tienda - T"] + p["stock_inicial"]["Tienda norte - T"])
        * next(x["prices"]["Minorista"] for x in p["presentations"] if x["uom"] == "Unidad")
        for p in products
    )
    total_potential_may = sum(
        (p["stock_inicial"]["Tienda - T"] + p["stock_inicial"]["Tienda norte - T"])
        * next(x["prices"]["Mayorista"] for x in p["presentations"] if x["uom"] == "Unidad")
        for p in products
    )

    return {
        "file": str(path),
        "products": products,
        "errors": errors,
        "warnings": warnings,
        "categories_used": {
            name: categories.get(name, {"origen": "Desconocida", "estado": "Desconocida"})
            for name in sorted({p["group"] for p in products})
        },
        "summary": {
            "productos": len(products),
            "filas_con_datos": rows_with_data,
            "unidades_totales": total_units,
            "valor_inventario_costo": round(total_cost_value, 2),
            "ingreso_potencial_minorista": round(total_potential_min, 2),
            "ingreso_potencial_mayorista": round(total_potential_may, 2),
            "categorias": dict(Counter(p["group"] for p in products)),
        },
    }


def main():
    parser = argparse.ArgumentParser(description="Valida y extrae la plantilla de inventario TorniAlum.")
    parser.add_argument("archivo", nargs="?", default=str(DEFAULT_FILE), help="Ruta del archivo .xlsx")
    parser.add_argument("--json", dest="json_path", help="Ruta para guardar el JSON normalizado.")
    args = parser.parse_args()

    path = Path(args.archivo)
    if not path.exists():
        print(f"No existe el archivo: {path}", file=sys.stderr)
        return 2

    try:
        result = validate_workbook(path)
    except Exception as exc:
        print(f"Error al leer la plantilla: {exc}", file=sys.stderr)
        return 2

    s = result["summary"]
    print(f"Archivo: {result['file']}")
    print(f"Productos válidos: {s['productos']} (filas con datos: {s['filas_con_datos']})")
    print(f"Unidades iniciales totales: {s['unidades_totales']:,.2f}")
    print(f"Valor inventario al costo: Q {s['valor_inventario_costo']:,.2f}")
    print(f"Ingreso potencial Minorista: Q {s['ingreso_potencial_minorista']:,.2f}")
    print(f"Ingreso potencial Mayorista: Q {s['ingreso_potencial_mayorista']:,.2f}")
    if s["categorias"]:
        print("Productos por categoría:")
        for cat, count in sorted(s["categorias"].items()):
            print(f"  - {cat}: {count}")
    if result["warnings"]:
        print(f"\nAdvertencias ({len(result['warnings'])}):")
        for warning in result["warnings"]:
            print(f"  ! {warning}")
    if result["errors"]:
        print(f"\nErrores ({len(result['errors'])}):")
        for error in result["errors"]:
            print(f"  x {error}")
    else:
        print("\nSin errores de validación.")

    if args.json_path:
        payload = {
            "empresa": "Tornialum",
            "moneda": "GTQ",
            "productos": result["products"],
            "categorias": result["categories_used"],
            "resumen": result["summary"],
            "advertencias": result["warnings"],
            "errores": result["errors"],
        }
        Path(args.json_path).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"JSON generado: {args.json_path}")

    return 1 if result["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
